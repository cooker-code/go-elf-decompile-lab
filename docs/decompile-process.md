---
id: go-elf-decompile-lab-decompile-process
type: guide
title: hello-cli v0.1.2 Go ELF 完整反编译过程
status: draft
references:
  - go-elf-decompile-lab-hello-cli-v012
  - go-elf-decompile-lab-agents
  - go-elf-decompile-lab-decompile-comparison
---

# hello-cli v0.1.2 Go ELF 完整反编译过程

本文档完整记录对目标 Linux AMD64 ELF 二进制 [hello-cli_v0.1.2_linux_amd64](../samples/hello-cli_v0.1.2_linux_amd64) 执行独立反编译的全流程：从 ELF 区段识别、Go 构建信息与 `.gopclntab` 元数据提取、REA 调用 Ghidra 反编译、内联调用与字符串/接口表关联恢复，到最终重建 Go 源码并串联全部证据链。

独立反编译阶段的还原度评估、可视化对比图与三处差异分析见 [decompile-comparison.md](./decompile-comparison.md)。

## 一、样本概述与分析边界

- **目标文件**：[samples/hello-cli_v0.1.2_linux_amd64](../samples/hello-cli_v0.1.2_linux_amd64)
- **文件格式**：ELF64（Executable and Linkable Format，可执行与可链接格式），小端序，x86-64
- **文件大小**：1,331,352 字节（约 1.27 MiB）
- **SHA-256**：`ba291161bc35882bf4c9adec9c6ef64fef96f2d16148e987217e779f93097f0d`
- **独立反编译约束**：生成 [code/main.go](../code/main.go) 与 [code/rea-ghidra.txt](../code/rea-ghidra.txt) 时仅读取目标二进制本身，不读取原始源码、README 或已有分析产物；[reference/main.original.go](../reference/main.original.go) 仅在全部还原完成后用于事后核对。

可执行文件内部并没有可直接解压的 `main.go` 源文件，但包含机器指令、只读字符串、函数名称、类型描述、源码行号、内联记录和构建参数等结构化数据。反编译的核心在于将这些分散在不同区段中的信息按地址与引用重新关联起来。

## 二、完整反编译流程与工具职责

### 2.1 端到端流程图

```mermaid
flowchart TD
    A["输入<br/>hello-cli Linux ELF 二进制"]

    A -->|"解析 ELF 结构"| B["识别区段、架构与地址映射"]

    B --> C[".go.buildinfo<br/>Go 版本、模块名、构建参数"]
    B --> D[".gopclntab<br/>函数名、地址、行号、内联信息"]
    B --> E[".text<br/>机器指令"]
    B --> F[".rodata / .data<br/>字符串、类型、全局变量"]
    B --> G[".itablink 等<br/>接口与具体类型的关联"]

    C -->|"确定 Go 1.22.12 和链接参数"| H["确定分析方式"]
    D -->|"从 1660 个函数记录中定位"| I["main.main 0x48b6e0<br/>main.run 0x48b760"]

    H --> J["REA 调用 Ghidra"]
    I -->|"指定函数地址"| J
    E -->|"提供机器指令"| J

    J --> K["C 风格伪代码<br/>调用关系、条件跳转、返回值"]

    K --> L["结合 Go 数据结构还原业务逻辑"]
    F -->|"解析字符串、版本号和变量"| L
    G -->|"识别 io.Writer 和 flag.Value"| L
    D -->|"补充被内联的函数及源码行号"| L

    L --> M["还原 Go 代码<br/>code/main.go"]

    M -->|"独立还原完成后"| N["与原始源码逐行对照"]
    O["reference/main.original.go"] -->|"仅用于事后核对"| N

    N --> P["38 / 41 行完全相同<br/>4 条业务路径静态一致"]
    N --> Q["Go 1.22.12 重编译实测<br/>9 组用例 5 路运行一致"]

    classDef source fill:#dbeafe,stroke:#2563eb,color:#1e3a8a;
    classDef success fill:#dcfce7,stroke:#16a34a,color:#14532d;
    classDef pending fill:#fef3c7,stroke:#d97706,color:#78350f;

    class A,C,D,E,F,G,I,J,K,L source;
    class M,N,P,Q success;
```

### 2.2 工具职责分工

| 工具 | 本次实际承担的工作 |
| --- | --- |
| **REA（Reverse Engineer Anything）** | 识别 Go 构建信息，调度 Ghidra 无头反编译引擎，输出结构化函数分析与 `evidence_id` 证据 |
| **Ghidra 12.2** | 反汇编 x86-64 机器码、分析控制流、恢复部分 Go 类型和调用关系，生成 C 风格伪代码 |
| **Python + `objdump`** | 直接解析 ELF 节表与 Go 运行时元数据，核对函数边界、内联记录、字符串长度、指令与返回值 |
| **Agent** | 综合伪代码、汇编、元数据与 Go ABI/标准库语义，重建可读的 Go 业务代码并记录推断边界 |

> 说明：最终的 Go 源码是综合各层证据重建的结果；REA 与 Ghidra 原生输出的是伪代码、汇编、类型信息与交叉引用，而非直接输出 Go 源码。

## 三、Go 二进制内部 ELF 区段详解

在 ELF 文件中，不同用途的数据按 **Section（区段）** 划分，通过虚拟地址和文件偏移互相引用。对样本执行 `objdump -h` 并解析节头表后，得到与本次分析相关的实际区段如下：

| ELF 区段 | 起始虚拟地址 | 文件偏移 | 主要内容 | 本次反编译用途 |
| --- | --- | --- | --- | --- |
| **`.text`** | `0x401000` | `0x1000` | CPU 执行的 x86-64 机器指令 | 恢复函数逻辑、调用、条件跳转与返回值 |
| **`.rodata`** | `0x48c000` | `0x8c000` | 只读数据、字符串、Go 类型描述及运行时元数据 | 恢复明文字符串、参数名、帮助信息、类型与版本号 |
| `.typelink` | `0x4cd760` | — | Go 类型描述表索引 | 辅助类型识别（本次未单独全量解析） |
| **`.itablink`** | `0x4cdd80` | `0xcdd80` | 接口实现表（`itab`）索引（24 项） | 核对接口（如 `io.Writer`）与具体类型（如 `*os.File`、`io.discard`）的对应关系 |
| `.gosymtab` | `0x4cde40` | — | 旧式 Go 符号表区段 | 本样本大小为 0 |
| **`.gopclntab`** | `0x4cde40` | `0xcde40` | 函数表、函数名、源码文件路径、PC-行号映射与内联元数据 | 在 `-s -w` 下定位业务函数、恢复行号与内联调用 |
| **`.go.buildinfo`** | `0x53b000` | `0x13b000` | Go 工具链版本、模块路径与构建参数 | 确定 Go 1.22.12、目标架构与 `-X main.version=v0.1.2` |
| **`.noptrdata`** | `0x53b1e0` | `0x13b1e0` | 不含 GC 指针的已初始化静态数据（含 `firstmoduledata` 等） | 定位 Go 运行时模块元数据，辅助解析内联调用树 |
| **`.data`** | `0x5406a0` | `0x1406a0` | 已初始化的全局变量 | 恢复 `main.version` 字符串头（`0x540720`）与 `io.Discard`（`0x5407a0`） |
| **`.bss`** | `0x544a60` | `0x144a60` | 运行时初始化的全局变量区 | 确认 `os.Stdout`（`0x544a70`）、`os.Stderr`（`0x544a78`）、`os.Args`（`0x544ce0`） |
| `.noptrbss` | `0x5a45c0` | — | 无需 GC 扫描的零初始化空间 | 辅助辨识运行时内部变量 |
| `.note.go.buildid` | `0x400f9c` | — | Go 构建 ID | 识别构建产物（本次未依赖其恢复业务） |
| `.shstrtab` | 无运行时加载地址 | — | ELF 区段名字符串表 | 识别上述区段名称 |

其中串联起整个反编译链条的是以下五类核心区段：

```mermaid
flowchart LR
    A[".go.buildinfo<br/>怎么编译的"] --> F["恢复 Go 程序"]
    B[".gopclntab<br/>有哪些函数、在哪里"] --> F
    C[".text<br/>函数执行了什么"] --> F
    D[".rodata / .data<br/>操作了什么数据"] --> F
    E[".itablink 与类型描述<br/>这些数据是什么类型"] --> F

    classDef key fill:#dbeafe,stroke:#2563eb,color:#1e3a8a;
    classDef result fill:#dcfce7,stroke:#16a34a,color:#14532d;
    class A,B,C,D,E key;
    class F result;
```

## 四、第一步：通过 `.go.buildinfo` 确定编译方式

使用 REA 内置的 Go 构建信息读取器（无需启动 Ghidra，不执行样本）：

```sh
rea inspect-go-binary \
  "/Users/blank/wangliang/gitcode/go-elf-decompile-lab/samples/hello-cli_v0.1.2_linux_amd64" \
  --json
```

直接从 `.go.buildinfo` 提取出如下元数据（Evidence ID：`ev_d0b4b37476e4859ecd3538042e8ff29fda1dec08c873f5917a6a597b203dc9d1`）：

```text
Go version: go1.22.12
Module: github.com/dongzhenye/hello-cli

-buildmode=exe
-compiler=gc
-ldflags="-s -w -X main.version=v0.1.2"

CGO_ENABLED=0
GOARCH=amd64
GOOS=linux
GOAMD64=v1

vcs=git
vcs.revision=26be6a66b427f543a3450fa64eb206d848299921
vcs.time=2025-10-14T05:18:12Z
vcs.modified=false
```

据此建立的分析前提如下：

| 观察到的构建字段 | 推断结论 | 对后续反编译的指导意义 |
| --- | --- | --- |
| `go1.22.12` | Go 1.22 工具链编译 | 按 Go 1.20+ `.gopclntab` 魔数 `f1ffffff` 与内存布局解析 |
| `GOARCH=amd64` | x86-64 指令集 | 按 Go amd64 寄存器调用约定解读参数与返回值 |
| `GOOS=linux` | Linux ELF 目标 | 确定操作系统 ABI 与标准库路径 |
| `CGO_ENABLED=0` | 纯 Go 静态链接，无 Cgo 混合调用 | 全部函数遵循 Go 运行时与调用约定 |
| `-s` | 移除常规 ELF 符号表 | 不能依赖 `.symtab` 定位函数，需转向 `.gopclntab` |
| `-w` | 移除 DWARF 调试信息 | 无法直接读取局部变量名与原始注释 |
| `-X main.version=v0.1.2` | 链接阶段覆写了包级字符串变量 `main.version` | 直接确认变量名为 `version` 且发布值为 `v0.1.2` |
| `Module: github.com/dongzhenye/hello-cli` | 主模块路径 | 快速区分业务代码与标准库/运行时代码 |

## 五、第二步：通过 `.gopclntab` 定位业务函数与源码位置

即便构建参数包含 `-s -w`，Go 运行时仍依赖 `.gopclntab`（PC-Line Table，程序计数器与源码行号映射表）在 `panic` 打印堆栈、栈回溯与内联帧展开时查找函数名和源码位置，因此该表被完整保留。

### 5.1 `.gopclntab` 内部关联机制

```mermaid
flowchart TD
    A[".gopclntab<br/>0x4cde40"]
    A --> B["表头 pcHeader<br/>函数数量与各子表偏移"]
    B --> C["funcnametab<br/>函数名称表 · 0xcdea0"]
    B --> D["filetab / cutab<br/>源文件与编译单元表"]
    B --> E["pctab<br/>指令地址与行号映射 · 0xe0b40"]
    B --> F["functab 与 _func 记录<br/>入口地址与元数据索引 · 0x116100"]

    C --> G["main.run"]
    D --> H["main.go"]
    E --> I["第 16、17、18、21、22 等行"]
    F --> J["0x48b760"]

    G --> K["建立函数名称、地址与源码行号的精确关联"]
    H --> K
    I --> K
    J --> K

    classDef key fill:#dbeafe,stroke:#2563eb,color:#1e3a8a;
    classDef done fill:#dcfce7,stroke:#16a34a,color:#14532d;
    class A,B,C,D,E,F key;
    class G,H,I,J,K done;
```

### 5.2 实际解析结果

- `.gopclntab` 起始虚拟地址：`0x4cde40`（文件偏移 `0xcde40`，头部前 16 字节：`f1ffffff000001087c06000000000000`）。
- 函数表总条目数：**1,660** 个函数记录。
- 业务 `main.` 前缀函数仅有 **2** 个：

| 函数名称 | 起始虚拟地址 | 结束边界地址 | 记录的源码起始行 |
| --- | --- | --- | ---: |
| `main.main` | `0x48b6e0` | `0x48b760` | 12 |
| `main.run` | `0x48b760` | `0x48ba8f` | 16 |

- 提取到的构建期源码路径（偏移 `0xe0b12`）：`/home/runner/work/hello-cli/hello-cli/main.go`。
- 其余 1,658 个条目均为标准库与运行时函数，其中与业务直接交互的关键调用包括：`runtime.newobject`、`runtime.morestack_noctxt`、`runtime.convTstring`、`os.Exit`、`fmt.Fprintf`、`fmt.Fprintln`、`flag.(*FlagSet).Parse`、`flag.(*FlagSet).Var`。

至此，分析范围已从 1.27 MiB、1,660 个函数精准收束到两个业务函数。

## 六、第三步：通过 `.text` 反编译并还原 `main.main()`

### 6.1 使用 REA 调度 Ghidra 反编译

```sh
rea function \
  "/Users/blank/wangliang/gitcode/go-elf-decompile-lab/samples/hello-cli_v0.1.2_linux_amd64" \
  0x48b6e0 --provider ghidra --detail complete --json

rea function \
  "/Users/blank/wangliang/gitcode/go-elf-decompile-lab/samples/hello-cli_v0.1.2_linux_amd64" \
  0x48b760 --provider ghidra --detail complete --json
```

REA 返回的结构化证据包含以下核心字段（完整伪代码已保存至 [code/rea-ghidra.txt](../code/rea-ghidra.txt)）：

| 字段 | 含义 |
| --- | --- |
| `procedure` | 函数名、入口地址与地址范围 |
| `pseudocode` | Ghidra 12.2 生成的 C 风格伪代码 |
| `assembly` | 对应函数的反汇编指令序列 |
| `callers` / `callees` | 调用者与被调用函数列表 |
| `referenced_strings` / `referenced_names` | 函数直接引用的字符串与符号名称 |
| `basic_blocks` | 基本块与控制流图边界 |
| `incoming_references` / `outgoing_references` | 指向与发出的交叉引用 |

### 6.2 `main.main`（`0x48b6e0`）伪代码与还原过程

Ghidra 输出的核心伪代码（省略运行时栈扩容检查 `runtime_morestack_noctxt`）：

```c
if (DAT_00544ce8 == 0) {
    runtime::runtime_panicSliceB(1,param_2,0);
}

code = main_run(
    &os::_os_File__implements__io_Writer__itab,
    DAT_00544a70,
    &os::_os_File__implements__io_Writer__itab,
    DAT_00544a78,
    DAT_00544ce0 +
        (uint)((dword)(-(DAT_00544cf0 + -1) >> 0x3f) & 0x10),
    DAT_00544ce8 + -1
);

os::os_Exit(code);
```

逐项还原步骤如下：

1. **确认调用链**：机器指令 `0x48b739 CALL 0x48b760` 与 `0x48b740 CALL 0x47dbe0` 查 `.gopclntab` 对应 `main.run` 与 `os.Exit`，得到骨架 `os.Exit(run(...))`。
2. **识别前两个全局参数（`os.Stdout`、`os.Stderr`）**：
   - 追踪同二进制中的 `os.init` 初始化过程：

   | 全局地址（`.bss`） | 初始化数据 | 确认对象 |
   | --- | --- | --- |
   | `0x544a70` | 文件描述符 `1`、`/dev/stdout` | `os.Stdout` |
   | `0x544a78` | 文件描述符 `2`、`/dev/stderr` | `os.Stderr` |

   - 两者均搭配接口实现表 `0x4cb5d8`，查其方法表指向 `os.(*File).Write`，与 Ghidra 识别出的 `os.File implements io.Writer` 一致。
3. **识别第三个参数（`os.Args[1:]`）**：
   - 64 位 Go 切片由连续 3 个 8 字节字组成：

   | 切片字段 | 含义 | `os.Args` 全局地址 |
   | --- | --- | --- |
   | `Data` | 底层数组指针 | `0x544ce0` |
   | `Len` | 切片长度 | `0x544ce8` |
   | `Cap` | 切片容量 | `0x544cf0` |

   - 指令先检查 `Len != 0`（否则触发 `runtime.panicSliceB(1, ...)` 越界保护），再将 `Len - 1`、`Cap - 1`，并将 `Data` 指针向后偏移 `0x10`（16 字节，即 64 位下 1 个 Go `string` 结构体的大小；容量减一后非零才偏移以防越界野指针）。
   - 结合 `os.init.0` 对 `0x544ce0` 的初始化逻辑，确认该表达式为 `os.Args[1:]`。

4. **关联总图与还原结果**：

```mermaid
flowchart TD
    A["main.main 的机器指令"]
    A --> B["函数调用地址"]
    A --> C["全局变量地址"]
    A --> D["切片计算指令"]
    A --> E["接口实现表"]

    B -->|"查 .gopclntab"| F["main.run → os.Exit"]
    C -->|"追踪 os.init 赋值"| G["os.Stdout、os.Stderr"]
    D -->|"长度减一、偏移 16 字节"| H["os.Args[1:]"]
    E -->|"解析 Write 方法"| I["io.Writer 参数类型"]

    F --> J["os.Exit(run(os.Stdout, os.Stderr, os.Args[1:]))"]
    G --> J
    H --> J
    I --> J

    classDef key fill:#dbeafe,stroke:#2563eb,color:#1e3a8a;
    classDef done fill:#dcfce7,stroke:#16a34a,color:#14532d;
    class A,B,C,D,E key;
    class F,G,H,I,J done;
```

```go
func main() {
	os.Exit(run(os.Stdout, os.Stderr, os.Args[1:]))
}
```

## 七、第四步：恢复 `main.run()` 签名与 `flag.NewFlagSet()`

### 7.1 将 Ghidra 的 7 参数与 24 字节返回值还原为 Go 签名

Ghidra 生成的 `main.run` 函数头：

```c
undefined1 [24]
main::main_run(
    io_Writer_itab *param_1, unsafe_Pointer param_2,
    io_Writer_itab *param_3, unsafe_Pointer param_4,
    undefined8 param_5, undefined8 param_6, undefined8 param_7
)
```

按照 64 位 Go 运行时数据布局重组（非空接口占 2 个机器字，切片占 3 个机器字）：

| Ghidra 拆分参数 | 底层含义 | 对应的 Go 参数 |
| --- | --- | --- |
| `param_1`、`param_2` | `itab` 指针 + 数据指针（16 字节） | `stdout io.Writer` |
| `param_3`、`param_4` | `itab` 指针 + 数据指针（16 字节） | `stderr io.Writer` |
| `param_5`、`param_6`、`param_7` | 底层数组指针 + `Len` + `Cap`（24 字节） | `args []string` |

总计 `2 + 2 + 3 = 7` 个机器字（56 字节），与 `.gopclntab` 中记录的 `main.run` 参数大小一致。

对于返回值，Ghidra 误判为 `undefined1 [24]`，但核对调用点 `main.main`（仅将返回值作为单个 `int` 传入 `os.Exit`）以及 `main.run` 内部全部 4 条返回路径（仅通过 `MOV EAX, 2` 或 `XOR EAX, EAX` 设置整数返回值），确认返回类型为 `int`：

```go
func run(stdout, stderr io.Writer, args []string) int {
```

### 7.2 恢复 `flag.NewFlagSet("hello", flag.ContinueOnError)`

Ghidra 伪代码：

```c
self = runtime::runtime_newobject(&flag::flag_FlagSet___Struct_type.Type);
(self->name).len = 5;
(self->name).str = &DAT_004a86bb;
self->errorHandling = 0;
```

- 读取 `.rodata` 地址 `0x4a86bb` 起 5 字节：`68 65 6c 6c 6f` → `"hello"`。
- `errorHandling = 0` 对应标准库枚举常量 `flag.ContinueOnError`。
- 结合内联记录 `0x48b7a2`（`flag.NewFlagSet`，行 17），还原为：

```go
fs := flag.NewFlagSet("hello", flag.ContinueOnError)
```

## 八、第五步：利用内联函数信息找回消失的调用

Go 编译器会对短小的标准库方法执行**函数内联（Inlining）**，将其直接展开为结构体字段读写指令，使原本的 `CALL` 指令在 `.text` 中消失。

解析 `.gopclntab` 的 PC 映射表并结合 `.noptrdata` 中的运行时模块内联调用树（`inltree`），恢复出 `main.run` 内部的全部 6 处内联调用：

| 指令地址 | 恢复出的内联函数 | 对应源码行号 |
| --- | --- | ---: |
| `0x48b7a2` | `flag.NewFlagSet` | 17 |
| `0x48b821` | `flag.(*FlagSet).SetOutput` | 18 |
| `0x48b854` | `flag.(*FlagSet).BoolVar` | 21 |
| `0x48b88e` | `flag.(*FlagSet).BoolVar` | 22 |
| `0x48b930` | `flag.(*FlagSet).NArg` | 29 |
| `0x48b9e5` | `flag.(*FlagSet).Arg` | 30 |

**典型还原示例 — `fs.SetOutput(io.Discard)`**：

Ghidra 仅显示出结构体字段赋值：

```c
(self->output).tab = (io_Writer_itab *)PTR_io_discard__implements__io_Writer__itab_005407a0;
(self->output).data = puVar3;
```

1. 查内联记录 `0x48b821` → 确认为 `fs.SetOutput(...)`。
2. 追踪接口实现表链：`0x5407a0` → `0x4cb698` → `io.(*discard).Write` → 确认为 `io.Discard`。
3. 合并还原为：`fs.SetOutput(io.Discard)`。

## 九、第六步：通过 `.rodata` 恢复字符串与命令行参数

### 9.1 Go 字符串无 `\0` 终止符的处理方式

64 位 Go 字符串由 `{ Data uintptr, Len int }` 构成，不依赖 C 风格的 `\0` 结尾。在 `.rodata` 中多个字符串紧密拼接，例如本样本中实际观测到的连续字节片段：

```text
pclmulqdqv0.0.0-devhello: %v\n/dev/stdincomplex128
```

因此不能仅靠 `strings` 命令盲目切分，必须结合机器指令中的 `(地址, 长度)` 对逐个精确截取。

### 9.2 恢复出的全部 8 处业务字符串

| 虚拟地址 | 长度（字节） | 恢复内容 | 业务用途 |
| --- | ---: | --- | --- |
| `0x4a86bb` | 5 | `hello` | `FlagSet` 名称 |
| `0x4a88e4` | 7 | `version` | 长版本开关名 |
| `0x4a8538` | 1 | `v` | 短版本开关名 |
| `0x4a9685` | 13 | `print version` | 参数说明文本 |
| `0x4a8f51` | 10 | `hello: %v\n` | 参数解析错误输出格式 |
| `0x4acf11` | 31 | `hello: unexpected argument: %s\n` | 多余位置参数错误格式 |
| `0x4a9678` | 13 | `Hello, world!` | 默认问候输出 |
| `0x4caef0` | 6 | `v0.1.2` | 链接后的版本输出 |

### 9.3 还原两次 `BoolVar` 注册

第一组注册对应的关键指令：

```asm
0x48b85e  LEA  0x4a88e4, RDI    ; "version" (len 7)
0x48b865  MOV  0x7, ESI
0x48b86a  LEA  0x4a9685, R8     ; "print version" (len 13)
0x48b871  MOV  0xd, R9D
0x48b880  CALL 0x48a440         ; flag.(*FlagSet).Var
```

第二组注册使用地址 `0x4a8538`（长度 1，`"v"`）与同一段说明文本 `"print version"`，并绑定至同一个初始值为 `false` 的堆分配布尔变量（`pbVar5`）。结合内联记录 `0x48b854`、`0x48b88e`（`flag.(*FlagSet).BoolVar`），还原为：

```go
var showVersion bool
fs.BoolVar(&showVersion, "version", false, "print version")
fs.BoolVar(&showVersion, "v", false, "print version")
```

> 注：局部变量名 `showVersion` 在二进制中出现 **0 次**，属于依据业务含义做出的语义命名，事后对照源码时名称碰巧一致。

## 十、第七步：通过条件跳转恢复四条业务分支

梳理 `.text` 中的 `CALL`、`CMP`、`TEST`、`JE`、`JNE`、`MOV`、`XOR` 与 `RET` 指令，按执行顺序还原出全部 4 条路径：

### 10.1 分支 1：命令行参数解析错误（返回 2）

```asm
0x48b8d5  CALL 0x48b400         ; flag.(*FlagSet).Parse
0x48b8da  TEST RAX, RAX         ; 检查 err != nil
0x48b8dd  JE   0x48b930         ; 无错误则跳转到下一步检查
...
0x48b902  LEA  0x4a8f51, RCX    ; "hello: %v\n" (len 10)
0x48b909  MOV  0xa, EDI
0x48b920  CALL 0x4809e0         ; fmt.Fprintf(stderr, ...)
0x48b925  MOV  0x2, EAX         ; 返回值 2
0x48b92f  RET
```

```go
if err := fs.Parse(args); err != nil {
	fmt.Fprintf(stderr, "hello: %v\n", err)
	return 2
}
```

### 10.2 分支 2：存在多余位置参数（返回 2）

结合内联记录 `0x48b930`（`fs.NArg`）与 `0x48b9e5`（`fs.Arg`）：

```asm
0x48b935  CMPQ $0x0, 0x38(%rdx) ; 比较 self.args.len 与 0
0x48b940  JNE  0x48b9e1         ; 不为 0 则跳至错误路径
```

错误路径读取剩余参数列表首项（`fs.Arg(0)`），以格式串 `0x4acf11`（`"hello: unexpected argument: %s\n"`）调用 `fmt.Fprintf` 写入 `stderr` 并设置 `EAX = 2` 返回：

```go
if fs.NArg() != 0 {
	fmt.Fprintf(stderr, "hello: unexpected argument: %s\n", fs.Arg(0))
	return 2
}
```

### 10.3 分支 3：打印版本号（返回 0）

```asm
0x48b94b  CMPB $0x0, (%rdx)     ; 检查 *pbVar5 (showVersion)
0x48b94e  JE   0x48b99e         ; 为 false 则跳至默认问候分支
0x48b956  MOV  0x540720, RAX    ; 读取 version.Data -> 0x4caef0 ("v0.1.2")
0x48b95d  MOV  0x540728, RBX    ; 读取 version.Len -> 6
0x48b991  CALL 0x480cc0         ; fmt.Fprintln(stdout, version)
0x48b996  XOR  EAX, EAX         ; 返回值 0
```

结合 `.go.buildinfo` 中 `-X main.version=v0.1.2` 确认全局变量名为 `version`：

```go
if showVersion {
	fmt.Fprintln(stdout, version)
	return 0
}
```

### 10.4 分支 4：默认问候输出（返回 0）

`0x48b99e` 路径引用字符串描述符 `0x4cb020`（指向 `0x4a9678` `"Hello, world!"`），向 `stdout` 调用 `fmt.Fprintln` 并将返回值置 `0`：

```go
fmt.Fprintln(stdout, "Hello, world!")
return 0
```

## 十一、第八步：完整业务流程串联与行为推导

```mermaid
flowchart TD
    A["程序启动<br/>main.main · 0x48b6e0"]
    B["传入 stdout、stderr 与 os.Args[1:]<br/>main.run · 0x48b760"]
    C["创建 FlagSet<br/>名称 hello，错误处理 ContinueOnError"]
    D["设置 io.Discard<br/>关闭参数解析器默认错误输出"]
    E["注册 version 和 v<br/>共用 showVersion，默认 false"]
    F["解析命令行参数<br/>0x48b8d5"]
    G{"解析是否出错？"}
    H["向 stderr 输出解析错误"]
    I{"是否有剩余位置参数？"}
    J["向 stderr 输出第一个非预期参数"]
    K{"showVersion 是否为 true？"}
    L["向 stdout 输出 v0.1.2"]
    M["向 stdout 输出 Hello, world!"]
    N["返回退出码 2"]
    O["返回退出码 0"]
    P["os.Exit 使用返回值退出"]

    A --> B --> C --> D --> E --> F --> G
    G -->|"是"| H --> N
    G -->|"否"| I
    I -->|"是"| J --> N
    I -->|"否"| K
    K -->|"是"| L --> O
    K -->|"否"| M --> O
    N --> P
    O --> P

    classDef process fill:#dbeafe,stroke:#2563eb,color:#1e3a8a;
    classDef error fill:#fee2e2,stroke:#dc2626,color:#7f1d1d;
    classDef success fill:#dcfce7,stroke:#16a34a,color:#14532d;

    class A,B,C,D,E,F,G,I,K,P process;
    class H,J,N error;
    class L,M,O success;
```

基于上述静态还原控制流推导出的行为矩阵（现已通过 Go 1.22.12 编译并在 macOS 原生及 Docker Linux 环境中完成 9 组用例 5 路实测对照，全部一致，详情见 [decompile-comparison.md](./decompile-comparison.md) 第八节；其中 `./hello -v abc` 因「检查多余位置参数」排在「检查版本开关」之前，故进入错误分支返回 2）：

| 输入示例 | 标准输出 `stdout` | 标准错误 `stderr` | 退出码 |
| --- | --- | --- | ---: |
| `./hello` | `Hello, world!` | 无 | 0 |
| `./hello -v` | `v0.1.2` | 无 | 0 |
| `./hello --version` | `v0.1.2` | 无 | 0 |
| `./hello -v=false` | `Hello, world!` | 无 | 0 |
| `./hello abc` | 无 | `hello: unexpected argument: abc` | 2 |
| `./hello -v abc` | 无 | `hello: unexpected argument: abc` | 2 |
| `./hello -x` | 无 | `hello: flag provided but not defined: -x` | 2 |

## 十二、证据链清单与过程总结

### 12.1 REA 原始证据与对照产物

| 分析对象 | REA Evidence ID |
| --- | --- |
| Go 构建信息（`inspect_go_binary`） | `ev_d0b4b37476e4859ecd3538042e8ff29fda1dec08c873f5917a6a597b203dc9d1` |
| `main.main`（`0x48b6e0`） | `ev_cd6cf26b2c3b727fc5d48b81855fd6c12dd78ab48376f3db78b36e71ede38abf` |
| `main.run`（`0x48b760`） | `ev_a7dbe0fa1d035703e0d25dfb697418018418063b37888a944e05b2cb75367c7f` |

| 文件 | 角色 |
| --- | --- |
| [samples/hello-cli_v0.1.2_linux_amd64](../samples/hello-cli_v0.1.2_linux_amd64) | 独立分析阶段的唯一目标二进制 |
| [code/rea-ghidra.txt](../code/rea-ghidra.txt) | REA + Ghidra 12.2 输出的原始伪代码与证据索引 |
| [code/main.go](../code/main.go) | 综合还原得到的 Go 业务代码 |
| [reference/main.original.go](../reference/main.original.go) | 事后核对用原始源码 |
| [docs/decompile-comparison.md](./decompile-comparison.md) | 反编译还原度对比报告与可视化对照图 |

### 12.2 完整链路归纳

> **构建信息（`.go.buildinfo`）确定分析方式 → 函数表（`.gopclntab`）定位业务代码 → Ghidra（`.text`）恢复控制流 → 类型与接口/数据引用（`.rodata`、`.data`、`.bss`、`.itablink`）恢复变量与参数语义 → 内联元数据补全消失的标准库调用 → 按 Go 语言与 ABI 规则重建源码 → 使用同版本 Go 1.22.12 重编译并与原始源码及原发布 ELF 完成行为与区段级对比验证。**

关于 Go 1.22.12 的完整编译步骤、三份 Linux AMD64 ELF 逐区段与机器指令实测对比，以及「什么可以一致 / 什么不能一致与精确原因」，统一记录在 [decompile-comparison.md](./decompile-comparison.md) 第八节。
