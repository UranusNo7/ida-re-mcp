## 2026-10-20 - Task: 将 ida-re-mcp 接入为 DSH 插件并适配本机 IDA Pro 9.2

### What was done

- 新增配置型 DSH bundle `dsh-plugin/`：把项目注册为 DSH 的 `ida_re` stdio MCP
  服务，工具以 `mcp__ida_re__<tool>` 暴露；bundle 复用项目现有 `config.toml`，
  不复制样本、不改变服务运行方式。
- 将 `config.toml` 的 `ida_dir` 指向本机 `D:\Tool\IDA`。
- 将 IDA 最低版本从 9.3 放宽到 9.2：静态分析在 9.2 上实测可用；动态调试仍要求
  9.3+，9.2 下调用调试会返回 `capability_unavailable`，不会启动会崩溃的调试
  worker。
- 兼容 IDA 9.2 启动时向 stdout 打印的 Qt 迁移横幅：doctor 改为读取探测输出的
  最后一行 JSON；探测 JSON 改为 ASCII 转义，避免中文输出受控制台编码影响。

### Testing

- `uv sync --locked` 成功，`.venv` 使用 Python 3.13.7。
- `uv run --locked ida-re-mcp doctor --config config.toml`：`healthy: true`，
  `worker.available: true`，`ida_kernel_version: 9.2`。
- `pytest tests/unit tests/integration -q`：553 passed。
- `pytest tests/ida -q -k "not debug"`（IDADIR=D:\Tool\IDA）：23 passed，
  9 deselected（9.2 不支持的调试用例）。
- 通过 DSH 插件实际调用链路验证：`workspace.create` 导入
  `tests/fixtures/bin/native_pe_x64.dll`，`operation.wait` 完成首次分析，
  `program.overview` 返回 12 个函数、11 个字符串、8 个导出项。
- `ruff format --check .`、`ruff check .` 通过；`basedpyright` 0 errors。

### Notes

- 改动文件：`README.md`、`config.toml`、`pyproject.toml`、
  `src/ida_re_mcp/{application.py,cli.py}`、
  `src/ida_re_mcp/supervisor/backend.py`、
  `src/ida_re_mcp/worker/{_ida.py,analysis.py,runtime.py}`、
  `tests/ida/{conftest.py,test_worker_e2e.py}`、
  `tests/unit/{test_python_process.py,test_supervisor_backend.py,test_worker_runtime.py}`；
  新增 `dsh-plugin/`。
- 本机原先没有 uv，已用 `python -m pip install --user uv` 安装 0.13.1；DSH 插件
  的启动命令固定使用项目 `.venv\Scripts\python.exe`，不依赖 uv 在 PATH 中。
- 插件已安装到 desktop profile：bundle `@local/ida-re-mcp`，Loader 条目
  `include:ida-re-mcp`，安装结果 `application: applied`。
- 回滚：删除 `dsh-plugin/`，恢复上述文件，使用插件管理器移除
  `@local/ida-re-mcp`；如只需停用，将 `include:ida-re-mcp` 设为 disabled。
- 已知限制：IDA 9.2 的动态调试被显式禁用；需要完整调试能力时请安装 IDA 9.3+。

## 2026-10-20 - Task: 适配更新后的 IDA Pro 9.5 并修复冷验证偶发失败

### What was done

- IDA 更新为 9.5 后重新验证插件链路：doctor 通过，静态分析与动态调试均可运行。
- 修复冷验证的偶发失败：IDA 关闭数据库后仍可能短暂占用文件，冷查询会随机出现
  `ida_open_failed` 或缺少输入 SHA-256。`_cold_overview` 现在最多重试 5 次
  （递增等待），覆盖这两种情况；重试耗尽后才按原错误上抛。
- 新增 `tests/unit/test_cold_validation_retry.py`；并把 `test_application_changes`
  的 fake backend 语义改为“从指定调用起持续不匹配”，使原有失败用例仍然成立。

### Testing

- `ida-re-mcp doctor`：`healthy: true`，`ida_kernel_version: 9.5`。
- `pytest tests/unit tests/integration -q`：555 passed。
- `pytest tests/ida -q`（IDADIR=D:\Tool\IDA）：32 passed，含 Windows 调试链路。
- `pytest tests/ida/test_stdio_e2e.py -q` 连续 3 次全部通过（修复前每 1 至 3 次
  会出现 1 个偶发失败）。
- `ruff format --check .`、`ruff check .` 通过；`basedpyright` 0 errors。
- 重启 DSH 插件后调用 `workspace.list` 正常返回。

### Notes

- 改动文件：`src/ida_re_mcp/application.py`、`tests/unit/test_application_changes.py`；
  新增 `tests/unit/test_cold_validation_retry.py`。
- 回滚：还原 `application.py` 的 `_cold_overview` 重试逻辑与新增测试，恢复
  `test_application_changes.py` 中的 `==` 比较即可。
- IDA 9.5 会输出若干 IDAPython 弃用告警（`getseg`、`get_first_seg` 等），只写入
  worker stderr 日志，不影响本次功能。

## 2026-10-24 - Task: 补充 DSH Release 链接安装与发布文档

### What was done

- README 的 DSH 小节改为 Release 安装说明：在 DSH 插件管理器中填 Release
  资产地址安装，不接受 URL 时下载 `.tgz` 后用绝对路径安装；说明 GitHub 自动
  生成的 Source code 压缩包不是安装包。
- 写明安装前置条件（uv、IDA 9.2+ / 动态调试 9.3+、许可证、首次运行联网）和
  IDADIR 的两种配置方式（MCP 条目环境变量，或平台默认 `config.toml` 的
  `runtime.ida_dir`），并记录默认安全策略（`debug_attach`、`expert` 关闭）。
- 保留本机源码 patch 作为本机开发方式，明确它使用本机绝对路径，不能作为其他
  人的安装教程。
- 新增 `docs/dsh-release.md`：Release 资产、构建命令与产物、发布步骤、安装、
  升级和故障排查。
- 新增 `docs/project-structure.md`：只说明与本次发布和安装相关的模块。

### Testing

- 尚未验证：本地冒烟、Release 上传与远程安装验证由发布流程执行，最终证据待
  补齐后另外追加记录。
- 已核对文档事实来源：`scripts/build_dsh_release.py`（选项只有 `--uv`、产物
  固定写入 `dist/dsh-release`、固定 tag 与 wheel 地址）、
  `dsh-plugin/package.json`（版本 1.1.0、MIT、files 清单）、
  `src/ida_re_mcp/config.py`（平台默认路径与默认策略）、
  `src/ida_re_mcp/cli.py`（serve / doctor / gc）；并检查了当前构建产物
  `dist/dsh-release/` 的 tgz 成员、生成的 `cordis.patch.yml` 和 `SHA256SUMS`。

### Notes

- 改动文件：`README.md`（只替换 DSH 小节）、新增 `docs/dsh-release.md`、新增
  `docs/project-structure.md`、`progress.md`（追加本条）。
- 回滚：还原 README 的 DSH 小节，删除新增的两个 docs 文件，删除本条 progress
  记录；不修改更早的历史记录。
- 未执行：git commit / push / tag、GitHub Release 上传、DSH profile 安装变更。

## 2026-10-24 - Task: 记录 DSH Release 本地验收结果

### What was done

- 追加本次 DSH Release 的本地验收记录：最终构建产物、tgz 与 wheel 内容检查、
  隔离环境真实安装、doctor 检查、官方 MCP 客户端全链路调用和全量测试结果。
- 远程发布之后才可能验证的部分（真实 Release URL 安装、实际 DSH profile 安装、
  界面图标渲染）保持待验证，不提前记为成功。

### Testing

- 最终构建 `dist/dsh-release/` 成功，之后不再重建；tgz 含 7 个成员，通过白名单、
  metadata、图标 XML、无安装脚本、无本机路径检查；wheel 共 70 个文件，不含
  IDA 运行时、IDA 许可证和样本文件。
- 在隔离的 pnpm 环境中真实安装 `@local/ida-re-mcp` 1.1.0 成功。
- 用绝对路径的 uv，从本地 wheel 在仓库外的工作目录、全新 UV 缓存运行
  `doctor`：`healthy: true`，IDA 9.5，Python 3.13，24 个工具。
- 用官方 MCP `ClientSession` 经真实 uv stdio 依次调用 initialize、list_tools、
  `workspace.list`、`workspace.create`（`native_pe_x64.dll`）、`operation.wait`
  和 `program.overview`，全部通过；`structuredContent` 完整，中文摘要正常，
  概览返回 13 个函数（IDA 9.5）。
- 全量 `pytest tests/unit tests/integration`：571 passed。
- `ruff format --check`（111 files）、`ruff check`、`basedpyright` 均通过，
  0 error。
- 尚未验证：GitHub 公开后的真实 URL 安装、实际 DSH profile 中的安装与持久化、
  图标在界面中的渲染；这些留待远程验收。

### Notes

- 改动文件：仅 `progress.md`（追加本条）；未改动 README、docs 和代码，避免
  改变 wheel 内容和哈希。
- 回滚：删除本条 progress 记录；已有文档与构建产物不受影响。

## 2026-10-24 - Task: 记录 DSH Release 远程最终验收结果

### What was done

- 追加 DSH Release 公开后的最终验收记录：发布提交与 tag、三份 Release 资产、
  匿名下载校验、公开 wheel 启动检查、用真实 Release tgz 在 DSH 中安装并调用
  工具，以及验收后恢复本机原有安装。
- 未改动 README、docs 和发布脚本，也未重新构建；Release 资产保持这次构建的
  三个文件不变。

### Testing

- 代码提交 `7eca55b` 已 push 到 `main`；annotated tag `dsh-v1.1.0` 已 push。
- GitHub Release 已公开（`isDraft=false`、`isPrerelease=false`）：
  https://github.com/UranusNo7/ida-re-mcp/releases/tag/dsh-v1.1.0
- 这次构建的三份资产固定为：
  - `ida-re-mcp-dsh-1.1.0.tgz`：
    `83db92c15760ce585e44f316141b8c07e0c528144b6e2c8ccaf576594bd2ef78`
  - `ida_re_mcp-1.0.0.dev0-py3-none-any.whl`：
    `4bf7b70e32a5c39df083597da217f4d81d23be499fee2036b287258436d4b3b8`
  - `SHA256SUMS`：
    `9818546ec2fd1c15503cb62da8a1f337dd1919088cb1ecb7a3056bd934cb7157`
- 不带 Authorization 的匿名 `Invoke-WebRequest` 下载三份资产，逐字节 SHA-256
  与本地及 GitHub 显示的 digest 一致。
- 用 uv 从公开 wheel URL（带指纹）运行 `doctor`：`healthy: true`，IDA 9.5，
  Python 3.13，24 个工具。
- 在 DSH 中用 `plugin_manager` 以真实 Release `.tgz` URL 安装，
  `application: applied`，版本 1.1.0。因本机 uv 不在 PATH 且需要保护原数据，
  测试时只临时替换启动命令中的 uv 绝对路径、`IDADIR` 和隔离的 data/log 目录，
  未改动 Release 包；随后真实调用 `workspace.list`（空）、`workspace.create`
  （`native_pe_x64.dll`）、`operation.wait`（succeeded）和 `program.overview`
  （13 个函数、11 个字符串、8 个导出），全部成功。
- 验收后移除试装的 tarball：同版本直接替换曾报 already-installed，按提示先
  remove 再 install 原 local 目录成功；移除临时 override，`application: applied`，
  `workspace.list` 再次返回原有 2 个项目，原 data/logs 未删除。
- 唯一未验证项：界面中的图标渲染（Tabbit CLI 注册不可用）；发布包内的图标 XML
  和 locale 资源已验证。

### Notes

- 改动文件：仅 `progress.md`（追加本条）；未触碰 README、docs、发布脚本，也未
  重新构建或修改 Release 资产。
- 回滚：删除本条 progress 记录；提交与 Release 不受影响。
- 本条记录之后由 lead 提交第二笔文档与日志改动，不改动 tag 和已上传资产。

## 2026-12-24 - Task: 停止维护 IDA 9.2 兼容

### What was done

- 移除 IDA 9.2 专项兼容：最低版本恢复为 9.3+，删除调试 worker 的版本门槛检查
  及其单元测试；保留对运行时启动提示横幅的通用解析。
- 更新 README、Release 文档、CLI 文案和发布包内 README 的版本要求为 9.3+。
  历史进度记录保持原样，现有 Release 资产未重新构建或发布。

### Testing

- 相关单元测试（worker runtime、supervisor backend、DSH release、CLI）共 41 个通过。
- 受影响 Python 文件 Ruff 格式与检查通过，basedpyright 0 errors。
- 本机 `ida-re-mcp doctor --config config.toml`：`healthy: true`，IDA 9.5。

### Notes

- 改动文件：`README.md`、`docs/dsh-release.md`、`progress.md`、
  `scripts/build_dsh_release.py`、`src/ida_re_mcp/{cli.py}`、
  `src/ida_re_mcp/supervisor/backend.py`、
  `src/ida_re_mcp/worker/{_ida.py,runtime.py}`、
  `tests/ida/test_worker_e2e.py`、`tests/unit/{test_supervisor_backend.py,test_worker_runtime.py}`。
- 回滚：恢复上述文件的上一版内容并删除本条记录。

## 2026-12-24 - Task: 将 DSH 默认入口迁移到官方 IDA MCP

### What was done

- 新增配置型 DSH 插件 `dsh-plugin-official/`，注册固定
  `ida-mcp==20261222.0.1` 为 `ida` stdio MCP；停止默认启用旧 fork，并保留
  `dsh-plugin/`、旧 Python 服务、原 `data/` 和 `dsh-v1.1.0` Release 作回退。
- 新增 `scripts/build_official_dsh_bundle.py` 生成只含配置与资源的确定性
  `ida-mcp-official-dsh-1.2.0.tgz` 和 `SHA256SUMS`；发布包移除本机路径，
  固定官方包版本，不构建新 Python wheel。
- 更新 README、`docs/official-mcp.md`、旧 Release 的 legacy 说明和项目结构文档。
  未合并上游归档提交的 Python 3.14/构建工具调整；未为版本回滚、报告、IL2CPP
  或调试另写脚本，旧能力随 fork 冻结保留。

### Testing

- 全量 `pytest tests/unit tests/integration -q`：580 passed；Ruff 格式/检查通过，
  basedpyright 0 errors。新增打包与旧发布的针对性测试 26 passed。
- 官方 MCP 在 DSH 内实测：`list_databases`、`reference`、`open_database`、
  `execute_python`、`save_database`、`close_database` 成功。临时 PE x64 样本
  枚举 13 个函数并取 Hex-Rays 伪代码，改名保存后关闭重开仍保留；执行超时 1 秒
  能返回错误，随后继续查询恢复。独立官方 stdio 验证 ELF x64、ELF ARM64 和
  `chimelib_dll.dll` 可反编译，函数数分别为 15、12、272。
- 本机切换：先停用 `include:ida-re-mcp` 再启用 `include:ida-official-mcp`，
  `application: applied`；回退开关时旧服务可列出原有 7 个工作区，再切回官方成功。
  未安装或测试官方 GUI 插件共享，未测试其他平台/IDA 版本或旧数据交官方读取。
- 发布与真实安装：提交 `edff2ca`、tag `dsh-v1.2.0` 已推送；GitHub Release 公开
  资产 `ida-mcp-official-dsh-1.2.0.tgz`（SHA-256
  `37f043a226d311dc3444c98a7bb57ca7f5a7007d797a28f55a4a8fef4071cb62`，2825 字节）
  和 `SHA256SUMS`。匿名下载逐文件哈希一致；`plugin_manager` 以真实 URL 安装
  1.2.0。因本机 DSH PATH 无 uv，直接激活报连接失败；临时 overlay 仅补 uv 绝对路径
  与 `IDADIR` 后激活成功，ARM64 样本枚举并反编译 12 个函数、正常关闭，随后
  临时覆盖与 Release 包已移除并恢复本机 `dsh-plugin-official` 安装。

### Notes

- 改动文件：`README.md`、`docs/official-mcp.md`、`docs/dsh-release.md`、
  `docs/project-structure.md`、`dsh-plugin-official/`（manifest/patch/locale/
  icon/README/LICENSE）、`scripts/build_official_dsh_bundle.py`、
  `tests/unit/test_official_dsh_bundle.py`、`progress.md`。
- 官方 MCP 的 `execute_python` 为任意 IDAPython；未设置旧 fork 的细粒度策略。
  官方工具需先配置 uv（PATH 或 command 绝对路径）和 IDADIR。
- 回滚：停用新插件并启用旧 `@local/ida-re-mcp`；旧 `dsh-v1.1.0` 资产与 `data/`
  未改。发布资产冻结，后续提交不重建或覆盖 `dsh-v1.2.0` 标签资产。
