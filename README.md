---
id: go-elf-decompile-lab-hello-cli-v012
type: guide
title: hello-cli Linux AMD64 ELF 逆向练习
status: draft
---

# hello-cli Linux AMD64 ELF 逆向练习

使用作者公开发布的 `hello-cli v0.1.2 linux_amd64` 二进制，练习识别 ELF 文件、提取 Go 函数信息、阅读 x86-64 汇编并分析条件分支。随后可在 Ghidra 中查看自动生成的伪代码，再对照同版本源码。

当前已完成样本下载与校验、静态分析、带调用名称注释的反汇编、Docker Linux 环境中的六种行为验证，以及 REA（`rea-agents@7.2.0`）+ Ghidra 12.2 + JDK 25 的反编译环境搭建与实测（已通过 REA 成功反编译 `main.run`）；文档为练习草稿，用户验收尚未进行。Agent 调用 REA 的详细指引见 [AGENTS.md](AGENTS.md)。

## 样本与目录

- 发布页：[hello-cli v0.1.2](https://github.com/dongzhenye/hello-cli/releases/tag/v0.1.2)。
- 下载地址：[linux_amd64 发布二进制](https://github.com/dongzhenye/hello-cli/releases/download/v0.1.2/hello-cli_v0.1.2_linux_amd64)。
- 格式：ELF 64 位、小端、x86-64，静态链接，普通符号信息已移除。
- 大小：1,331,352 字节，约 1.27 MiB。
- 编译器：Go 1.22.12；构建参数：`-s -w -X main.version=v0.1.2`。
- SHA-256：`ba291161bc35882bf4c9adec9c6ef64fef96f2d16148e987217e779f93097f0d`。已与作者发布的 `checksums.txt` 一致。

目录内容：

- `samples/`：ELF 原始发布文件和作者校验值。
- `scripts/inspect_go.py`：针对本样本的静态解析脚本，不执行样本。
- `analysis/main.main.asm`、`analysis/main.run.asm`：Intel 语法汇编，已给直接调用补上 Go 函数名。
- `analysis/functions.json`：1,660 个 Go 函数条目的名称与地址。
- `analysis/sections.json`、`analysis/build-info.txt`、`analysis/sample.json`：ELF 节信息、Go 构建信息及样本摘要。
- `analysis/behavior.json`：实际运行的输出、退出码和容器环境。
- `reference/main.original.go`、`reference/LICENSE`：v0.1.2 原始源码和 MIT 许可证，用来核对答案。源码并非反编译产物。

## 第一步：识别样本并重新生成分析结果

在当前 Mac 上执行：

```sh
cd /Users/blank/wangliang/gitcode/go-elf-decompile-lab
file samples/hello-cli_v0.1.2_linux_amd64
shasum -a 256 samples/hello-cli_v0.1.2_linux_amd64
python3 scripts/inspect_go.py
```

脚本使用 Python 标准库和 LLVM/GNU `objdump`；本机已有可用的 `/usr/bin/objdump`。它解析 ELF 节表、`.gopclntab` 中的 Go 函数元数据、`.go.buildinfo` 中的构建信息，再按函数地址反汇编。脚本针对当前样本及其 Go 元数据布局，不是通用反编译器。

`-s -w` 不会移除 Go 运行时所需的所有元数据，因此仍能从该样本恢复部分函数名称和地址。反汇编输出中的 `.text` 是代码节名称，具体业务函数以 `functions.json` 和对应汇编文件名为准。

## 第二步：运行，先观察行为

这个 ELF 无法由 macOS 原生执行。本机已实测可通过 Docker 的 Linux 环境及现有跨架构执行支持运行；容器自身为 ARM64，目标文件仍是 AMD64 ELF。

在本机使用已有镜像运行，下面命令不会拉取新镜像：

```sh
cd /Users/blank/wangliang/gitcode/go-elf-decompile-lab

docker run --rm --pull=never --network none --read-only \
  --mount "type=bind,source=$PWD/samples,target=/lab,readonly" \
  --entrypoint /lab/hello-cli_v0.1.2_linux_amd64 \
  node:24-alpine --version
```

删除末尾的 `--version` 可观察默认输出；换成 `--unknown`、`Alice` 或 `--version Alice` 可观察错误分支。以上命令依赖本机现有 Docker 环境；其他机器需自行具备对应的 Linux 架构或跨架构执行支持。

若在 x86-64 Linux 上，直接运行：

```sh
./samples/hello-cli_v0.1.2_linux_amd64
./samples/hello-cli_v0.1.2_linux_amd64 --version
./samples/hello-cli_v0.1.2_linux_amd64 --unknown
```

已验证：无参数打印问候语，`--version` 与 `-v` 打印版本，均返回 0；未知选项、多余位置参数及 `--version Alice` 均向标准错误输出信息并返回 2。验证使用的临时容器已删除。

练习问题：为什么 `--version Alice` 会报错，而不是打印版本？先根据行为提出假设，再从汇编找证据。

## 第三步：定位业务函数

当前 ELF 样本中的静态地址如下，右端地址不包含在函数范围内：

- `main.main`：`0x48b6e0` 至 `0x48b760`。
- `main.run`：`0x48b760` 至 `0x48ba8f`。

先读 `analysis/main.main.asm`，找到 `0x48b739` 的 `call main.run`，以及 `0x48b740` 的 `call os.Exit`。这是业务逻辑返回退出码后结束进程的路径。

再读 `analysis/main.run.asm`，先只关注调用与分支：

1. `0x48b880` 和 `0x48b8b3` 调用 `flag.(*FlagSet).Var`，注册参数。源码中的辅助函数经过内联，可能不会表现为同名独立调用。
2. `0x48b8d5` 调用 `flag.(*FlagSet).Parse`。随后 `test rax, rax` 和 `je 0x48b930` 区分解析是否成功；错误路径调用 `fmt.Fprintf`，用 `mov eax, 2` 设置返回值。
3. `0x48b935` 检查剩余位置参数数量；`0x48b940` 的 `jne 0x48b9e1` 跳到多余参数错误路径，最终返回 2。
4. `0x48b94b` 检查版本开关；`0x48b94e` 的 `je 0x48b99e` 决定进入默认问候还是版本输出。
5. 两条正常输出路径都调用 `fmt.Fprintln`，随后用 `xor eax, eax` 设置返回值 0。

`call` 表示调用函数，`cmp` 与 `test` 设置条件标志，`je` 在相等或零条件下跳转，`jne` 在不相等或非零条件下跳转。具体条件取决于前面的指令。

第一轮可以略过栈检查、`runtime.morestack_noctxt` 和垃圾回收写屏障路径，先还原业务判断。Go 使用自己的函数调用约定，不要直接套用 C 语言的寄存器传参规则。

## 第四步：自动反编译与源码核对

反汇编把机器码翻译为汇编指令；反编译进一步生成接近高级语言的伪代码。当前 `.asm` 文件属于反汇编结果，没有自动还原出 Go 源码。

### 方式 A：使用 REA（推荐，面向 Agent 与命令行）

本机已配置 **REA（`rea-agents@7.2.0`，Skill + MCP + CLI）+ Ghidra 12.2 + OpenJDK 25**，详细 Agent 使用规范见 [AGENTS.md](AGENTS.md)。

- **通过 Agent（MCP）**：在新会话或重启客户端后，直接要求 Agent 使用 `rea` 工具（`open_binary` → `analyze_function` `0x48b760` / `0x48b6e0` → `close_binary`）反编译并解释分支逻辑。
- **通过 CLI 验证或直接导出伪代码**：

```sh
# 确认 Ghidra 后端就绪
rea doctor --provider ghidra --json

# 读取 Go 构建信息
rea inspect-go-binary samples/hello-cli_v0.1.2_linux_amd64 --json

# 用 Ghidra 12.2 反编译 main.run（0x48b760）
rea function samples/hello-cli_v0.1.2_linux_amd64 0x48b760 --provider ghidra --detail complete --json
```

### 方式 B：手动使用 Ghidra GUI

1. 新建本地分析项目，导入 `samples/hello-cli_v0.1.2_linux_amd64`。
2. 打开导入文件并执行自动分析。自动恢复 Go 名称的能力取决于工具版本和分析器支持。
3. 使用跳转地址功能定位 `0x48b760`，结合 `functions.json` 确认并标注 `main.run`。
4. 在反编译窗口中识别参数解析、错误分支、版本输出与默认问候输出。
5. 自己写出条件顺序后，再打开 `reference/main.original.go` 核对。

不要把工具生成的 C 风格伪代码等同于原始 Go 源码；原始注释、局部变量名和部分源代码结构可能无法恢复。此次材料整理已读取源码，不能作为完全不看源码的独立还原实验。

完成练习时，应能用具体的条件跳转和调用说明：解析错误检查在前，多余位置参数检查随后，最后才检查版本开关。这就是 `--version Alice` 返回错误的原因。
