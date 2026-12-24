"""生成官方配置型 DSH 插件的 Release 资产。

运行方式：

    uv run --locked python scripts/build_official_dsh_bundle.py

从 ``dsh-plugin-official/`` 读取清单与静态资源，产物写入 ``dist/official-dsh-release``：

- ``ida-mcp-official-dsh-1.2.0.tgz``：只含配置与资源的确定性 DSH bundle；
- ``SHA256SUMS``：bundle 的 SHA-256。

仓库中的 ``dsh-plugin-official/cordis.patch.yml`` 指向本机 uv 和 IDA，保留给现有
DSH 安装使用，本脚本不改动它。打包时只在隔离的临时目录中生成可移植的
``cordis.patch.yml``：使用 PATH 中的 uv 和固定版本的官方 ``ida-mcp``，不包含
``cwd``、``env``、本机路径、wheel 地址或 ``main`` 分支内容。
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import shutil
import tarfile
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import cast

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ROOT = REPOSITORY_ROOT / "dsh-plugin-official"
OUTPUT_ROOT = REPOSITORY_ROOT / "dist" / "official-dsh-release"

BUNDLE_NAME = "@local/ida-mcp-official"
BUNDLE_VERSION = "1.2.0"
RELEASE_TAG = "dsh-v1.2.0"
TGZ_NAME = f"ida-mcp-official-dsh-{BUNDLE_VERSION}.tgz"
SUMS_NAME = "SHA256SUMS"

ROW_ID = "ida-official-mcp"
ROW_NAME = "@deepseek-ai/dsh-mcp-client"
SERVER_NAME = "ida"
MCP_PACKAGE = "ida-mcp==20261222.0.1"
START_ARGS = (
    "tool",
    "run",
    "--python",
    "3.13",
    "--from",
    MCP_PACKAGE,
    "ida-mcp",
    "stdio",
    "--agent=dsh",
)
TOOL_CALL_TIMEOUT_MS = 3_900_000

REQUIRED_MANIFEST_FILES = (
    "cordis.patch.yml",
    "locale/*.json",
    "icon.svg",
    "README.md",
    "LICENSE",
)

# 只有白名单中的静态资源会进入 staging；源 cordis.patch.yml 不复制。
PACKAGE_SOURCES = {
    "package.json": PLUGIN_ROOT / "package.json",
    "locale/en.json": PLUGIN_ROOT / "locale" / "en.json",
    "locale/zh.json": PLUGIN_ROOT / "locale" / "zh.json",
    "icon.svg": PLUGIN_ROOT / "icon.svg",
    "README.md": PLUGIN_ROOT / "README.md",
    "LICENSE": PLUGIN_ROOT / "LICENSE",
}


@dataclass(frozen=True, slots=True)
class ReleaseArtifacts:
    """一次构建产生的 Release 资产。"""

    tgz: Path
    sums: Path


def sha256_file(path: Path) -> str:
    """返回文件的 SHA-256 十六进制值。"""

    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_manifest() -> dict[str, object]:
    """读取官方插件源目录中的清单。"""

    with (PLUGIN_ROOT / "package.json").open(encoding="utf-8") as stream:
        manifest = json.load(stream)
    if not isinstance(manifest, dict):
        raise ValueError("dsh-plugin-official/package.json 的顶层必须是对象")
    return cast(dict[str, object], manifest)


def check_manifest(manifest: dict[str, object]) -> None:
    """确认源清单与本次打包固定的名称、版本和发布入口一致。"""

    if manifest.get("name") != BUNDLE_NAME:
        raise ValueError(f"清单名称应为 {BUNDLE_NAME}")
    if manifest.get("version") != BUNDLE_VERSION:
        raise ValueError(
            f"清单版本应为 {BUNDLE_VERSION}，请先修改 dsh-plugin-official/package.json"
        )
    if manifest.get("license") != "MIT":
        raise ValueError("清单必须声明 license: MIT")
    description = manifest.get("description")
    if not isinstance(description, str) or not description.strip():
        raise ValueError("清单必须说明插件用途")
    if "scripts" in manifest:
        raise ValueError("清单不得包含安装脚本")
    declared = manifest.get("files")
    if not isinstance(declared, list):
        raise ValueError("清单必须用 files 列出打包内容")
    missing = [name for name in REQUIRED_MANIFEST_FILES if name not in declared]
    if missing:
        raise ValueError(f"清单的 files 缺少 {missing[0]}")
    dsh = manifest.get("dsh")
    bundle = dsh.get("bundle") if isinstance(dsh, dict) else None
    if not isinstance(bundle, dict) or bundle.get("patch") != "./cordis.patch.yml":
        raise ValueError("清单的 dsh.bundle.patch 必须指向 ./cordis.patch.yml")
    exports = manifest.get("exports")
    if not isinstance(exports, dict):
        raise ValueError("清单必须用 exports 声明 locale 与图标资源")
    if exports.get("./locale/*.json") != "./locale/*.json" or exports.get("./icon") != "./icon.svg":
        raise ValueError("清单的 exports 必须保留 locale/*.json 与 icon.svg 资源")


def portable_patch() -> str:
    """生成可移植的 bundle patch；内容用 JSON 表示，属于合法的 YAML 子集。"""

    patch = [
        {
            "insert": [
                {
                    "id": ROW_ID,
                    "name": ROW_NAME,
                    "config": {
                        "serverName": SERVER_NAME,
                        "transport": "stdio",
                        "command": "uv",
                        "args": list(START_ARGS),
                        "toolCallTimeoutMs": TOOL_CALL_TIMEOUT_MS,
                        "failOnStartupError": True,
                    },
                }
            ]
        }
    ]
    return json.dumps(patch, ensure_ascii=False, indent=2) + "\n"


def stage_package(staging_root: Path) -> Path:
    """在隔离目录中生成待打包的 package 目录。"""

    package_dir = staging_root / "package"
    for relative, source in PACKAGE_SOURCES.items():
        target = package_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    (package_dir / "cordis.patch.yml").write_text(portable_patch(), encoding="utf-8", newline="\n")
    return package_dir


def pack_tgz(package_dir: Path, tgz: Path) -> None:
    """把 staging 目录打成可复现的 npm 风格 tgz，成员路径以 package/ 开头。"""

    expected = set(PACKAGE_SOURCES) | {"cordis.patch.yml"}
    members = {
        path.relative_to(package_dir).as_posix(): path
        for path in package_dir.rglob("*")
        if path.is_file()
    }
    unexpected = sorted(set(members) - expected)
    if unexpected:
        raise ValueError(f"staging 中出现不该发布到 bundle 的文件：{unexpected[0]}")
    missing = sorted(expected - set(members))
    if missing:
        raise ValueError(f"staging 缺少待发布文件：{missing[0]}")

    archive_buffer = io.BytesIO()
    with tarfile.open(fileobj=archive_buffer, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for relative in sorted(members):
            data = members[relative].read_bytes()
            info = tarfile.TarInfo(name=f"package/{relative}")
            info.size = len(data)
            info.mtime = 0
            info.mode = 0o644
            info.type = tarfile.REGTYPE
            info.uid = 0
            info.gid = 0
            info.uname = ""
            info.gname = ""
            archive.addfile(info, io.BytesIO(data))
    tgz.parent.mkdir(parents=True, exist_ok=True)
    with (
        tgz.open("wb") as stream,
        gzip.GzipFile(
            filename="", fileobj=stream, mode="wb", compresslevel=9, mtime=0
        ) as compressor,
    ):
        compressor.write(archive_buffer.getvalue())


def write_sums(output_root: Path, files: Sequence[Path]) -> Path:
    """写入 SHA256SUMS，按文件名排序列出每个文件的校验值。"""

    lines = [
        f"{sha256_file(path)}  {path.name}" for path in sorted(files, key=lambda item: item.name)
    ]
    target = output_root / SUMS_NAME
    target.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return target


def build(output_root: Path = OUTPUT_ROOT) -> ReleaseArtifacts:
    """生成官方配置型 bundle，并在输出目录写入校验清单。"""

    manifest = read_manifest()
    check_manifest(manifest)
    output_root.mkdir(parents=True, exist_ok=True)
    tgz = output_root / TGZ_NAME
    with tempfile.TemporaryDirectory(prefix="ida-mcp-official-dsh-") as temporary:
        package_dir = stage_package(Path(temporary) / "staging")
        pack_tgz(package_dir, tgz)
    sums = write_sums(output_root, [tgz])
    return ReleaseArtifacts(tgz=tgz, sums=sums)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="build_official_dsh_bundle.py",
        description="生成官方配置型 DSH 插件的 Release 资产：bundle tgz 和 SHA256SUMS",
    )
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    _parser().parse_args(list(arguments) if arguments is not None else None)
    artifacts = build()
    print("已生成官方 DSH 插件 Release 资产：")
    print(f"- Release tag：{RELEASE_TAG}")
    print(f"- bundle：{artifacts.tgz}")
    print(f"- 校验值：{artifacts.sums}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
