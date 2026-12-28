---
id: go-elf-decompile-lab-rea-setup-and-capabilities
type: guide
title: REA（Reverse Engineer Anything）安装指南与能力工具全景
status: draft
references:
  - go-elf-decompile-lab-hello-cli-v012
  - go-elf-decompile-lab-agents
  - go-elf-decompile-lab-decompile-process
---

# REA（Reverse Engineer Anything）安装指南与能力工具全景

本文档基于 **REA 官方文档（[rea.tools](https://rea.tools) / [github.com/morluto/rea](https://github.com/morluto/rea)）** 与本机实际安装的 **`rea-agents@7.2.0` 源码及运行时产物** 整理，说明 REA 的完整安装配置流程（含项目级 Skill 部署），并按代码实现系统盘点 REA 提供的核心能力、分析引擎与全部 288 个 MCP 工具 / 231 个 CLI 命令。

> [!NOTE]
> **核实边界说明**：本文对“代码与官网声明支持的能力”与“本机实测已安装就绪的组件”作明确区分。本机当前已实测通过 `rea doctor --provider ghidra --json` 核验（Node.js 24.24.0 + OpenJDK 25.0.5.1 + Ghidra 12.2 + Antigravity MCP），其余可选引擎（如 IDA、Hopper、Kuna、JADX 等）在文中标注为“按需配置”。

## 一、REA 定位与整体架构

**REA（Reverse Engineer Anything）** 是一个开源（MIT 协议）的逆向工程编排层，以单一 npm 包 **`rea-agents`**（MCP 注册名 `io.github.morluto/rea`）同时提供：

1. **MCP Server**（面向 AI 编程 Agent，共暴露 **288 个工具**、**19 个工具家族**、**6 个引导 Prompt**）；
2. **CLI 命令行工具**（共 **231 个子命令**，与 MCP 共享同一套核心引擎与证据模型）；
3. **Agent Skill**（`reverse-engineer-anything`，版本 `64`，内置路由策略、排障手册与证据纪律，现已部署至本项目 [.agents/skills/reverse-engineer-anything/SKILL.md](../.agents/skills/reverse-engineer-anything/SKILL.md)）。

REA 的核心定位不是替代 Ghidra/IDA 重写一个反编译器，而是**把分散在原生反编译器、静态格式解析器、调试器、插桩框架、抓包工具和浏览器自动化中的逆向能力，统一封装成结构化、可分页、可追溯 `evidence_id` 的本地取证接口**。所有分析均在本地执行，不上传目标文件。

```mermaid
flowchart TD
    U["用户 / AI Agent / 终端"] --> E1["项目级 Skill<br/>.agents/skills/reverse-engineer-anything"]
    U --> E2["MCP Server（288 工具 / 6 Prompt）"]
    U --> E3["CLI（231 命令，rea）"]

    E1 -->|"路由决策与证据纪律"| E2
    E2 --> C["REA 核心编排与证据层<br/>Summary-first · Evidence ID · Unknowns 台账 · 跨会话 Bundle"]
    E3 --> C

    C --> P1["内置免引擎解析器（开箱即用）<br/>Go / Rust / JS-Electron / .NET / ELF·PE·Mach-O 元数据 / SQLite / 归档等"]
    C --> P2["原生反编译引擎：Ghidra 12.2<br/>本机已安装并验证通过"]
    C --> P3["其他原生 / Android 深度引擎<br/>Hopper / IDA / Kuna / JADX / JEB（按需配置）"]
    C --> P4["动态运行时与外部专用工具<br/>Frida / GDB / Rizin / Playwright / ADB / TShark / Binwalk 等（按需配置）"]

    classDef core fill:#dbeafe,stroke:#2563eb,color:#1e3a8a;
    classDef ready fill:#dcfce7,stroke:#16a34a,color:#14532d;
    classDef optional fill:#fef3c7,stroke:#d97706,color:#78350f;

    class U,E2,E3,C core;
    class E1,P1,P2 ready;
    class P3,P4 optional;
```

## 二、如何安装 REA（官方标准方案 + 本机实装复现）

### 2.1 前置运行环境要求（依据 `package.json` 与 `install.sh`）

| 依赖项 | 官方代码硬性要求 | 本机实装版本与路径 |
| --- | --- | --- |
| **操作系统** | macOS、主流 64 位 Linux、Windows（PowerShell / WSL2；部分底层工具如 Hopper 仅支持 macOS/Linux） | macOS ARM64（Darwin 26.6.2） |
| **Node.js** | `^22.23.4 \|\| ^24.22.1 \|\| >=26.12.1`（`package.json#engines.node` 与 `install.sh` 严格校验） | `v24.24.0`（`/Users/blank/.local/opt/node-v24.24.0-darwin-arm64/bin/node`） |
| **npm** | 随 Node.js 提供，用于安装 `rea-agents` | 随 Node 24 提供（全局前缀 `~/.npm-global`） |
| **Java JDK**（使用 Ghidra / JADX / Apktool 时需要） | 64 位完整 JDK；Ghidra 12.2 实测要求 **64-bit JDK 25+**（`rea doctor` 校验项 `ghidra-java`） | Adoptium OpenJDK `25.0.5.1`（`/Users/blank/.local/opt/jdk-25/Contents/Home`） |
| **Ghidra**（原生二进制反编译推荐开源后端） | 本地已安装的 Ghidra（含 `support/analyzeHeadless` 与匹配宿主架构的原生 `decompile` 可执行文件） | Ghidra `12.2`（`/Users/blank/.local/opt/ghidra-bottle/ghidra/12.2/libexec`） |

### 2.2 官方推荐的三种安装入口

#### 方式 A：一行交互式向导（官网首页推荐）

在目标项目之外的受信任目录运行（官网引导见 [rea.tools/get-started](https://rea.tools/get-started/)）：

```sh
npx rea-agents@latest setup
```

`rea setup` 会自动完成以下工作：
1. 检测本机已安装的 AI 编程客户端；
2. 生成只读变更计划并在修改前备份原有配置（例如 `~/.gemini/config/mcp_config.json.rea.backup`）；
3. 写入 `rea` MCP 服务配置，并安装配套的 `reverse-engineer-anything` Skill；
4. 可按需引导配置本地分析引擎（仅在用户明确同意后才处理 Hopper 等外部引擎，不会私自安装 Node/Java/Ghidra/IDA）。

> 如需先预览而不改动任何文件，可执行：`rea setup --client <客户端ID> --dry-run --json`。

#### 方式 B：全局 npm 安装或官方 `install.sh` 脚本

适合需要长期在终端直接执行 `rea` CLI 的场景：

```sh
# 1) 直接通过 npm 全局安装指定版本
npm install --global rea-agents@7.2.0

# 2) 或使用官方仓库的 install.sh（支持 --version / --dry-run / --no-setup）
# 源码位置：~/.npm-global/lib/node_modules/rea-agents/install.sh
bash install.sh --version 7.2.0 --no-setup
```

#### 方式 C：免安装零配置单次运行（适合 JS / Electron / 静态检查）

分析 JavaScript、Electron ASAR、Go 构建元数据等免原生反编译器场景时，可直接在终端临时调用：

```sh
npx -y rea-agents@7.2.0 inspect-go-binary /abs/path/to/binary --json
npx -y rea-agents@7.2.0 analyze-javascript-application /abs/path/to/app --detail complete --json > app-evidence.json
```

### 2.3 本机隔离环境配置实录（避免污染系统默认 Node / JDK）

当宿主机的默认 `node` 版本偏低或默认 `JAVA_HOME` 指向旧版 JDK（如 JDK 8）时，本机采用了**无污染隔离封装方案**，实际落盘配置如下：

1. **持久化 Provider 配置**（`~/.config/rea/rea.json`）：
   ```json
   {
     "GHIDRA_INSTALL_DIR": "/Users/blank/.local/opt/ghidra-bottle/ghidra/12.2/libexec",
     "JAVA_HOME": "/Users/blank/.local/opt/jdk-25/Contents/Home"
   }
   ```

2. **CLI 包装脚本**（`/Users/blank/.local/bin/rea`，置于 `PATH` 前列）：
   ```sh
   #!/bin/sh
   export JAVA_HOME="${REA_JAVA_HOME:-$HOME/.local/opt/jdk-25/Contents/Home}"
   export GHIDRA_INSTALL_DIR="${GHIDRA_INSTALL_DIR:-$HOME/.local/opt/ghidra-bottle/ghidra/12.2/libexec}"
   exec "$HOME/.local/opt/node-v24.24.0-darwin-arm64/bin/node" "$HOME/.npm-global/lib/node_modules/rea-agents/scripts/rea.mjs" "$@"
   ```

3. **MCP 服务注册**（以 Antigravity 的 `~/.gemini/config/mcp_config.json` 为例）：
   ```json
   {
     "command": "/Users/blank/.local/opt/node-v24.24.0-darwin-arm64/bin/node",
     "args": ["/Users/blank/.npm-global/bin/rea", "mcp"],
     "env": {
       "GHIDRA_INSTALL_DIR": "/Users/blank/.local/opt/ghidra-bottle/ghidra/12.2/libexec",
       "JAVA_HOME": "/Users/blank/.local/opt/jdk-25/Contents/Home"
     },
     "timeoutSeconds": 450
   }
   ```
   > 关键参数提示：`timeoutSeconds: 450` 给足了 Ghidra 冷启动与大二进制分析的客户端超时余量（Ghidra 服务端默认启动超时为 330 秒，可通过 `update_analysis_settings` 调整 `ghidra.startup_timeout_ms`）。

4. **安装验收命令**：
   ```sh
   rea doctor --provider ghidra --json
   ```
   核对输出中 `healthy: true`，且 `scope_checks` 下的 `node`、`ghidra`、`ghidra-headless`、`ghidra-native_decompiler`（`mac_arm_64/decompile` 匹配 `darwin/arm64`）、`ghidra-java`（`25.0.5.1`）全部为 `ok: true`。

### 2.4 项目级 Skill 部署方式与同步维护

本项目已将 `reverse-engineer-anything` Skill（版本 `64`，含 `SKILL.md` 及 9 份 `references/*.md` 专题手册）完整部署到项目级目录：

- 入口文件：[.agents/skills/reverse-engineer-anything/SKILL.md](../.agents/skills/reverse-engineer-anything/SKILL.md)
- 参考手册目录：[.agents/skills/reverse-engineer-anything/references/](../.agents/skills/reverse-engineer-anything/references/)
  - `native-and-artifacts.md`：原生二进制、托管程序集、归档与固件分析工作流
  - `javascript-applications.md`：ASAR、前端/Electron 代码还原、特性追踪与版本比对
  - `android-applications.md`：Android APK 类、方法、JNI 与静态引用分析
  - `runtime-observation.md`：Frida/GDB/Rizin/浏览器/Electron/Fiddler 运行时取证
  - `evidence-workflows.md`：Evidence 分页、跨工具引用、Unknowns 台账与重建校验
  - `environments.md` / `desktop-build.md`：Web 与 Linux 桌面应用的 AgentEnv（RL 练习环境）构建
  - `connection-and-recovery.md`：MCP 连接诊断、超时区分与恢复阶梯
  - `vb6-native-ocx.md`：VB6 原生可执行文件与 OCX 控件分析

> 升级提示：当使用 `rea update` 或 `npx rea-agents@latest setup` 升级 `rea-agents` 后，请从新版包内 `skills/reverse-engineer-anything/` 或全局目录同步更新本项目的 `.agents/skills/reverse-engineer-anything/`，以免 Skill 说明的工具清单与实际 MCP Server 版本漂移。

### 2.5 官方支持的 AI 客户端清单（共 40 个）

依据源码 `dist/application/SupportedClients.js`，`rea setup --client <id>` 原生识别并支持配置的客户端共计 **40 个**：

- **主流桌面与 IDE Agent**：`claude_code`、`claude_desktop`、`codex`、`cursor`、`windsurf`、`vscode`、`antigravity`、`gemini_cli`、`copilot_cli`、`cline`、`zed`、`trae`、`kiro`、`devin`、`opencode`、`codebuddy`、`workbuddy`、`lm_studio`、`junie`、`goose`、`amp`、`qwen_code`、`kimi`、`qoder`
- **其他支持客户端**：`commandcode`、`grok_build`、`grok_bot`、`omp`、`pi`、`hermes`、`droid`、`zcode`、`dsh`、`freebuff`、`mastracode`、`mcporter`、`fx`、`kilo`、`muse`、`vibe`

此外，`rea-agents` 包根目录还自带 `.claude-plugin/`、`.codex-plugin/`、`.cursor-plugin/` 插件声明，支持通过对应客户端插件市场安装。

## 三、REA 提供的核心能力体系

基于官网文档与 `rea-agents@7.2.0` 源码，REA 的能力可归纳为 **五大核心支柱**：

### 3.1 多形态静态逆向与格式解析（免引擎 + 深度反编译双层路由）

- **轻量免引擎专用解析器（秒级、只读、不执行样本）**：
  - **语言与运行时产物**：Go（`.go.buildinfo` 与静态 `(ptr, len)` 字符串，`inspect_go_binary`）、Rust（`cargo-auditable` 依赖与 `UniFFI` 接口）、.NET/CLI（PE 元数据、CIL 成员、BAML、`.resources`、Protobuf descriptor 恢复）、Unity IL2CPP（`global-metadata.dat` 与原生方法地址关联）、Flutter/Dart AOT、V8 Code Cache、Python（PyInstaller、`.whl`、`.pyc`）、Erlang BEAM、WebAssembly（WASM）、EVM 字节码、CUDA/HIP GPU Code Objects、LabVIEW RSRC、GGUF/Safetensors 模型声明。
  - **可执行格式与底层结构**：ELF（notes、dependencies、debug-link、unwind ranges、initializers、core dump、Linux 内核模块与 `CONFIG_*`）、PE（imports、certificates、load config、resources、overlay、unwind ranges、Windows `.lnk`、`.evtx`、NTFS Journal）、Mach-O（段/函数起始点、签名、Swift/ObjC 分发、`.ips` 崩溃日志、plist/nib/asset catalog/NSKeyedArchiver）、DWARF 编译单元、二进制安全加固检查（`inspect_binary_hardening`）、字节熵与字符串扫描、YARA/YARA-X 规则匹配。
  - **固件与硬件**：UEFI 固件卷与 NVRAM、ESP32/ESP8266 镜像与 ESP-IDF NVS、Devicetree（DTB）、固件架构/加载基址/中断向量表/MMIO 外设地址推断、Binwalk/Unblob 分区扫描与提取、sigrok 逻辑分析仪信号解码。
  - **包管理与容器**：ZIP/APK/IPA/DMG/MSIX/AppX/DEB/NuGet/VSIX/Maven-Gradle/OCI 镜像布局、SQLite 快照、安全发布暴露面审计（`audit_release_exposure`）。
- **原生二进制深度反编译（4 大后端，见源码 `NATIVE_ANALYSIS_PROVIDER_IDS`）**：

| Provider ID | 引擎名称 | 桥接实现（`bridge/`） | 典型适用场景 | 本机当前状态 |
| --- | --- | --- | --- | --- |
| `ghidra` | **Ghidra**（开源） | `bridge/ghidra/ReaGhidraBridge.java` 等 13 个 Java 桥接模块 | 跨平台 ELF/PE/Mach-O/固件/16位 DOS 反编译、类型定义、注释与检查点持久化 | **已安装并验证通过（12.2 + JDK 25）** |
| `hopper` | **Hopper Disassembler**（商业/免费 Demo） | `bridge/hopper_bridge.py` | macOS/Linux 快速反汇编与伪代码（Mach-O / ObjC / Swift 表现突出） | 未安装（按需配置） |
| `ida` | **IDA Pro / Hex-Rays**（商业，对接 `ida-pro-mcp`） | `bridge/ida/hexrays_queries.py` | 已有 IDA/Hex-Rays 授权或 `.idb`/`.i64` 数据库的深度分析（只读副本，不破坏原库） | 未配置（按需设置 `REA_IDA_MCP_CONFIG`） |
| `kuna` | **Kuna**（开源单文件反编译器） | 内置 CLI 封装 | 基于整程序缓存导出快速查询伪代码、汇编与调用关系 | 未配置（按需设置 `REA_KUNA_COMMAND`） |

> 补充说明：源码 `DOCTOR_PROVIDER_IDS` 还包含 `jadx`（Android APK 反编译，通过 `bridge/android/ReaJadxBridge.java`）和 `desktop_build`（Linux 桌面环境构建宿主）；此外还支持连接 **Rizin / Cutter**（`bridge/cutter/rea_bridge.py`）和 **JEB**（MCP 客户端）进行补充分析。

### 3.2 JavaScript / Electron / Web 应用全链路还原

- 无需原生反编译器即可解析打包的 `app.asar`、Electron Fuses（检查 `EnableNodeCliInspectArguments` 等安全熔丝）、压缩后的前端 Bundle，构建完整模块依赖图、跨进程 IPC 链路（Renderer → Preload → Main）、导出函数返回形状、API 契约，并支持与历史源码或运行时抓包结果对账（`compare_source_to_bundle`、`compare_static_and_observed_endpoints`）。

### 3.3 动态运行时取证与动静关联

- **原生动态调试与插桩**：Frida 会话管理与脚本注入、GDB/pwndbg 调试会话、Rizin 调试会话、LLDB 追踪（`bridge/native/rea_lldb_tracer.py`）、macOS 原生 UI/辅助功能观测（`bridge/native/ReaNativeUI.swift`）、Windows 进程采样、受控进程场景捕获（`capture_process_scenario`）。
- **Web / Electron / Android 实时观测**：Playwright 浏览器场景录制与截图对比、CDP 目标观测、Electron 实时窗口与脚本观测、ADB 全套设备操作（装包、拉文件、logcat、截屏、窗口/进程/服务枚举、bugreport 收集）。
- **网络流量离线解析**：HAR、Fiddler `.saz`、mitmproxy、aioquic `qlog`、以及基于 TShark/Wireshark 的 PCAP 协议与字段查询。
- **动静对账**：`correlate_static_and_runtime`、`reconcile_javascript_runtime`、`compare_process_captures`。

### 3.4 版本差分、重建验证与 Agent 练习环境（AgentEnv）

- **跨版本差分与补丁分析**：`compare_functions`、`match_native_functions`、`find_changed_behavior`、`compare_application_versions`、`compare_artifacts`、`compare_managed_members`、`compare_wasm_interfaces`。
- **重建覆盖率与验证闭环**：`build_reconstruction_obligation_ledger`（生成重建义务台账）、`evaluate_reconstruction_coverage`、`verify_reconstruction`。
- **AgentEnv（RL / 沙盒环境导出）**：将录制的 Web 会话或 Linux 桌面应用操作打包为本地可复现的 Agent 练习与评测环境（`export_environment_bundle`、`start_build_computer`、`export_build_environment`，对应 `bridge/agentenv/`）。

### 3.5 面向 AI Agent 的工程级护栏

1. **Summary-first 与按需分页**：大结果默认返回摘要并将完整记录保留在 `parent_evidence_id`，通过 `inspect_analysis_view` 按字段/分页读取，防止上下文溢出。
2. **Evidence ID 与可移植证据包**：每条结论绑定目标 SHA-256 与唯一 `evidence_id`，支持 `export_evidence_bundle` / `import_evidence_bundle` 跨进程续接调查。
3. **Unknowns 台账**：内置 `record_unknown` / `update_unknown` / `list_unknowns` / `verify_unknown_resolution`，强制追踪未解问题，避免模型用猜测掩盖证据缺口。
4. **反提示词注入隔离**：所有来自目标二进制、字符串、网页或抓包的内容均标记 `_meta.provenance.untrusted_content`，强约束将其视为“待分析数据”而非“可执行指令”。

## 四、REA MCP 工具全景目录（19 个家族，288 个工具）

以下统计与工具名完全提取自本机 `rea-agents@7.2.0` 的 `dist/mcp-catalog.json`（`toolFamilies` 映射，总计 **288 个 MCP 工具**）。使用 `rea setup --tool-families <家族名>` 可按需裁剪暴露给 Agent 的工具子集，或用 `--tool-catalog-profile hot-cold` 按需加载。

| 工具家族 | 数量 | 核心职责 | 全部工具清单 |
| --- | ---: | --- | --- |
| **`native`** | 51 | 原生二进制静态诊断、ELF/PE/Mach-O/内核/固件结构解析、GDB/Rizin/Cutter 调试、原生 UI 与调用观测 | `capture_native_ui_scenario`, `close_gdb_session`, `close_rizin_debug_session`, `cutter_command`, `demangle_swift`, `execute_rizin_command`, `gdb_console`, `gdb_session_status`, `identify_native_toolchain`, `inspect_apple_ips`, `inspect_binary_hardening`, `inspect_binary_layout`, `inspect_byte_entropy`, `inspect_devicetree`, `inspect_dwarf_units`, `inspect_elf_debug_link`, `inspect_elf_dependencies`, `inspect_elf_notes`, `inspect_elf_unwind_ranges`, `inspect_esp_nvs`, `inspect_file_strings`, `inspect_firmware_architecture_candidates`, `inspect_firmware_mmio`, `inspect_firmware_vector_table`, `inspect_kernel_build_config`, `inspect_kernel_module`, `inspect_macho`, `inspect_macho_function_starts`, `inspect_native_exports`, `inspect_native_initializers`, `inspect_pe_certificates`, `inspect_pe_imports`, `inspect_pe_load_config`, `inspect_pe_overlay`, `inspect_pe_resources`, `inspect_pe_unwind_ranges`, `inspect_plist`, `inspect_recorded_crash`, `inspect_signature`, `inspect_uniffi_library`, `inspect_windows_shortcut`, `inspect_with_objdump`, `list_architectures`, `list_cutter_sessions`, `observe_native_calls`, `observe_native_ui`, `rizin_debug_command`, `rizin_debug_session_status`, `sample_windows_process`, `start_gdb_session`, `start_rizin_debug_session` |
| **`direct`** | 43 | 针对已打开二进制的细粒度反汇编、伪代码、字节读写、符号/类型定义、注释与书签操作 | `address_name`, `address_to_file_offset`, `annotate_native_function`, `comment`, `current_address`, `current_document`, `current_procedure`, `define_native_data_types`, `goto_address`, `inline_comment`, `inspect_native_data_type`, `inspect_native_instruction`, `inspect_native_load_image`, `list_bookmarks`, `list_documents`, `list_names`, `list_procedures`, `list_segments`, `list_strings`, `next_address`, `prev_address`, `procedure_address`, `procedure_assembly`, `procedure_callees`, `procedure_callers`, `procedure_info`, `procedure_pseudo_code`, `procedure_references`, `read_bytes`, `read_function_instructions`, `resolve_containing_procedure`, `resolve_native_call_targets`, `search_bytes`, `search_instructions`, `search_procedures`, `search_strings`, `set_address_name`, `set_addresses_names`, `set_bookmark`, `set_comment`, `set_inline_comment`, `unset_bookmark`, `xrefs` |
| **`application`** | 36 | 应用级语义图谱、JS/Web 源码恢复与版本对比、重建覆盖率台账、AgentEnv 桌面构建机与分析视图分页 | `act_on_build_computer`, `build_reconstruction_obligation_ledger`, `check_build_task`, `close_build_computer`, `compare_application_versions`, `compare_javascript_export_shapes`, `compare_source_to_bundle`, `compare_static_and_observed_endpoints`, `evaluate_reconstruction_coverage`, `export_build_environment`, `export_environment_bundle`, `export_web_scripts`, `guided_workflows`, `inspect_analysis_settings`, `inspect_analysis_view`, `inspect_api_contract`, `inspect_evtx_archive`, `inspect_ntfs_journal`, `inspect_playwright_trace`, `mark_build_checkpoint`, `measure_build_task`, `project_android_application_graph`, `project_apple_application_graph`, `project_harmony_application_graph`, `read_guidance_section`, `record_build_consent`, `recover_javascript_sources`, `search_guidance`, `start_build_capture`, `start_build_computer`, `stop_build_capture`, `trace_application_feature`, `trace_javascript_semantics`, `trace_web_module_imports`, `trace_web_source_location`, `update_analysis_settings` |
| **`artifact`** | 34 | 跨生态成品与容器的免引擎静态剖析（Go/Rust/WASM/IL2CPP/Python/OCI/SQLite/YARA/信号/发布审计等） | `audit_release_exposure`, `compare_wasm_interfaces`, `decode_interface_builder`, `decode_signal_recording`, `extract_artifact`, `inspect_apk_signature`, `inspect_artifact`, `inspect_asset_catalog`, `inspect_baml`, `inspect_deb_package`, `inspect_desktop_application`, `inspect_erlang_beam`, `inspect_evm_interface`, `inspect_go_binary`, `inspect_gpu_code_objects`, `inspect_il2cpp_metadata`, `inspect_keyed_archive`, `inspect_labview_artifact`, `inspect_maven_gradle_metadata`, `inspect_model_artifact`, `inspect_nuget_nupkg`, `inspect_oci_image_layout`, `inspect_packet_capture`, `inspect_packet_fields`, `inspect_python_pyc`, `inspect_python_wheel`, `inspect_rust_binary`, `inspect_signal_decoders`, `inspect_sqlite_database`, `inspect_v8_code_cache`, `inspect_vsix_package`, `inspect_wasm_artifact`, `inspect_yara_matches`, `trace_dylib_resolution` |
| **`session`** | 25 | 目标会话生命周期、调用链构建、跨版本函数/产物比对、动静关联、Evidence Bundle 与 Unknowns 台账管理 | `binary_session`, `build_call_path`, `capture_process_scenario`, `close_binary`, `cluster_artifacts`, `compare_artifacts`, `compare_bundles`, `compare_functions`, `compare_process_captures`, `correlate_static_and_runtime`, `export_evidence_bundle`, `find_changed_behavior`, `get_evidence_bundle`, `get_navigation_context`, `import_evidence_bundle`, `inspect_address_context`, `list_unknowns`, `match_native_functions`, `open_binary`, `open_bundle_resources`, `record_unknown`, `reset_investigation`, `update_unknown`, `verify_reconstruction`, `verify_unknown_resolution` |
| **`adb`** | 24 | Android 设备与模拟器管理、包体/进程/日志/设置/界面采集与文件收发 | `capture_adb_screen`, `collect_adb_bugreport`, `inspect_adb_client`, `inspect_adb_device`, `inspect_adb_display`, `inspect_adb_package`, `inspect_adb_window`, `install_adb_package`, `list_adb_devices`, `list_adb_directory`, `list_adb_features`, `list_adb_packages`, `list_adb_processes`, `list_adb_services`, `pull_adb_file`, `pull_adb_package`, `push_adb_file`, `read_adb_logcat`, `read_adb_setting`, `resolve_adb_packages`, `start_adb_activity`, `start_adb_app`, `stop_adb_app`, `uninstall_adb_package` |
| **`enhanced`** | 16 | 高层增强型原生分析：单函数/批量反编译档案、调用图、特性与数值流追踪、ObjC/Swift 类型与分发元数据 | `analyze_function`, `analyze_swift_types`, `batch_decompile`, `binary_overview`, `decompile_all`, `find_xrefs_to_name`, `get_call_graph`, `get_objc_classes`, `get_objc_protocols`, `inspect_native_api`, `inspect_native_dispatch_metadata`, `inspect_procedure_hardware_instructions`, `trace_call_path`, `trace_feature`, `trace_native_ui_action`, `trace_native_values` |
| **`browser`** | 12 | 浏览器目标发现、Web Bundle 静态分析、Playwright 场景录制、截图对比与 HAR/SAZ/qlog 网络抓包分析 | `analyze_web_bundle`, `capture_browser_scenario`, `capture_web_screenshot`, `compare_web_captures`, `compare_web_screenshots`, `discover_webmcp_tools`, `inspect_web_event_listeners`, `inspect_web_network_capture`, `inspect_web_page`, `list_browser_targets`, `observe_web_execution`, `observe_web_session` |
| **`frida`** | 9 | Frida 动态插桩：设备/进程枚举、会话附加与恢复、脚本热加载与卸载 | `close_frida_session`, `frida_session_status`, `instrument_with_frida`, `list_frida_devices`, `list_frida_processes`, `load_frida_script`, `resume_frida_session`, `start_frida_session`, `unload_frida_script` |
| **`managed`** | 9 | .NET / CLR 托管程序集成员剖析、特征清单、托管-原生边界验证与 Protobuf 描述符恢复 | `compare_managed_members`, `import_managed_reconstruction`, `inspect_managed_artifact`, `inspect_managed_members`, `inspect_managed_native_boundaries`, `inventory_managed_features`, `project_managed_application_graph`, `recover_protobuf_descriptors`, `verify_managed_native_boundaries` |
| **`android`** | 6 | Android APK 类/方法反编译、JNI 绑定识别与静态交叉引用追踪（配合 JADX） | `inspect_android_class`, `inspect_android_jni_bindings`, `inspect_android_method`, `inspect_android_package`, `search_android_classes`, `trace_android_references` |
| **`electron`** | 6 | Electron 应用静态重建、Fuses 检查、实时页面观测、受控场景捕获与运行时对账 | `analyze_javascript_application`, `capture_electron_scenario`, `inspect_electron_fuses`, `inspect_electron_page`, `list_electron_targets`, `reconcile_javascript_runtime` |
| **`jeb`** | 4 | 连接本地 JEB MCP 服务打开工程、枚举单元与反编译条目 | `decompile_jeb_item`, `inspect_jeb_client`, `list_jeb_units`, `open_jeb_project` |
| **`uefi`** | 3 | UEFI 固件卷映射、文件提取与 NVRAM 变量区解析 | `extract_uefi_firmware`, `inspect_uefi_firmware`, `inspect_uefi_nvram` |
| **`apktool`** | 2 | 通过 Apktool 解码 Android 资源文件与清单 | `decode_android_resources`, `inspect_apktool_client` |
| **`firmware`** | 2 | 通过 Binwalk / Unblob 扫描与解包通用固件区域 | `extract_firmware`, `inspect_firmware_regions` |
| **`flutter`** | 2 | Flutter 构建识别与 Dart AOT 快照段/字符串池解析 | `identify_flutter_build`, `inspect_dart_aot` |
| **`javascript-runtime`** | 2 | Node / V8 等独立 JS 运行时目标发现与执行观测 | `list_javascript_runtime_targets`, `observe_javascript_runtime` |
| **`pcap`** | 2 | 通过 TShark / Wireshark 离线分析 PCAP 抓包摘要与协议明细 | `inspect_pcap_capture`, `inspect_pcap_client` |

### 4.1 内置 6 个 MCP 引导 Prompt（`mcp-catalog.json#prompts`）

除工具外，REA MCP Server 还提供 6 个标准化工作流模板：

| Prompt 名称 | 用途 |
| --- | --- |
| `investigate_feature` | 围绕某个功能特征开展结构化静态/动态调查 |
| `compare_application_versions` | 对比应用两个版本的行为与图谱变化，避免将缺失数据误判为未变化 |
| `verify_reconstruction` | 基于保留证据对比结果评估有限重建规格，防止过度外推全局等价性 |
| `trace_crash` | 将崩溃症状与静态调用/引用证据及可选进程捕获关联定位 |
| `audit_residual_unknowns` | 审计当前未解决 Unknowns 台账与修订完整性，防止悄悄关闭未答问题 |
| `prepare_bounded_process_capture` | 为行为取证设计有界命令、输入、观测项与停止条件 |

### 4.2 CLI 命令体系与可按需接入的外部工具

终端下 `rea --llms` 共注册 **231 个子命令**，除与 MCP 对应的全套 `inspect-*` / `analyze-*` / `compare-*` / `capture-*` / `function` / `instructions` / `search` 命令外，还提供运维与编排专用子命令：

- **安装与诊断**：`rea setup`、`rea doctor`、`rea config`、`rea capabilities`、`rea update`、`rea mcp`
- **输出控制全局参数**：`--json` / `--format <toon|json|yaml|md|jsonl|csv|tsv>`、`--filter-output`、`--columns`、`--token-count`、`--token-limit`、`--token-offset`、`--schema`、`--llms`、`--no-retain`

依据源码 `dist/domain/toolSetupRemediation.js`，REA 可按需协作的外部生态工具共 **25 项**（REA 本身不私自安装，全部需用户明确同意后配置）：

- **原生反编译与调试**：`ghidra`、`hopper`、`ida`、`kuna`、`rizin`、`gdb`、`objdump`、`pwntools`（另内置 `frida`、`lldb`、`cutter` 支持）
- **Android 逆向**：`adb`、`jadx`、`jeb`、`apktool`
- **Web / JS / 桌面环境**：`chromium`、`wakaru`、`mitmproxy`、`docker`、`agentenv`、`xprop`、`procps`
- **固件 / 协议 / 规则 / 信号**：`binwalk`、`unblob`、`tshark`、`wabt`、`yara`、`sigrok`

## 五、参考来源

- REA 官方网站：[https://rea.tools](https://rea.tools)（入门向导：[rea.tools/get-started](https://rea.tools/get-started/)、案例库：[rea.tools/showcase](https://rea.tools/showcase/)）
- REA 官方源码仓库：[https://github.com/morluto/rea](https://github.com/morluto/rea)（npm 包：[rea-agents](https://www.npmjs.com/package/rea-agents)）
- 本机核实源码与产物（`rea-agents@7.2.0`）：
  - `/Users/blank/.npm-global/lib/node_modules/rea-agents/package.json`
  - `/Users/blank/.npm-global/lib/node_modules/rea-agents/README.md`
  - `/Users/blank/.npm-global/lib/node_modules/rea-agents/install.sh`
  - `/Users/blank/.npm-global/lib/node_modules/rea-agents/dist/mcp-catalog.json`
  - `/Users/blank/.npm-global/lib/node_modules/rea-agents/dist/application/SupportedClients.js`
  - `/Users/blank/.npm-global/lib/node_modules/rea-agents/dist/domain/doctorProviderIds.js`
  - `/Users/blank/.npm-global/lib/node_modules/rea-agents/dist/domain/providerSelection.js`
  - `/Users/blank/.npm-global/lib/node_modules/rea-agents/dist/domain/toolSetupRemediation.js`
- 项目内关联文档：
  - [AGENTS.md](../AGENTS.md)
  - [README.md](../README.md)
  - [docs/decompile-process.md](./decompile-process.md)
  - [docs/decompile-comparison.md](./decompile-comparison.md)
  - [.agents/skills/reverse-engineer-anything/SKILL.md](../.agents/skills/reverse-engineer-anything/SKILL.md)
