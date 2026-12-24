# ida-re-mcp

本仓库现在把 **Hex-Rays 官方 IDA MCP** 作为默认入口：通过一个只含配置和资源的
DSH 插件，把官方 MCP 注册为 `ida` stdio 服务，工具名以 `mcp__ida__*` 提供给
Agent。官方服务固定使用 `ida-mcp==20261222.0.1`，DSH bundle 为
`@local/ida-mcp-official` 1.2.0。

早期的 `ida-re-mcp` 服务与 `@local/ida-re-mcp` 插件已转为旧 fork（legacy），
基于已归档的上游项目，继续保留在本仓库和 `dsh-v1.1.0` Release 中，只作历史资料
和回退选择，不再作为默认入口，也不承诺新功能。

## 要求

- IDA Pro 9.4 或更高版本、有效许可证，并已安装和启用 `idalib`。官方 MCP 要求
  IDA 9.4+；本仓库已经停止维护 IDA 9.2 兼容。
- [uv](https://docs.astral.sh/uv/)。运行 DSH 的进程要能找到 `uv`；`uv` 不在
  `PATH` 中时，把 MCP 条目的 `command` 改成 `uv` 可执行文件的绝对路径。
- 首次运行需要联网，由 uv 下载 Python 3.13 和 `ida-mcp==20261222.0.1` 及其
  依赖。插件不包含 Python 运行时、IDA、许可证或样本，也不承诺离线可用。
- 安装包不会写入本机路径，也不会自动发现 IDA 安装目录。安装者要在 DSH 的 MCP
  条目中设置 `IDADIR`，或者在运行 DSH 的同一用户下执行 IDA 自带的
  `py-activate-idalib.py`，把 IDA 安装目录写入当前用户的 `ida-config.json`。

## 安装官方 MCP 插件

已发布的安装入口是 `dsh-v1.2.0` 的 bundle 文件
`ida-mcp-official-dsh-1.2.0.tgz`：

https://github.com/UranusNo7/ida-re-mcp/releases/download/dsh-v1.2.0/ida-mcp-official-dsh-1.2.0.tgz

这个 Release 已公开，资产只有上述 tgz 和 `SHA256SUMS`，不包含新的 Python wheel。
安装前按下文确认 uv、`IDADIR` 和许可证；发布包不会自动补上这些环境配置。

1. 在 DSH 插件管理器中安装上述 `.tgz`。管理器不接受 URL 时，先下载同一个文件，
   再用它的绝对路径安装。GitHub Release 页面自动生成的 “Source code (zip /
   tar.gz)” 是仓库快照，不是安装包。
2. 先禁用旧插件 `@local/ida-re-mcp`（`include:ida-re-mcp`），再启用新插件
   `@local/ida-mcp-official`（`include:ida-official-mcp`）。两个插件不要同时
   运行，否则同一个 Agent 会同时看到两套 IDA 工具，容易选错。
3. 在新会话中调用 `mcp__ida__list_databases` 确认连接。分析时先用
   `mcp__ida__open_database` 打开样本；需要查询 API 时调用
   `mcp__ida__reference`，查询和修改调用 `mcp__ida__execute_python`；完成后用
   `mcp__ida__save_database` 保存，用 `mcp__ida__close_database` 释放数据库。

### 配置 uv 与 IDA 安装目录

- **uv 不在 PATH 中**：把该 MCP 条目的 `command` 改为 `uv` 的绝对路径。发布包
  默认的启动命令是：

  ```powershell
  uv tool run --python 3.13 --from "ida-mcp==20261222.0.1" ida-mcp stdio --agent=dsh
  ```

- **指定 IDA 安装目录**：在 MCP 条目的 `env` 中设置 `IDADIR`，值为 IDA 安装
  目录的绝对路径。这个 MCP 条目中的 `IDADIR` 优先级高于 `ida-config.json`，
  建议只写在该条目里，不要设为系统全局变量。
- **使用 IDA 激活配置**：也可以在运行 DSH 的同一用户下，用任意 Python 3 运行
  IDA 自带的激活脚本，它会写入 `ida-config.json`：

  ```powershell
  python "<IDA 安装目录>\idalib\python\py-activate-idalib.py" -d "<IDA 安装目录>"
  ```

  在 Windows 上，配置文件是 `%APPDATA%\Hex-Rays\IDA Pro\ida-config.json`；
  macOS 和 Linux 为 `~/.idapro/ida-config.json`。写入的值形如：

  ```json
  {
    "Paths": {
      "ida-install-dir": "D:\\Tool\\IDA"
    }
  }
  ```

- **首次启动较慢**：可以先在终端运行下面的命令，把 Python 3.13 和依赖下载到
  uv 缓存；它只检查命令能否启动，不会打开数据库：

  ```powershell
  uv tool run --python 3.13 --from "ida-mcp==20261222.0.1" ida-mcp --help
  ```

仓库里的 `dsh-plugin-official/cordis.patch.yml` 是本机开发用的配置，带有本机
uv 路径和 `IDADIR`，不要把它当作其他人的安装步骤；Release 打包脚本会在临时
目录生成去掉本机路径的可移植配置。

## 官方 MCP 工具与安全边界

官方 MCP 提供 6 个工具：

| 工具 | 作用 |
| --- | --- |
| `open_database` | 打开可执行文件、共享库、固件或已有 `.i64`/`.idb`，在 headless worker 中运行 IDA 自动分析 |
| `reference` | 按任务或名称查询 IDA Python API（`ida-domain` 及插件）的签名和示例 |
| `execute_python` | 在已打开的数据库上执行 IDAPython 与 `ida-domain` 代码，返回结果和 stdout/stderr |
| `list_databases` | 列出当前打开的 IDA 数据库、实例编号和后端类型 |
| `save_database` | 把重命名、注释、类型修改、字节补丁等保存到 `.i64` |
| `close_database` | 释放当前会话对该数据库的占用；最后一个占用释放时 headless worker 会保存并关闭 IDB |

`execute_python` 可以执行任意 IDAPython：读取和修改数据库、补丁字节，也能访问
worker 进程有权限访问的本机文件和资源。官方 MCP 没有旧 fork 的 `workspace`、
`change.prepare` / `change.apply` 或 `[policy]` 限制，安全边界是运行该服务的
操作系统用户权限和 DSH 对工具调用的授权。请只分析可信样本；处理不可信样本时
使用专用的低权限账户或隔离环境，不要用管理员账户运行，并保留 IDB 备份。
`reference` 和 `list_databases` 只读；`open_database`、`execute_python`、
`save_database` 可能写入或改变数据库文件。

## 旧 fork（legacy）与回退

旧 `ida-re-mcp` fork 的服务代码、`dsh-plugin/` 和 `dsh-v1.1.0` Release 继续
保留：

- 仓库中的旧源码和 `dsh-v1.1.0` Release 资产不删除，版本和校验值保持原样。
  旧 fork 的发布、安装和故障排查见 [docs/dsh-release.md](docs/dsh-release.md)。
- 官方 MCP 的 DSH bundle 只含配置和资源，不新建也不上传 `ida-re-mcp` 的
  Python wheel；官方服务由 uv 从 PyPI 安装固定版本 `ida-mcp==20261222.0.1`。
- 旧 fork 原有的工具、分析版本（revision）、报告、导出、动态调试和 IL2CPP 等
  增强只作为历史功能按需保留，当前没有新功能承诺。旧 fork 当前源码要求
  IDA 9.3+；重新安装历史 Release 时，以该 Release 的说明为准。

需要回到旧 fork 时：

1. 先禁用 `@local/ida-mcp-official`（`include:ida-official-mcp`），确保同一
   时间只启用一套 IDA MCP。
2. 重新启用本机已有的 `@local/ida-re-mcp`（`include:ida-re-mcp`）。如果旧插件
   已被移除，按 [docs/dsh-release.md](docs/dsh-release.md) 重新安装旧 Release
   `dsh-v1.1.0`，并为旧 fork 配置 uv 绝对路径和 `IDADIR`；旧 fork 也支持在
   平台配置文件中填写 `runtime.ida_dir`。
3. 旧 fork 的分析数据仍在原来的项目 `data/` 或平台用户数据目录
   `%LOCALAPPDATA%\ida-re-mcp`，安装或停用官方插件不会删除它们。切回后继续
   使用原有的 `workspace_id`。

## 数据目录

官方 MCP 默认把会话记录和状态放在 IDA 用户目录下：Windows 为
`%APPDATA%\Hex-Rays\IDA Pro\mcp` 和 `%APPDATA%\Hex-Rays\IDA Pro\nexus`，
macOS/Linux 为 `~/.idapro/mcp` 和 `~/.idapro/nexus`。`open_database` 打开的
样本如果在保存时生成 `.i64`，文件位于样本副本所在目录。这些位置与旧 fork 的
项目 `data/`、平台用户数据目录 `%LOCALAPPDATA%\ida-re-mcp` 不同，不会自动
迁移旧数据，也不会删除旧数据。详细说明、迁移步骤和已实测范围见
[docs/official-mcp.md](docs/official-mcp.md)。

## 开发

完整检查：

```powershell
./scripts/run_quality.ps1
```

构建官方插件的 Release 资产（只生成 `.tgz` 和 `SHA256SUMS`，写入
`dist/official-dsh-release/`，不提交）：

```powershell
uv run --locked python scripts/build_official_dsh_bundle.py
```

相关文档：

- [docs/official-mcp.md](docs/official-mcp.md)：官方 MCP 的安装配置、迁移、
  真实样本实测记录和安全边界
- [docs/dsh-release.md](docs/dsh-release.md)：旧 fork `dsh-v1.1.0` 的历史发布
  与安装资料
- [docs/project-structure.md](docs/project-structure.md)：官方插件与旧 fork 的
  相关模块说明

## 许可证

[MIT](LICENSE)
