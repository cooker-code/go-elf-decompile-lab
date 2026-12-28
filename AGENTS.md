---
id: go-elf-decompile-lab-agents
type: instructions
title: go-elf-decompile-lab Agent 操作指南（REA 逆向反编译）
status: draft
references:
  - go-elf-decompile-lab-hello-cli-v012
  - go-elf-decompile-lab-rea-setup-and-capabilities
  - go-elf-decompile-lab-skill-go-binary-decompile
---

# go-elf-decompile-lab Agent 操作指南

本文件面向进入本仓库的 AI Agent，说明如何使用已配置的 **REA（Reverse Engineer Anything）** 工具链（Skill、MCP、CLI 与 Ghidra 后端）对 `samples/hello-cli_v0.1.2_linux_amd64` 执行反编译与静态分析。

## 目标样本与分析边界

- 目标二进制：`/Users/blank/wangliang/gitcode/go-elf-decompile-lab/samples/hello-cli_v0.1.2_linux_amd64`
  - 格式：ELF64 小端 x86-64，Go 1.22.12，构建参数 `-s -w -X main.version=v0.1.2`
  - SHA-256：`ba291161bc35882bf4c9adec9c6ef64fef96f2d16148e987217e779f93097f0d`
- 已知关键业务函数地址（源自 `.gopclntab`）：
  - `main.main`：`0x48b6e0`（范围 `0x48b6e0` ~ `0x48b760`）
  - `main.run`：`0x48b760`（范围 `0x48b760` ~ `0x48ba8f`）
- 核对边界：`reference/main.original.go` 仅作为对照源码用于事后核对答案；执行独立逆向或反编译任务时，不得把 `reference/main.original.go` 的内容当作反编译证据，也不得在用户要求「独立反编译」前偷看源码。

## 已就绪的 REA 环境

| 组件 | 位置 / 注册方式 | 说明 |
| --- | --- | --- |
| **REA CLI** | `/Users/blank/.local/bin/rea`（包装脚本，指向 `rea-agents@7.2.0`） | 自动绑定 `Node.js 24.24.0`、`JAVA_HOME`（JDK 25）与 `GHIDRA_INSTALL_DIR`（Ghidra 12.2） |
| **REA MCP** | 已注册为 `rea`（T3 Code MCP 与 `/Users/blank/.gemini/config/mcp_config.json`） | 使用绝对路径启动 Node 24.24.0 + `rea.mjs mcp`，并注入 `GHIDRA_INSTALL_DIR` 与 `JAVA_HOME` |
| **REA Skill** | 项目级：`/Users/blank/wangliang/gitcode/go-elf-decompile-lab/.agents/skills/reverse-engineer-anything/SKILL.md`（优先）；用户全局：`/Users/blank/.gemini/config/skills/reverse-engineer-anything/SKILL.md` | 版本 `64`（288 tools），含 `references/` 按需参考文档；详细安装与工具清单见 [docs/rea-setup-and-capabilities.md](docs/rea-setup-and-capabilities.md) |
| **Go 反编译 Skill** | 项目级：`/Users/blank/wangliang/gitcode/go-elf-decompile-lab/.agents/skills/go-binary-decompile/SKILL.md` | 面向 Go ELF/PE/Mach-O 的端到端反编译 SOP、ABI/Ghidra 纠偏手册、混淆应对、重编译验证及 `.gopclntab` 辅助脚本 |
| **原生反编译引擎** | Ghidra `12.2`（`/Users/blank/.local/opt/ghidra-bottle/ghidra/12.2/libexec`）+ Adoptium OpenJDK `25.0.5.1`（`/Users/blank/.local/opt/jdk-25/Contents/Home`） | ARM64 macOS 原生反编译器已通过 `rea doctor --provider ghidra` 核验 |

> 提示：若当前会话是在注册 `rea` MCP 之前启动的，需重启客户端或开启新会话才能看到 `rea` MCP 工具；未加载 MCP 时可直接走下方 **CLI 路径**，二者使用同一套分析引擎和证据格式。

## Agent 使用 REA 的标准工作流

进入 Go 二进制逆向任务时，优先加载项目级 `go-binary-decompile` Skill（`/Users/blank/wangliang/gitcode/go-elf-decompile-lab/.agents/skills/go-binary-decompile/SKILL.md`），并配合项目级 `reverse-engineer-anything` Skill（`/Users/blank/wangliang/gitcode/go-elf-decompile-lab/.agents/skills/reverse-engineer-anything/SKILL.md`）按需选择 MCP 或 CLI 路径。关于 REA 的安装复现步骤与全部能力/工具清单，见 [docs/rea-setup-and-capabilities.md](docs/rea-setup-and-capabilities.md)。

### 方式一：通过 REA MCP（多步交互分析首选）

MCP 会话可复用同一个已导入的 Ghidra 实例，避免每次查询都重新冷启动 Ghidra（冷启动约 25 秒）。

1. **查看会话与后端状态（可选）**：调用 `binary_session({})`，确认 `ghidra` provider 可用。
2. **快速提取 Go 构建元数据（无需启动 Ghidra）**：
   - 调用 `inspect_go_binary`，参数 `{ "path": "/Users/blank/wangliang/gitcode/go-elf-decompile-lab/samples/hello-cli_v0.1.2_linux_amd64", "include_string_literals": true }`。
3. **打开 ELF 二进制**：
   - 调用 `open_binary`，参数 `{ "path": "/Users/blank/wangliang/gitcode/go-elf-decompile-lab/samples/hello-cli_v0.1.2_linux_amd64", "provider_id": "ghidra" }`。
4. **定位并反编译目标函数**：
   - 搜索函数：`search_procedures`（如按 `main` 过滤）或直接按地址定位 `0x48b760`（`main::main.run`）、`0x48b6e0`（`main::main.main`）。
   - 反编译函数：调用 `analyze_function`（默认返回 summary，完整结果保留在 `parent_evidence_id`；如需一次取回完整伪代码、汇编、调用关系与引用，传 `detail: "complete"`，或配合 `inspect_analysis_view` 按字段分页读取）。
   - 追踪引用与字符串：`procedure_references`、`search`、`read_bytes`、`inspect_native_instruction`。
5. **释放资源**：分析结束后调用 `close_binary` 关闭原生引擎会话。

### 方式二：通过 REA CLI（当前会话无 MCP 工具或需导出 JSON 时）

所有命令可直接在终端执行（`~/.local/bin/rea` 已在 `PATH` 前置且内置所需环境变量）：

```sh
# 1. 检查 REA 与 Ghidra 后端健康状态
rea doctor --provider ghidra --json

# 2. 提取 Go 构建信息与静态字符串（不启动 Ghidra，秒级返回）
rea inspect-go-binary /Users/blank/wangliang/gitcode/go-elf-decompile-lab/samples/hello-cli_v0.1.2_linux_amd64 --include-string-literals --json

# 3. 反编译 main.run（0x48b760），输出完整证据 JSON（含伪代码、汇编、调用图、字符串引用）
rea function /Users/blank/wangliang/gitcode/go-elf-decompile-lab/samples/hello-cli_v0.1.2_linux_amd64 0x48b760 --provider ghidra --detail complete --json

# 4. 反编译 main.main（0x48b6e0）
rea function /Users/blank/wangliang/gitcode/go-elf-decompile-lab/samples/hello-cli_v0.1.2_linux_amd64 0x48b6e0 --provider ghidra --detail complete --json

# 5. 仅查看反汇编指令或搜索符号
rea instructions /Users/blank/wangliang/gitcode/go-elf-decompile-lab/samples/hello-cli_v0.1.2_linux_amd64 0x48b760 --provider ghidra --json
rea search /Users/blank/wangliang/gitcode/go-elf-decompile-lab/samples/hello-cli_v0.1.2_linux_amd64 main --provider ghidra --json
```

> 若输出超过终端或上下文预算，将 `--json` 重定向到文件并用 `python3` / `jq` 或 `rea inspect-analysis-view` 提取 `normalized_result.pseudocode`、`normalized_result.callees` 等字段。

## 结论与排障约束

- **证据纪律**：每条结论须区分**直接观察到的事实**（伪代码/指令/地址/引用）、**推断**与**未知项**，并附带 `evidence_id` 与函数地址；不要把静态分析描述为已观测到的运行时行为，也不要把 Ghidra 生成的 C 风格伪代码直接等同于原始 Go 源码。
- **常见排障**：
  - 提示 Node 版本不兼容：确认调用的是 `/Users/blank/.local/bin/rea`（而不是 `/Users/blank/.npm-global/bin/rea`），或显式使用 `/Users/blank/.local/opt/node-v24.24.0-darwin-arm64/bin/node`。
  - 提示 Ghidra / JDK 不满足要求：确认 `JAVA_HOME=/Users/blank/.local/opt/jdk-25/Contents/Home`（本机默认 shell 可能指向 JDK 8）且 `GHIDRA_INSTALL_DIR=/Users/blank/.local/opt/ghidra-bottle/ghidra/12.2/libexec`，并用 `rea doctor --provider ghidra --json` 复核。
  - 若需为其他客户端（如 `codex`、`claude_code`）补注册 REA MCP，先运行 `rea setup --client <id> --dry-run --json` 核对变更后再应用。
