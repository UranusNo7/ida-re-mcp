# 官方 IDA MCP 的使用与迁移

本仓库的默认入口是 Hex-Rays 官方 IDA MCP。仓库不复制或修改官方服务源码，只提供
一个给 DeepSeek Harness（DSH）使用的配置型插件，把官方 MCP 注册成名为 `ida`
的 stdio 服务，工具名以 `mcp__ida__*` 开头。

固定版本：

| 项目 | 值 |
| --- | --- |
| 官方 MCP 包 | `ida-mcp==20261222.0.1` |
| DSH bundle | `@local/ida-mcp-official` 1.2.0 |
| Release tag | `dsh-v1.2.0` |
| Release 资产 | `ida-mcp-official-dsh-1.2.0.tgz` |
| 安装入口 | https://github.com/UranusNo7/ida-re-mcp/releases/download/dsh-v1.2.0/ida-mcp-official-dsh-1.2.0.tgz |

`dsh-v1.2.0` 已公开，Release 包含上述 2825 字节的 tgz 和 `SHA256SUMS`，不包含新的
Python wheel。实际发布的版本和文件以 GitHub Release 页面为准。旧 fork 的
`dsh-v1.1.0` Release 与此无关，见 [README](../README.md) 和
[dsh-release.md](dsh-release.md)。

## 前置条件

- **IDA Pro 9.4 或更高版本**，有有效许可证，并且安装中已启用 `idalib`。官方
  MCP 要求 IDA 9.4+ 和 idalib；本仓库已经停止维护 IDA 9.2 兼容。
- **uv**。DSH 进程要能在 `PATH` 中找到 `uv`，或者把该 MCP 条目的 `command`
  改为 `uv` 可执行文件的绝对路径。
- **联网**。首次启动由 uv 下载 Python 3.13、`ida-mcp==20261222.0.1` 和依赖，
  之后换版本或清理缓存时也会重新下载。bundle 不包含 Python 运行时、IDA、
  许可证、样本或分析数据，不承诺离线可用。
- **IDADIR 或 IDA 激活配置**。发布 bundle 不写死任何本机路径，也不自动发现
  IDA 安装目录；运行 DSH 的进程通常没有预先设置 `IDADIR`，需要由安装者配置，
  方法见下文“配置 IDA 安装目录”。

官方 MCP 的当前版本要求可查上游
[HexRaysSA/ida-mcp](https://github.com/HexRaysSA/ida-mcp)。本文档的安装步骤和
实测记录针对本仓库打包的固定版本，不替上游其他版本作保证。

## 安装 DSH 插件

1. 确认还没有同时启用旧的 `@local/ida-re-mcp`。在 DSH 插件管理器中安装上面
   “固定版本”表里的 `.tgz`；管理器不接受 URL 时，先下载该文件，再用它的绝对
   路径安装。GitHub Release 页面自动生成的 “Source code (zip / tar.gz)” 不是
   可安装的 bundle。
2. 安装后包名为 `@local/ida-mcp-official`，版本 1.2.0。它只包含
   `package.json`、可移植的 `cordis.patch.yml`、`locale/en.json`、
   `locale/zh.json`、`icon.svg`、`README.md` 和 `LICENSE`，没有 Python 代码、
   IDA、uv 或本机路径。
3. 如果旧插件仍在启用，先禁用旧 `@local/ida-re-mcp`
   （`include:ida-re-mcp`），再启用 `@local/ida-mcp-official`
   （`include:ida-official-mcp`）。一次只启用一个。
4. 在新会话中调用 `mcp__ida__list_databases`，确认官方 MCP 能连接。第一次调用
   可能因为下载 Python 3.13 和依赖而等待较久。

从旧 fork 迁移时，Agent 看到的工具前缀会从 `mcp__ida_re__*` 变成
`mcp__ida__*`，工具集合也从旧 fork 的大量分析工具变成下面的 6 个官方工具。
原先按旧工具名写好的提示词或流程需要相应改写。

### 可移植启动配置

Release 打包脚本在临时目录生成 `cordis.patch.yml`，内容是：

- 行 id：`ida-official-mcp`
- 客户端：`@deepseek-ai/dsh-mcp-client`
- `serverName`：`ida`
- `transport`：`stdio`
- `command`：`uv`
- `args`：`tool run --python 3.13 --from ida-mcp==20261222.0.1 ida-mcp stdio --agent=dsh`
- `toolCallTimeoutMs`：`3900000`
- `failOnStartupError`：`true`
- 不写 `cwd`、`env`、wheel 地址、`main` 分支内容或本机绝对路径

等价的手动启动命令是：

```powershell
uv tool run --python 3.13 --from "ida-mcp==20261222.0.1" ida-mcp stdio --agent=dsh
```

仓库中的 `dsh-plugin-official/cordis.patch.yml` 是给现有本机开发安装使用的，
其中包含本机 uv 绝对路径和 `IDADIR`，不应复制给其他机器。Release 包里的
`cordis.patch.yml` 才是不含本机路径的配置。

### 配置 uv

如果运行 DSH 的进程找不到 `uv`，在 DSH 中把这个 MCP 条目的 `command` 改成
`uv` 可执行文件的绝对路径，例如：

```text
C:\path\to\uv.exe
```

其余参数保持上面的固定值。首次启动前，可以先用同一个 `uv` 运行下面的命令，
把 Python 3.13 和依赖放进本机缓存；它只加载 CLI 帮助，不打开数据库：

```powershell
uv tool run --python 3.13 --from "ida-mcp==20261222.0.1" ida-mcp --help
```

### 配置 IDA 安装目录

官方 idalib 通过 `IDADIR` 环境变量，或通过 IDA 用户目录中的
`ida-config.json` 的 `Paths.ida-install-dir` 查找 IDA。任选一种方式，二者同时
存在时 `IDADIR` 优先：

1. **在 MCP 条目中设置环境变量**：把 `IDADIR` 写在这个 MCP 条目的 `env` 中，
   值为 IDA 安装目录的绝对路径，例如 `D:\Tool\IDA`。建议只给这个条目设置，
   不要设为系统全局变量，以免影响其他 IDA 工具。
2. **使用 IDA 自带的激活配置**：在运行 DSH 的同一用户下，用任意 Python 3 运行
   IDA 安装目录中的 `py-activate-idalib.py`。该脚本会把 IDA 安装目录写入当前
   用户的 `ida-config.json`：

   ```powershell
   python "<IDA 安装目录>\idalib\python\py-activate-idalib.py" -d "<IDA 安装目录>"
   ```

   在 Windows 上配置文件位于 `%APPDATA%\Hex-Rays\IDA Pro\ida-config.json`；
   macOS 和 Linux 位于 `~/.idapro/ida-config.json`。文件内容形如：

   ```json
   {
     "Paths": {
       "ida-install-dir": "D:\\Tool\\IDA"
     }
   }
   ```

除了安装 IDA Pro 和有效许可证外，还要确认 `idalib` 已启用；官方上游说明请参考
[HexRaysSA/ida-mcp](https://github.com/HexRaysSA/ida-mcp) 和 IDA 安装目录中的
`idalib/README.txt`。

## 官方 MCP 的六个工具

DSH 中以 `mcp__ida__<工具名>` 调用：

| 工具 | 用途 | 是否可能修改数据库 |
| --- | --- | --- |
| `open_database` | 打开可执行文件、共享库、固件或已有 `.i64`/`.idb`，在 headless worker 中执行 IDA 自动分析 | 会启动分析并可能写入 IDB |
| `reference` | 按任务或名称查询 `ida-domain` 和 IDA 插件的 Python API 签名、用法示例 | 只读 |
| `execute_python` | 在已打开的数据库上运行 IDAPython 和 `ida-domain` 代码，返回结果及 stdout/stderr | 可能修改数据库或本机资源 |
| `list_databases` | 列出当前打开的数据库、实例编号、后端类型和状态 | 只读 |
| `save_database` | 显式保存当前数据库，把重命名、注释、类型和补丁写入 `.i64` | 写入 IDB |
| `close_database` | 释放当前会话对数据库的占用；headless worker 在最后一个占用释放时保存并关闭 IDB | 释放占用时可能保存 IDB |

`open_database` 的 `load_options` 只在新启动 worker 时生效，不改变已打开的
GUI 数据库或复用的 worker。查询 API 时先用 `reference`，再在
`execute_python` 中使用 `db` 和 `ida_domain`，避免凭记忆猜 API 名称。

## 任意 IDAPython 的安全边界

`execute_python` 的 `code` 在 IDA worker 中作为 Python 执行，可以调用任意
IDAPython、读写数据库、修改函数名、类型、注释、补丁字节，也能访问该 worker
进程有权限访问的本机文件和资源。官方 MCP 没有旧 fork 的 `workspace` 隔离、
`change.prepare` / `change.apply` 两段修改，也没有 `[policy]` 中单独关闭
`expert`、`debug_attach` 的开关；这里的隔离边界是运行 MCP 的操作系统用户权限、
样本可信度和 DSH 对工具调用的授权。

实际使用时应做到：

- 只分析和执行可信来源的样本；处理不可信样本时，让 DSH、MCP 和 IDA 运行在
  专用的低权限账户、虚拟机或其他隔离环境中。
- 不要用管理员或高权限账户运行这个 MCP 服务；安装插件和配置 `IDADIR` 不会
  额外限制 `execute_python` 的能力。
- 执行修改前保留 IDB 备份。`save_database` 会把修改写回样本旁的 `.i64`，
  `execute_python` 也可能改变数据库状态。
- 本插件的传输方式固定为 stdio，不暴露网络端口；不要为了远程访问自行改为
  无认证的 HTTP 监听。

## 迁移与数据路径

从旧 fork 迁移到官方 MCP 时，插件启用状态和工具名会变化，分析数据则留在各自
原来的位置：

- 旧 fork 在项目开发方式下使用仓库的 `data/` 和 `logs/`；通过旧 Release 安装
  时使用平台用户数据目录（Windows 为 `%LOCALAPPDATA%\ida-re-mcp`，日志在其
  下的 `Logs`；macOS 为 `~/Library/Application Support/ida-re-mcp`；Linux 为
  `~/.local/share/ida-re-mcp`），数据根目录可由 `IDA_RE_MCP_DATA_ROOT` 覆盖。
- 官方 `ida-mcp` 默认把会话记录放在 `<IDA 用户目录>/mcp`；`ida-nexus` 的
  运行状态默认放在 `<IDA 用户目录>/nexus`。Windows 的 IDA 用户目录是
  `%APPDATA%\Hex-Rays\IDA Pro`，macOS 和 Linux 是 `~/.idapro`；`IDAUSR`
  可变用户目录。官方还支持用 `IDA_MCP_STATE_DIR` 和 `IDA_NEXUS_STATE_DIR`
  覆盖这两处状态目录。
- 官方 `open_database` 打开样本副本后，如果调用 `save_database`，生成的
  `.i64` 在样本副本所在目录，而不是旧 fork 的 `data/` 分析版本目录。

这两套目录和数据结构不同。启用或停用官方插件不会迁移、覆盖或删除旧 fork 的
`data/`、`logs/` 或平台用户数据，也不会把旧 fork 的 `workspace_id`、分析
版本（revision）、报告和导出结果转换成官方 MCP 的数据。迁移后需要重新用
`mcp__ida__open_database` 打开样本；如果仍要读取旧 fork 的版本、报告或
IL2CPP 结果，请按下面的回退步骤切回旧插件。官方 `open_database` 本身接受已有
`.i64`/`.idb` 路径，但把旧 fork 生成的数据直接交给官方 MCP 继续使用没有在本次
验证中测试。

### 回退到旧 fork

1. 禁用 `@local/ida-mcp-official`（`include:ida-official-mcp`）。
2. 启用已有的 `@local/ida-re-mcp`（`include:ida-re-mcp`）。如果旧插件已移除，
   按 [dsh-release.md](dsh-release.md) 重新安装 `dsh-v1.1.0` 的
   `ida-re-mcp-dsh-1.1.0.tgz`，并按旧文档为它配置 uv 绝对路径和 `IDADIR`
   （或平台配置文件中的 `runtime.ida_dir`）。
3. 旧数据仍在原位置，切回后可以继续使用原来的 workspace。旧 fork 当前源码
   要求 IDA 9.3+；重新安装历史 Release 时以其 Release 说明为准。

## 真实样本实测记录

以下记录来自本次在 Windows 主机、本机 IDA 9.5 环境中的验证，仅代表这些样本和
这个环境，不代表其他平台、其他 IDA 版本或所有样本。

### 在 DSH 内调用官方工具

在 DSH 中启用官方插件后，六个 `mcp__ida__*` 工具均有成功调用记录：

1. 用临时副本 `native_pe_x64.dll` 调用 `open_database`，返回的数据库状态为
   `idalib` 后端的 `current`。
2. 调用 `reference` 查询 API，返回 IDA Domain API 0.6.0 的参考结果。
3. 用 `execute_python` 调用 `db.functions.get_all` 得到 13 个函数，并取得函数
   的 Hex-Rays 伪代码。
4. 用 `execute_python` 把函数改名为 `official_dsh_saved_name`，随后
   `save_database` 在样本副本所在目录生成 `.i64` 文件。
5. 调用 `close_database` 返回 `final_lease: true`；重新打开同一数据库后，
   改名 `official_dsh_saved_name` 仍然存在。
6. `list_databases` 也能正常返回当前数据库列表。

### 独立的 uv stdio 测试

另用官方 MCP 的 uv stdio 启动方式直接测试了三个样本：`native_elf_x64.so`、
`native_elf_arm64.so` 和 `chimelib_dll.dll`。三个样本都执行成功并能反编译首个
函数，枚举到的函数数量分别为 15、12、272。

### 真实 Release 与回退开关

- 在未登录 GitHub 的网络请求中下载 `dsh-v1.2.0` 的 tgz 和 `SHA256SUMS`，资产
  哈希与发布清单一致。`plugin_manager` 以真实 Release URL 下载并安装
  `@local/ida-mcp-official` 1.2.0 成功。
- 本机运行 DSH 的进程 PATH 中没有 `uv`；直接使用 Release 中的默认
  `command: uv` 时，插件未能激活并提示 MCP 连接失败。随后用临时 overlay 仅为
  该 MCP 条目补充本机 uv 绝对路径和 `IDADIR`（不改 tgz 内的配置），官方服务
  成功激活，`list_databases`、打开 `native_elf_arm64.so`、用 `execute_python`
  枚举 12 个函数并反编译首个函数、`close_database` 全部成功。由此确认 Release
  安装与官方服务可用，也确认新用户必须完成上面的 uv 和 IDA 目录配置。
- 删除临时 overlay、卸载该 Release 包并重新安装来自本仓库的
  `dsh-plugin-official` 后，`include:ida-official-mcp` 为 active，
  `include:ida-re-mcp` 为 inactive；切换回旧 fork 时旧工具可以列出原有 7 个工作区，
  再次切回官方入口正常。原有 `data/` 和旧 Release 未被删除。

### 尚未实测的部分

- 没有安装官方 IDA GUI 插件，也没有测试在 IDA GUI 中打开、共享或切换数据库。
- 没有在其他操作系统、其他 IDA 版本或 IDA 9.4 上验证。
- 没有在全新的 DSH profile 中从 Release tgz 安装；本次是在现有 profile 中验证，
  并使用临时 overlay 补充 `uv` 路径与 `IDADIR`。
- 没有测试旧 fork 的分析数据直接交给官方 MCP 读取或继续编辑。
- 没有测试官方 MCP 的客户端主动取消在途调用；超时（1 秒）后再次
  `execute_python` 已实测能恢复并返回结果。

## 可选 GUI 插件（本次未实测）

官方上游支持安装 IDA GUI 插件。根据上游 README，没有 GUI 插件时官方 MCP 也能
以 headless 模式在 `idalib` worker 中工作；安装 GUI 插件后，headless worker 可以
在 `idat` 中运行并使用 IDA 自带 Python 和 IDA 中安装的插件，Agent 还可以在用户
明确要求时通过 `open_database` 的 `gui=true` 在 IDA GUI 中打开文件或与 GUI
中已打开的数据库交互。设置 `IDA_NEXUS_IDALIB_ONLY=1` 可以强制 worker 留在
MCP 的 Python 环境中。

上游给出的 GUI 插件安装方式包括（原样列出供参考，本仓库不打包该插件）：

```bash
uvx ida-hcli plugin install ida-mcp@https://github.com/HexRaysSA/ida-mcp
```

或使用 `hcli`：

```bash
hcli plugin install ida-mcp@https://github.com/HexRaysSA/ida-mcp
```

**本次验证没有安装、启用或测试 GUI 插件，也没有测试 `gui=true`、GUI 数据库
共享或 `idat` worker。** 上面的安装命令来自上游 README；使用前请确认会和当前
安装的官方 MCP 版本兼容，并会改动 IDA 用户目录下的插件。DSH 插件本身不执行
这些命令，只启动 stdio 的官方 MCP 服务。

## 故障排查

- **启用后连接失败或工具报告启动错误**：确认 `uv` 在 DSH 进程的 `PATH` 中，
  或已把 MCP 条目的 `command` 改成 `uv` 的绝对路径；确认首次运行可以联网，并先
  用上面 `uv tool run ... ida-mcp --help` 预热缓存，然后重新启用插件或重启 DSH。
- **报告找不到 IDA、`idapro` 无法加载或许可证错误**：确认 IDA 版本为 9.4+、
  许可证有效并已启用 `idalib`；确认运行 DSH 的进程能从 `IDADIR` 或
  `ida-config.json` 找到 IDA 安装目录。只给某个 MCP 条目设置了 `IDADIR` 时，
  从终端手工运行命令要额外设置同一个环境变量。
- **工具互相混淆或 Agent 选错工具**：确认旧的 `@local/ida-re-mcp` 已禁用，只
  启用 `@local/ida-mcp-official`；两个插件同时启用会同时暴露
  `mcp__ida__*` 和 `mcp__ida_re__*`。
- **首次连接超时**：通常是首次下载 Python 3.13 和依赖耗时较长。先在终端执行
  `uv tool run --python 3.13 --from "ida-mcp==20261222.0.1" ida-mcp --help`，
  再重启插件；如果网络需要代理，按 uv 的方式配置代理或镜像。
- **找不到旧分析数据**：官方 MCP 使用自己的状态目录，不会读取旧 fork 的
  workspace 或 revision。回退旧插件后，原有数据仍在旧位置；官方 MCP 也不会
  删除它们。
- **会话日志和运行状态位置**：默认在 IDA 用户目录下的 `mcp/sessions` 和
  `nexus`；可用 `IDA_MCP_STATE_DIR` 和 `IDA_NEXUS_STATE_DIR` 指定其他位置。
