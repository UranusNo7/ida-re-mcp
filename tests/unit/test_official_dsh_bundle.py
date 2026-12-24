"""官方配置型 DSH bundle 脚本的清单、可移植配置、确定性打包与校验和测试。"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
import tarfile
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol, cast

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = REPOSITORY_ROOT / "scripts" / "build_official_dsh_bundle.py"
PLUGIN_ROOT = REPOSITORY_ROOT / "dsh-plugin-official"

STAGED_FILES = {
    "package/package.json",
    "package/cordis.patch.yml",
    "package/README.md",
    "package/LICENSE",
    "package/icon.svg",
    "package/locale/en.json",
    "package/locale/zh.json",
}
MACHINE_PATH_PATTERN = re.compile(r"[A-Za-z]:\\|python_code|AppData|\.venv|UranusNo7|\\Tool\\")


class _Artifacts(Protocol):
    """一次构建产生的产物路径。"""

    tgz: Path
    sums: Path


class _Builder(Protocol):
    """打包脚本对测试暴露的常量与函数。"""

    PLUGIN_ROOT: Path
    OUTPUT_ROOT: Path
    BUNDLE_NAME: str
    BUNDLE_VERSION: str
    RELEASE_TAG: str
    TGZ_NAME: str
    SUMS_NAME: str
    ROW_ID: str
    ROW_NAME: str
    SERVER_NAME: str
    MCP_PACKAGE: str
    START_ARGS: tuple[str, ...]
    TOOL_CALL_TIMEOUT_MS: int
    PACKAGE_SOURCES: dict[str, Path]

    def sha256_file(self, path: Path) -> str: ...

    def read_manifest(self) -> dict[str, object]: ...

    def check_manifest(self, manifest: dict[str, object]) -> None: ...

    def portable_patch(self) -> str: ...

    def stage_package(self, staging_root: Path) -> Path: ...

    def pack_tgz(self, package_dir: Path, tgz: Path) -> None: ...

    def write_sums(self, output_root: Path, files: Sequence[Path]) -> Path: ...

    def build(self, output_root: Path = ...) -> _Artifacts: ...


def _load_builder() -> _Builder:
    spec = importlib.util.spec_from_file_location("build_official_dsh_bundle", SCRIPT_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return cast(_Builder, module)


BUILDER = _load_builder()


def _staged(tmp_path: Path) -> Path:
    return BUILDER.stage_package(tmp_path / "staging")


def _patch_row(tmp_path: Path) -> dict[str, object]:
    package_dir = _staged(tmp_path)
    patch = cast(
        list[dict[str, object]],
        json.loads((package_dir / "cordis.patch.yml").read_text(encoding="utf-8")),
    )
    assert len(patch) == 1
    insert = cast(list[dict[str, object]], patch[0]["insert"])
    assert len(insert) == 1
    return insert[0]


def _source_files() -> dict[str, bytes]:
    return {
        path.relative_to(PLUGIN_ROOT).as_posix(): path.read_bytes()
        for path in sorted(PLUGIN_ROOT.rglob("*"))
        if path.is_file()
    }


def test_manifest_matches_release() -> None:
    manifest = cast(
        dict[str, object],
        json.loads((PLUGIN_ROOT / "package.json").read_text(encoding="utf-8")),
    )
    assert manifest["name"] == BUILDER.BUNDLE_NAME == "@local/ida-mcp-official"
    assert manifest["version"] == BUILDER.BUNDLE_VERSION == "1.2.0"
    assert manifest["license"] == "MIT"
    assert "IDA" in cast(str, manifest["description"])
    assert "scripts" not in manifest
    files = cast(list[str], manifest["files"])
    assert {"cordis.patch.yml", "locale/*.json", "icon.svg", "README.md", "LICENSE"} <= set(files)
    exports = cast(dict[str, object], manifest["exports"])
    assert exports["./locale/*.json"] == "./locale/*.json"
    assert exports["./icon"] == "./icon.svg"
    bundle = cast(dict[str, object], cast(dict[str, object], manifest["dsh"])["bundle"])
    assert bundle["patch"] == "./cordis.patch.yml"
    BUILDER.check_manifest(manifest)


def test_release_constants_pin_official_asset_and_output() -> None:
    assert BUILDER.PLUGIN_ROOT == PLUGIN_ROOT
    assert BUILDER.OUTPUT_ROOT == REPOSITORY_ROOT / "dist" / "official-dsh-release"
    assert BUILDER.BUNDLE_NAME == "@local/ida-mcp-official"
    assert BUILDER.BUNDLE_VERSION == "1.2.0"
    assert BUILDER.RELEASE_TAG == "dsh-v1.2.0"
    assert BUILDER.TGZ_NAME == "ida-mcp-official-dsh-1.2.0.tgz"
    assert BUILDER.SUMS_NAME == "SHA256SUMS"
    assert BUILDER.ROW_ID == "ida-official-mcp"
    assert BUILDER.ROW_NAME == "@deepseek-ai/dsh-mcp-client"
    assert BUILDER.SERVER_NAME == "ida"
    assert BUILDER.MCP_PACKAGE == "ida-mcp==20261222.0.1"
    assert BUILDER.TOOL_CALL_TIMEOUT_MS == 3_900_000


def test_manifest_validation_rejects_version_and_shape_drift() -> None:
    source_text = (PLUGIN_ROOT / "package.json").read_text(encoding="utf-8")
    BUILDER.check_manifest(cast(dict[str, object], json.loads(source_text)))
    cases: list[tuple[str, object, str]] = [
        ("name", "@local/other", "清单名称"),
        ("version", "1.3.0", "清单版本"),
        ("license", "Apache-2.0", "license: MIT"),
        ("scripts", {"postinstall": "node install.js"}, "安装脚本"),
    ]
    for field, value, expected in cases:
        manifest = cast(dict[str, object], json.loads(source_text))
        manifest[field] = value
        try:
            BUILDER.check_manifest(manifest)
        except ValueError as error:
            assert expected in str(error), field
        else:
            raise AssertionError(f"清单 {field} 不符合固定版本时必须被拒绝")
    missing = cast(dict[str, object], json.loads(source_text))
    files = cast(list[object], missing["files"])
    missing["files"] = [item for item in files if item != "README.md"]
    try:
        BUILDER.check_manifest(missing)
    except ValueError as error:
        assert "README.md" in str(error)
    else:
        raise AssertionError("缺少 README.md 的清单必须被拒绝")


def test_source_patch_keeps_local_installation() -> None:
    source_patch = (PLUGIN_ROOT / "cordis.patch.yml").read_text(encoding="utf-8")
    assert "IDADIR" in source_patch
    assert re.search(r"[A-Za-z]:\\", source_patch) is not None
    assert "ida-mcp==20261222.0.1" in source_patch
    assert "@deepseek-ai/dsh-mcp-client" in source_patch


def test_staging_layout_preserves_source_resources(tmp_path: Path) -> None:
    package_dir = _staged(tmp_path)
    staged = {
        path.relative_to(tmp_path / "staging").as_posix()
        for path in package_dir.rglob("*")
        if path.is_file()
    }
    assert staged == STAGED_FILES
    for relative in (
        "package.json",
        "locale/en.json",
        "locale/zh.json",
        "icon.svg",
        "README.md",
        "LICENSE",
    ):
        assert (package_dir / relative).read_bytes() == (PLUGIN_ROOT / relative).read_bytes()
    for locale in ("en.json", "zh.json"):
        data = cast(
            dict[str, object],
            json.loads((package_dir / "locale" / locale).read_text(encoding="utf-8")),
        )
        meta = cast(dict[str, object], data["meta"])
        assert cast(str, meta["title"]).strip()
        assert cast(str, meta["description"]).strip()
    icon = (package_dir / "icon.svg").read_text(encoding="utf-8")
    assert icon.lstrip().startswith("<svg")
    assert "</svg>" in icon
    assert "MIT License" in (package_dir / "LICENSE").read_text(encoding="utf-8")
    readme = (package_dir / "README.md").read_text(encoding="utf-8")
    assert "uv tool run" in readme
    assert "ida-mcp==20261222.0.1" in readme


def test_portable_patch_pins_official_uv_launch(tmp_path: Path) -> None:
    row = _patch_row(tmp_path)
    assert set(row) == {"id", "name", "config"}
    assert row["id"] == BUILDER.ROW_ID == "ida-official-mcp"
    assert row["name"] == BUILDER.ROW_NAME == "@deepseek-ai/dsh-mcp-client"
    config = cast(dict[str, object], row["config"])
    assert config == {
        "serverName": "ida",
        "transport": "stdio",
        "command": "uv",
        "args": [
            "tool",
            "run",
            "--python",
            "3.13",
            "--from",
            "ida-mcp==20261222.0.1",
            "ida-mcp",
            "stdio",
            "--agent=dsh",
        ],
        "toolCallTimeoutMs": 3_900_000,
        "failOnStartupError": True,
    }
    assert set(config) == {
        "serverName",
        "transport",
        "command",
        "args",
        "toolCallTimeoutMs",
        "failOnStartupError",
    }
    assert cast(list[str], config["args"]) == list(BUILDER.START_ARGS)


def test_portable_patch_and_package_have_no_local_paths(tmp_path: Path) -> None:
    package_dir = _staged(tmp_path)
    patch_text = (package_dir / "cordis.patch.yml").read_text(encoding="utf-8")
    lowered = patch_text.lower()
    for forbidden in (
        "cwd",
        "env",
        "idadir",
        "wheel",
        "main",
        "ida-re-mcp",
        "appdata",
        ".venv",
        "python_code",
        "/users/",
        "/home/",
        "d:\\",
    ):
        assert forbidden not in lowered, forbidden
    for path in sorted(package_dir.rglob("*")):
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        assert MACHINE_PATH_PATTERN.search(text) is None, path.name


def test_tgz_is_deterministic_and_contains_only_package_resources(tmp_path: Path) -> None:
    package_dir = _staged(tmp_path)
    first = tmp_path / "first.tgz"
    second = tmp_path / "second.tgz"
    BUILDER.pack_tgz(package_dir, first)
    BUILDER.pack_tgz(package_dir, second)
    assert first.read_bytes() == second.read_bytes()
    assert BUILDER.sha256_file(first) == BUILDER.sha256_file(second)
    raw = first.read_bytes()
    assert raw[:4] == b"\x1f\x8b\x08\x00"
    assert raw[4:8] == b"\x00\x00\x00\x00"
    with tarfile.open(first, mode="r:gz") as archive:
        members = archive.getmembers()
        names = [member.name for member in members]
        assert set(names) == STAGED_FILES
        assert len(names) == len(STAGED_FILES)
        assert names == sorted(names)
        for member in members:
            assert member.name.startswith("package/")
            assert member.isfile()
            assert member.mtime == 0
            assert member.uid == 0
            assert member.gid == 0
            assert member.uname == ""
            assert member.gname == ""
            assert member.mode == 0o644
            assert ".." not in Path(member.name).parts
            assert not member.name.startswith("/")
            extracted = archive.extractfile(member)
            assert extracted is not None
            relative = member.name.removeprefix("package/")
            assert extracted.read() == (package_dir / relative).read_bytes()
        for forbidden in (".venv/", "data/", "logs/", "IDA/", "wheel", "src/"):
            assert not any(forbidden in name for name in names), forbidden


def test_build_writes_pinned_asset_and_matching_checksum(tmp_path: Path) -> None:
    first_output = tmp_path / "first"
    artifacts = BUILDER.build(first_output)
    assert artifacts.tgz == first_output / BUILDER.TGZ_NAME
    assert artifacts.sums == first_output / BUILDER.SUMS_NAME
    assert sorted(path.name for path in first_output.iterdir()) == sorted(
        [BUILDER.TGZ_NAME, BUILDER.SUMS_NAME]
    )
    digest = hashlib.sha256(artifacts.tgz.read_bytes()).hexdigest()
    assert digest == BUILDER.sha256_file(artifacts.tgz)
    assert artifacts.sums.read_text(encoding="utf-8") == f"{digest}  {BUILDER.TGZ_NAME}\n"
    second_output = tmp_path / "second"
    again = BUILDER.build(second_output)
    assert again.tgz.read_bytes() == artifacts.tgz.read_bytes()
    assert again.sums.read_bytes() == artifacts.sums.read_bytes()
    assert BUILDER.build(first_output).tgz.read_bytes() == artifacts.tgz.read_bytes()


def test_build_leaves_source_directory_untouched(tmp_path: Path) -> None:
    before = _source_files()
    BUILDER.build(tmp_path / "output")
    assert _source_files() == before
    assert "cordis.patch.yml" in before
    assert b"IDADIR" in before["cordis.patch.yml"]
