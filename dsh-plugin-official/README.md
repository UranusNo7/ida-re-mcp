# ida-mcp DSH 插件（官方 MCP）

这个配置型 bundle 把 [Hex-Rays 官方 IDA MCP](https://github.com/HexRaysSA/ida-mcp)
注册为 DeepSeek Harness 的 `ida` stdio MCP 服务，工具名为 `mcp__ida__*`。

服务固定使用 `ida-mcp==20261222.0.1`，由 uv 启动：

```powershell
uv tool run --python 3.13 --from "ida-mcp==20261222.0.1" ida-mcp stdio --agent=dsh
```

## 前置条件

- IDA Pro 9.4+ 和有效许可证，并已启用 `idalib`。
- uv 位于 DSH 进程可找到的位置；否则把 MCP 条目的 `command` 改为 uv 的绝对路径。
- 首次运行需要联网下载 Python 与轮子，建议先执行一次 MCP 启动或 `uv tool run` 预热。

## 配置

- 在 MCP 条目的 `env` 中设置 `IDADIR`，指向 IDA 安装目录；或在 IDA 工具运行用户下完成
  `py-activate-idalib.py` 初始化。
- 插件包不包含 IDA、许可证、样本或分析数据。
- 仓库中的 `cordis.patch.yml` 指向本机开发环境的 uv 和 IDA；对外发布包会移除这些
  本机绝对路径，并保留固定版本和 stdio 启动参数。

## 使用说明

优先使用官方 MCP 的 6 个工具：`open_database`、`reference`、`execute_python`、
`list_databases`、`save_database`、`close_database`。分析前先用 `reference` 查询
当前 API，再通过 `execute_python` 执行 IDAPython。

旧的 `ida-re-mcp` 插件与服务代码保留为历史归档和可选回退，不与官方 MCP 同时启用。
常规分析默认不用旧插件；需要历史版本回滚、报告或 IL2CPP 流程时，可作为离线工具查阅或
临时切换。
