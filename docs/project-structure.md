# 项目结构

本文件只说明与 Release 发布、DSH 插件安装和文档入口直接相关的模块。其余源码模块
在涉及它们的任务中另行补充，这里不展开。

## 顶层文件

| 路径 | 作用 |
| --- | --- |
| `dsh-plugin-official/` | 当前默认入口：官方 IDA MCP 的 DSH 配置型插件源目录 |
| `scripts/build_official_dsh_bundle.py` | 生成官方插件的 Release 资产：bundle tgz 和 `SHA256SUMS` |
| `tests/unit/test_official_dsh_bundle.py` | 校验官方 bundle 清单、可移植启动配置、打包内容和校验值 |
| `dist/official-dsh-release/` | 官方 bundle 的构建产物；`dist/` 已在 `.gitignore` 中忽略，不提交 |
| `dsh-plugin/` | 旧 fork 的 DSH 插件源目录，保留用于本机开发安装和回退 |
| `scripts/build_dsh_release.py` | 旧 fork 的 Release 构建脚本，生成旧 bundle tgz、wheel 和 `SHA256SUMS` |
| `tests/unit/test_dsh_release.py` | 校验旧 fork 的构建产物与清单字段 |
| `dist/dsh-release/` | 旧 fork 的 Release 构建产物；不提交 |
| `pyproject.toml` | 旧 fork 的 Python 包配置：包名 `ida-re-mcp`、版本 `1.0.0.dev0`、Python 3.13、命令入口 `ida-re-mcp = ida_re_mcp.cli:main` |
| `config.toml` | 旧 fork 本机开发用的配置，`ida_dir` 指向开发机上的 IDA；官方插件不使用它 |
| `data/`、`logs/` | 旧 fork 本机开发时的分析数据和日志；不提交。官方 MCP 的状态目录不同 |

## 官方 MCP 的 DSH 插件与发布

官方 MCP 的服务源码不在本仓库中，由 uv 从 PyPI 安装固定版本
`ida-mcp==20261222.0.1`。本仓库只保存配置型插件和打包脚本：

- `dsh-plugin-official/package.json`：bundle 清单。声明包名
  `@local/ida-mcp-official`、版本 `1.2.0`、`license: MIT`、
  `dsh.bundle.patch` 指向的 `./cordis.patch.yml`、`files` 打包范围和
  `exports` 中的 locale、图标资源。清单不含安装脚本。
- `dsh-plugin-official/cordis.patch.yml`：**本机开发专用** patch，行 id 为
  `ida-official-mcp`，客户端为 `@deepseek-ai/dsh-mcp-client`，`serverName` 为
  `ida`。它的 `command` 指向本机 uv 绝对路径，`env` 中有本机 `IDADIR`，
  固定参数为 `tool run --python 3.13 --from ida-mcp==20261222.0.1 ida-mcp
  stdio --agent=dsh`。源码文件保留给本机现有安装，打包脚本不会把它直接复制到
  Release 中。
- `dsh-plugin-official/locale/en.json`、`locale/zh.json`、`icon.svg`：插件在
  DSH 界面显示的标题、说明和图标。
- `dsh-plugin-official/README.md`、`LICENSE`：插件说明和 MIT 许可证，会进入
  Release bundle。
- `scripts/build_official_dsh_bundle.py`：Release 构建脚本。它检查清单固定为
  `@local/ida-mcp-official` 1.2.0、MIT、无安装脚本、必要资源齐全；在隔离的临时
  目录中复制白名单资源，并在内存中生成可移植的 `cordis.patch.yml`：`command`
  为 `uv`，`args` 固定启动官方 `ida-mcp==20261222.0.1`，`toolCallTimeoutMs`
  为 3900000，`failOnStartupError` 为 true，不包含 `cwd`、`env`、本机路径、
  wheel 地址或 `main` 分支内容。随后打成确定性的 `package/` 结构 tgz，并在
  `dist/official-dsh-release/` 写入
  `ida-mcp-official-dsh-1.2.0.tgz` 和只列该文件的 `SHA256SUMS`。脚本中的
  `BUNDLE_VERSION`、`RELEASE_TAG`、`TGZ_NAME`、`MCP_PACKAGE` 等常量决定版本、
  Release tag 和下载地址；不构建 Python wheel，不修改源目录。
- `tests/unit/test_official_dsh_bundle.py`：在不联网、不安装插件的前提下检查
  清单与固定版本、可移植 patch 的字段和参数、包内只有 7 个白名单资源、没有
  本机路径、tgz 可复现、`SHA256SUMS` 与 tgz 一致，以及构建不会改动源目录。

运行构建脚本的方式见 [README](../README.md) 的“开发”小节。构建成功不等于已经
发布；Release 上传和公开后的安装验证另行记录。

## 旧 fork 的 DSH 插件与发布（legacy）

以下模块保留为历史资料和回退方式，不再是默认入口；旧 Release 资产和校验值保持
原样：

- `dsh-plugin/package.json`：旧 bundle 清单，包名 `@local/ida-re-mcp`、版本
  1.1.0。`dsh-plugin/cordis.patch.yml` 是本机开发 patch，`serverName` 为
  `ida_re`，`command` 指向本仓库 `.venv\Scripts\python.exe`，`cwd` 指向本机
  仓库绝对路径。
- `dsh-plugin/locale/`、`dsh-plugin/icon.svg`：旧插件界面资源。
- `scripts/build_dsh_release.py`：旧构建脚本，用 `uv build --wheel` 生成
  `ida-re-mcp` wheel，在临时 staging 目录生成指向同一次 Release 中 wheel 地址的
  `cordis.patch.yml`，把 package 目录打成 npm 风格 tgz，并输出 tgz、wheel 和
  `SHA256SUMS`。清单版本与脚本不一致时构建失败，仓库里的本机 patch 不会被改写。
- `tests/unit/test_dsh_release.py`：检查旧 tgz 成员、固定版本 URL、校验值、
  清单显示信息和 wheel 内容。

## 旧 fork 安装后运行相关的源码（legacy）

- `src/ida_re_mcp/cli.py`：旧 fork 的命令行入口，子命令为 `serve`、`doctor`、
  `gc`，都接受 `--config`；不传时使用平台默认配置文件。
- `src/ida_re_mcp/config.py`：旧 fork 的配置模型和运行目录解析。默认策略为
  `authoring`、`debug_launch` 开启，`debug_attach`、`expert` 关闭；
  `default_config_path()` 决定平台配置文件位置，`RuntimePaths.discover()`
  决定平台数据和日志目录，并支持 `IDA_RE_MCP_DATA_ROOT`、
  `IDA_RE_MCP_LOG_ROOT` 覆盖。
- `src/ida_re_mcp/application.py`：旧 fork 的 `Application.open()` 读取配置、
  准备运行目录；`doctor` 报告 `runtime_paths`（data、logs、会话日志）和 worker
  探测结果；配置里有 `runtime.ida_dir` 时，把 `IDADIR` 传给 IDA 子进程。
- `src/ida_re_mcp/supervisor/backend.py`：启动旧 fork 的 IDA worker，合并父进程
  环境变量与显式配置的 `IDADIR`，因此未写配置文件时父进程环境中的 `IDADIR`
  仍然生效。

官方 MCP 不使用这些旧 fork 配置和 `data/` 目录，改用本仓库外的 `ida-mcp` 包、
`IDA 用户目录/mcp` 和 `IDA 用户目录/nexus`，详见
[official-mcp.md](official-mcp.md)。旧 fork 的 Release 安装步骤见
[dsh-release.md](dsh-release.md)。
