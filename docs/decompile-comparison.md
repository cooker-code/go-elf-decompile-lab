---
id: go-elf-decompile-lab-decompile-comparison
type: report
title: hello-cli v0.1.2 反编译程度对比报告
status: draft
references:
  - go-elf-decompile-lab-hello-cli-v012
  - go-elf-decompile-lab-decompile-process
---

# hello-cli v0.1.2 反编译程度对比报告

本报告记录使用 **REA（Reverse Engineer Anything）+ Ghidra 12.2** 仅基于 Linux AMD64 ELF 二进制完成独立反编译后，将还原出的 [code/main.go](../code/main.go) 与同版本原始源码 [reference/main.original.go](../reference/main.original.go) 逐行对照的结果。

本次对照未修改独立反编译阶段生成的任何文件，完整保留了独立还原产物。反编译的完整技术流程与二进制区段解析见 [decompile-process.md](./decompile-process.md)。

## 一、总体结论

- **源码逐行还原度：92.68%（38 / 41 行完全相同）**；排除空行后为 **90.63%（29 / 32 行完全相同）**。
- **业务逻辑还原度（静态对照范围）：100%**。这里的「静态对照范围」指在不编译、不运行程序的前提下，仅对源码文本、函数控制流、汇编指令与字符串/接口引用进行逐项核对——全部 2 个业务函数、4 个导入包、2 个命令行开关、4 条执行分支及退出码均与原始源码一致，未发现功能遗漏或控制流错误。
- **动态编译与运行验证（已补测通过）**：本机已安装与原样本同版本的 **Go 1.22.12**，对 [code/main.go](../code/main.go) 与 [reference/main.original.go](../reference/main.original.go) 分别完成本地与 `linux/amd64` 交叉编译，并与原始发布 ELF 执行 9 组用例的 5 路运行对照——**在发布参数 `-ldflags="-s -w -X main.version=v0.1.2"` 下 9/9 组输入的 `stdout`、`stderr` 与退出码完全一致**，且两个重新编译的 Linux AMD64 ELF 大小均为 `1,331,352` 字节（与原发布样本一致）。
- **边界说明**：重编译产物与原发布样本的 SHA-256 不同（受构建路径、Go BuildID、VCS 元数据及未引用原始字符串差异影响），因此结论区分「**已验证的 9 组用例运行时行为等价**」与「**非逐字节相同的重编译二进制**」；若不带 `-X` 直接编译原始源码，`--version` / `-v` 会输出开发初始值 `v0.0.0-dev`。

![源码逐行对照与版本号的证据来源](./assets/decompile-fidelity-comparison.png)

> 图注：上方条带按源码第 1～41 行顺序展示逐字匹配结果（绿色为 29 行代码相同，深灰为 9 行空行相同，橙色为第 10、16、29 行存在差异）；下方两条链路分别展示第 10 行两个版本号（发布值 `v0.1.2` 与源码初始值 `v0.0.0-dev`）在二进制与源码中的确认路径。

## 二、多维度对比汇总

| 对比维度 | 对比结果 | 还原程度 |
| --- | --- | ---: |
| 源码总行数 | 41 行，38 行完全相同（`38 ÷ 41`） | **92.68%** |
| 排除空行后的代码行数 | 32 行，29 行完全相同（`29 ÷ 32`） | **90.63%** |
| 导入的包 | `flag`、`fmt`、`io`、`os` 全部一致 | 100% |
| 业务函数覆盖 | `main.main`、`main.run` 共 2/2 恢复 | 100% |
| 函数名称 | `main`、`run` 全部一致 | 100% |
| 函数参数类型与顺序 | `(io.Writer, io.Writer, []string) int` 一致 | 100% |
| 局部变量名称 | `fs`、`showVersion`、`err` 全部一致（属语义命名碰巧一致，见第六节） | 100%（命名一致） |
| 命令行参数与帮助文本 | `version`、`v`、`print version` 全部一致 | 100% |
| 输出内容与错误格式 | 默认问候、版本输出、两类错误提示全部一致 | 100% |
| 业务分支顺序与退出码 | 4 条返回路径（错误返回 2、正常返回 0）全部一致 | 100% |
| 原始版本变量初始值 | 存在差异（`v0.0.0-dev` vs `v0.1.2`） | 未完全还原 |
| 编译后运行行为对照 | 使用 Go 1.22.12 编译双版本并与原发布 ELF 实测 9 组用例，发布构建下 5 路 9/9 完全一致（不带 `-X` 的原始源码默认构建仅在 `-v` / `--version` 输出 `v0.0.0-dev`） | **9/9 通过（行为等价）** |
| 重编译 ELF 字节一致性 | `linux/amd64` 同参数重编译大小均为 `1,331,352` 字节，但 SHA-256 不同（受构建路径、BuildID、VCS 及未引用字符串影响） | 大小一致，哈希不同 |

## 三、三处源码差异逐项解析

全部 41 行代码中，仅第 10、16、29 行存在文本差异。

### 3.1 第一处差异：版本号初始值（第 10 行）

原始源码（[reference/main.original.go](../reference/main.original.go) 第 10 行）：

```go
var version = "v0.0.0-dev"
```

独立还原代码（[code/main.go](../code/main.go) 第 10 行）：

```go
var version = "v0.1.2" // 样本链接后的值，源码中的初始值未知。
```

**成因分析**：原始源码声明了开发占位版本号 `v0.0.0-dev`，但构建发布二进制时通过链接参数覆盖了该变量：

```sh
-ldflags="-s -w -X main.version=v0.1.2"
```

`-X` 在链接阶段将 `main.version` 重写为 `v0.1.2`，因此发布二进制运行时实际读取的是 `v0.1.2`。

**对照后补查发现（发现文本 vs 确认归属）**：在对照原始源码后重新扫描目标二进制，实际在 `.rodata` 中仍能搜到原始字符串 `v0.0.0-dev`：

| 字符串 / 数据对象 | 虚拟地址 | 所在区段 | 含义与归属证据 |
| --- | --- | --- | --- |
| `v0.0.0-dev` | `0x4a8f47` | `.rodata` | 仅存在原始文本；二进制中未找到指向它的指针或指令引用，对照源码后才确认是 `version` 初始值 |
| `v0.1.2` | `0x4caef0` | `.rodata` | 发布版本实际使用的字符串 |
| `-X main.version=v0.1.2` | `0x53b0dc` 附近 | `.go.buildinfo` | 链接阶段覆盖 `main.version` 的构建记录 |
| 字符串头（指针 `0x4caef0`，长度 `6`） | `0x540720` | `.data` | `main.run` 版本分支（`0x48b956`）实际读取的全局变量数据 |

这一现象说明了静态反编译的一条关键边界：**二进制中保留了某段文本，不代表保留了该文本与源码变量之间的关联关系**。在不看源码的情况下，`v0.0.0-dev` 只能作为高可信候选值，不能直接断言它就是 `main.version` 的初始值。

### 3.2 第二处差异：函数参数声明写法（第 16 行）

原始源码：

```go
func run(stdout io.Writer, stderr io.Writer, args []string) int {
```

独立还原代码：

```go
func run(stdout, stderr io.Writer, args []string) int {
```

**成因分析**：Go 语言允许相邻同类型参数合并类型声明，两种写法在参数类型、顺序、ABI 布局及生成的机器指令上完全一致，无法仅凭二进制区分原作者选用的语法风格。

### 3.3 第三处差异：剩余位置参数条件判断（第 29 行）

原始源码：

```go
if fs.NArg() > 0 {
```

独立还原代码：

```go
if fs.NArg() != 0 {
```

**成因分析**：`fs.NArg()` 返回切片长度，值恒为非负整数，`> 0` 与 `!= 0` 在语义上完全等价。目标二进制对应的 x86-64 指令为：

```asm
0x48b935  CMPQ  $0x0, 0x38(%rdx)
0x48b940  JNE   0x48b9e1
```

机器指令直接将剩余参数个数与 `0` 比较并在不相等时跳转，因此反编译阶段如实还原为 `!= 0`。这也说明：**即便业务逻辑完全恢复，编译器优化后也未必能唯一确定源码最初使用的关系运算符**。

## 四、源码完整对照

### 4.1 独立还原版（[code/main.go](../code/main.go)）

```go
package main

import (
	"flag"
	"fmt"
	"io"
	"os"
)

var version = "v0.1.2" // 样本链接后的值，源码中的初始值未知。

func main() {
	os.Exit(run(os.Stdout, os.Stderr, os.Args[1:]))
}

func run(stdout, stderr io.Writer, args []string) int {
	fs := flag.NewFlagSet("hello", flag.ContinueOnError)
	fs.SetOutput(io.Discard)

	var showVersion bool
	fs.BoolVar(&showVersion, "version", false, "print version")
	fs.BoolVar(&showVersion, "v", false, "print version")

	if err := fs.Parse(args); err != nil {
		fmt.Fprintf(stderr, "hello: %v\n", err)
		return 2
	}

	if fs.NArg() != 0 {
		fmt.Fprintf(stderr, "hello: unexpected argument: %s\n", fs.Arg(0))
		return 2
	}

	if showVersion {
		fmt.Fprintln(stdout, version)
		return 0
	}

	fmt.Fprintln(stdout, "Hello, world!")
	return 0
}
```

### 4.2 原始源码（[reference/main.original.go](../reference/main.original.go)）

```go
package main

import (
	"flag"
	"fmt"
	"io"
	"os"
)

var version = "v0.0.0-dev"

func main() {
	os.Exit(run(os.Stdout, os.Stderr, os.Args[1:]))
}

func run(stdout io.Writer, stderr io.Writer, args []string) int {
	fs := flag.NewFlagSet("hello", flag.ContinueOnError)
	fs.SetOutput(io.Discard)

	var showVersion bool
	fs.BoolVar(&showVersion, "version", false, "print version")
	fs.BoolVar(&showVersion, "v", false, "print version")

	if err := fs.Parse(args); err != nil {
		fmt.Fprintf(stderr, "hello: %v\n", err)
		return 2
	}

	if fs.NArg() > 0 {
		fmt.Fprintf(stderr, "hello: unexpected argument: %s\n", fs.Arg(0))
		return 2
	}

	if showVersion {
		fmt.Fprintln(stdout, version)
		return 0
	}

	fmt.Fprintln(stdout, "Hello, world!")
	return 0
}
```

## 五、仅用 Ghidra 与结合 Go 元数据还原的层级差异

以 `main.run` 中注册命令行参数的代码为例，不同分析层级得到的清晰度差异显著：

1. **机器码**：`48 8d 1d fd fe 03 00 ...` — 仅原始字节，无法直接辨识业务含义。
2. **反汇编**：`LEA RDI, [0x4a88e4]` / `MOV ESI, 0x7` / `LEA R8, [0x4a9685]` / `MOV R9D, 0xd` — 可见寄存器、字符串地址与长度。
3. **Ghidra 自动反编译伪代码**（见 [code/rea-ghidra.txt](../code/rea-ghidra.txt)）：
   ```c
   pbVar5 = runtime::runtime_newobject(&bool___Bool_type);
   flag::flag___FlagSet__Var(self);
   *pbVar5 = false;
   flag::flag___FlagSet__Var(self);
   ```
   能看出创建了布尔变量并两次调用 `FlagSet.Var`，但缺失 Go 寄存器传参对应的参数名、说明文本以及被内联的 `BoolVar` 调用形式。
4. **结合 Go 元数据、内联表与指令综合重建**：
   ```go
   var showVersion bool
   fs.BoolVar(&showVersion, "version", false, "print version")
   fs.BoolVar(&showVersion, "v", false, "print version")
   ```

| 分析层级 | 可直接获得的信息 |
| --- | --- |
| 机器码 | 原始 CPU 指令编码 |
| 反汇编 | 指令、寄存器、内存地址与条件跳转 |
| Ghidra 伪代码 | 高层控制结构、部分 Go 类型与函数调用关系 |
| Go 元数据解析 | 函数名、源码文件路径、行号、内联调用树、类型与接口表 |
| 数据与引用分析 | 字符串切片、命令行参数、全局变量及实际用途 |
| Go 源码重建 | 可读的 Go 业务代码与完整控制流 |
| 原始源码对照 | 衡量文本/结构/语义还原度并识别推断偏差 |

**结论**：直接把 Ghidra 输出的 C 风格伪代码当作最终结果，距离 92.68% 的 Go 源码还原度仍有明显差距；REA 的核心价值在于将 Ghidra 反编译结果、Go 构建元数据与结构化证据统一串联给 Agent 进行语义重建。

## 六、信息来源与还原可信度分级

评价反编译质量时，需要区分**源码文本还原度**、**程序结构还原度**与**业务语义还原度**，不能把碰巧一致的语义命名误认为直接从二进制读出：

| 源码要素 | 二进制信息来源 | 恢复方式 | 可信度 / 边界 |
| --- | --- | --- | --- |
| `package main` | `.gopclntab` 函数名前缀 | 直接识别 | 高 |
| `main()`、`run()` | `.gopclntab` 函数表 | 直接识别 | 高 |
| `main.go` 路径与行号 | `.gopclntab` 文件表与 `pctab` | 直接识别 | 高 |
| `version` 全局变量名 | `.go.buildinfo` `-X main.version=...` | 直接识别 | 高 |
| `v0.1.2` 发布版本值 | `.data`（`0x540720`）→ `.rodata`（`0x4caef0`） | 直接读取并追踪引用 | 高 |
| `v0.0.0-dev` 初始值 | `.rodata`（`0x4a8f47`）无直接引用 | 仅源码对照后确认归属 | 独立逆向时有限 |
| `flag.NewFlagSet` | Go 内联函数记录（`0x48b7a2`） | 直接识别 | 高 |
| `fs.SetOutput` | 内联记录（`0x48b821`）+ 接口表 | 关联恢复 | 高 |
| `io.Discard` | `.data`（`0x5407a0`）→ `itab`（`0x4cb698`）→ `io.(*discard).Write` | 关联恢复 | 高 |
| `stdout`、`stderr`（`io.Writer`） | 接口类型、调用方传参、`os.init` 初始化 | 关联推断 | 高 |
| `args []string`、`os.Args[1:]` | 切片三字布局、全局地址与 `0x10` 偏移指令 | 关联推断 | 高 |
| `showVersion` 变量名 | 二进制中出现 **0 次**，由布尔变量用途命名 | 人工语义命名 | 名称碰巧一致 |
| `fs`、`err` 变量名 | Go 标准库惯用命名 | 人工语义命名 | 名称碰巧一致 |
| `> 0` vs `!= 0` | `CMPQ $0` + `JNE` 条件跳转 | 恢复等价逻辑 | 原始运算符不唯一 |
| 参数合并/分开声明 | 机器码层面无差异 | 语法推断 | 原始写法不唯一 |
| 原始注释 | `-w` 已移除调试信息，二进制无对应记录 | 无法恢复 | 未知 |
| 空行与排版 | 行号间隔与 Go 格式习惯 | 部分推断 | 原始写法不唯一 |

## 七、本次样本高还原度的原因与适用边界

本次样本取得 92.68% 源码文本还原度，得益于以下六个样本特征：

1. **Go 运行时元数据保留**：即使使用 `-s -w` 去除常规符号表与 DWARF，`.gopclntab` 仍保留了函数名、文件路径、行号与内联记录。
2. **业务规模小**：1,660 个函数条目中仅 2 个属于 `main` 包，其余均为标准库与运行时。
3. **重度使用标准库**：`flag`、`fmt`、`os`、`io` 接口语义高度清晰，大幅降低了业务意图识别难度。
4. **明文字符串完整**：所有开关名、帮助信息、错误格式与输出文本均以明文存放在 `.rodata`。
5. **内联元数据完整**：被编译器展开的 6 处标准库调用均可通过内联记录找回原调用点。
6. **源码符合惯用风格**：原代码结构直观、命名贴近 Go 社区习惯，使语义重建自然收敛到相同写法。

> **边界提示**：上述样本优势不能直接外推至经过混淆、体积庞大、包含复杂自定义泛型/并发逻辑或裁剪了元数据的任意 Go 二进制。

## 八、Go 1.22.12 编译过程、运行对照与一致性边界

本节完整记录使用与原始发布样本同版本的 **Go 1.22.12** 进行编译与动态验证的过程，并基于实测的 ELF 逐区段与机器指令对比，明确回答：**哪些内容可以完全一致、哪些内容不能一致，以及不能一致的精确原因**。

### 8.1 编译环境准备与构建步骤

1. **安装与校验 Go 1.22.12**：
   - 下载官方 `go1.22.12.darwin-arm64.tar.gz`，核验官方 SHA-256（`416c35218edb9d20990b5d8fc87be655d8b39926f15524ea35c66ee70273050d`）通过后，解压至 `~/.local/opt/go1.22.12` 并软链至 `~/.local/bin/go` 与 `~/.local/bin/gofmt`。
   - 核验版本：`go version` 输出 `go version go1.22.12 darwin/arm64`。
2. **准备隔离构建目录**（不污染仓库中的 `code/` 与 `reference/`）：
   - 分别建立临时目录 `decompiled/`（拷入 [code/main.go](../code/main.go)）与 `original/`（拷入 [reference/main.original.go](../reference/main.original.go)），均写入相同的 `go.mod`：
     ```text
     module github.com/dongzhenye/hello-cli

     go 1.22.12
     ```
3. **执行多目标编译**：
   ```sh
   # 1. 本地 macOS 原生编译（用于直接运行对照）
   go build -buildvcs=false -o decompiled_mac .
   go build -buildvcs=false -ldflags="-s -w -X main.version=v0.1.2" -o original_release_mac .
   go build -buildvcs=false -o original_default_mac .

   # 2. 复现原样本构建参数，交叉编译 Linux AMD64 ELF
   GOOS=linux GOARCH=amd64 CGO_ENABLED=0 \
     go build -buildvcs=false -ldflags="-s -w -X main.version=v0.1.2" -o decompiled_linux_amd64 .
   GOOS=linux GOARCH=amd64 CGO_ENABLED=0 \
     go build -buildvcs=false -ldflags="-s -w -X main.version=v0.1.2" -o original_linux_amd64 .

   # 3. 额外加 -trimpath 消除本地临时路径差异，用于验证 .gopclntab 路径敏感性
   GOOS=linux GOARCH=amd64 CGO_ENABLED=0 \
     go build -trimpath -buildvcs=false -ldflags="-s -w -X main.version=v0.1.2" -o <target>_tp.elf .
   ```
4. **运行环境与清理**：
   - macOS 原生产物直接本地执行；三份 Linux AMD64 ELF 通过 Docker（`docker run --rm --pull=never --network none --read-only --entrypoint ... node:24-alpine`）隔离运行。
   - 验证结束后自动删除临时构建目录与临时容器。

### 8.2 编译产物汇总

| 产物 | 目标平台与构建参数 | 文件大小（字节） | SHA-256（前 16 位） |
| --- | --- | ---: | --- |
| 原始发布样本（`samples/hello-cli_v0.1.2_linux_amd64`） | `linux/amd64`，`-s -w -X main.version=v0.1.2`（含 Git VCS） | 1,331,352 | `ba291161bc35882b` |
| 反编译版交叉编译（`code/main.go`） | `linux/amd64`，`CGO_ENABLED=0`，`-buildvcs=false -ldflags="-s -w -X main.version=v0.1.2"` | 1,331,352 | `087e10365ab65752` |
| 原始源码交叉编译（`reference/main.original.go`） | `linux/amd64`，`CGO_ENABLED=0`，`-buildvcs=false -ldflags="-s -w -X main.version=v0.1.2"` | 1,331,352 | `fbd9844cb0af9a65` |
| 反编译版原生编译（`code/main.go`） | `darwin/arm64`，默认参数 | 2,170,866 | `23f97e4e068a0d2b` |
| 原始源码发布参数编译（`reference/main.original.go`） | `darwin/arm64`，`-ldflags="-s -w -X main.version=v0.1.2"` | 1,467,234 | `85dd90210c20a31d` |
| 原始源码默认编译（`reference/main.original.go`） | `darwin/arm64`，无 `-X` 参数 | 2,170,866 | `ba020beaa9e0a8f4` |

### 8.3 9 组用例 5 路运行对照结果

参与 5 路发布行为一致对照的版本：原始发布 ELF（Docker）、反编译版 macOS、原始源码带 `-X` macOS、反编译版 Linux ELF（Docker）、原始源码带 `-X` Linux ELF（Docker）。

| 用例参数 | 5 路一致 | 退出码 | 标准输出 `stdout` | 标准错误 `stderr` | 原始源码无 `-X` 差异 |
| --- | :---: | ---: | --- | --- | --- |
| `[]`（无参数） | 一致 | 0 | `Hello, world!` | 无 | 无差异 |
| `["--version"]` | 一致 | 0 | `v0.1.2` | 无 | 输出 `v0.0.0-dev` |
| `["-v"]` | 一致 | 0 | `v0.1.2` | 无 | 输出 `v0.0.0-dev` |
| `["-v=false"]` | 一致 | 0 | `Hello, world!` | 无 | 无差异 |
| `["--unknown"]` | 一致 | 2 | 无 | `hello: flag provided but not defined: -unknown` | 无差异 |
| `["Alice"]` | 一致 | 2 | 无 | `hello: unexpected argument: Alice` | 无差异 |
| `["--version", "Alice"]` | 一致 | 2 | 无 | `hello: unexpected argument: Alice` | 无差异 |
| `["-v", "Alice"]` | 一致 | 2 | 无 | `hello: unexpected argument: Alice` | 无差异 |
| `["--help"]` | 一致 | 2 | 无 | `hello: flag: help requested` | 无差异 |

### 8.4 三份 Linux AMD64 ELF 逐区段与机器码字节级对比

对三份大小同为 `1,331,352` 字节的 Linux AMD64 ELF（`S` = 原始发布样本、`O` = 原始源码本地重编译、`D` = 反编译版本地重编译；`TP` = 追加 `-trimpath` 编译）按 ELF 区段计算 SHA-256 并对比业务函数机器码：

| ELF 区段 | 大小（S / O / D，字节） | `O == D` | `O_TP == D_TP` | `S == O` | `S == D` |
| --- | --- | :---: | :---: | :---: | :---: |
| `.text` | `567952 / 567952 / 567952` | 否 | 否 | 否 | 否 |
| `.rodata` | `268119 / 267991 / 267991` | 否 | 否 | 否 | 否 |
| `.typelink` | `1552 / 1552 / 1552` | **是** | **是** | **是** | **是** |
| `.itablink` | `192 / 192 / 192` | **是** | **是** | **是** | **是** |
| `.gosymtab` | `0 / 0 / 0` | **是** | **是** | **是** | **是** |
| `.gopclntab` | `444952 / 444600 / 444600` | 否 | **是** | 否 | 否 |
| `.go.buildinfo` | `464 / 320 / 320` | **是** | **是** | 否 | 否 |
| `.noptrdata` | `21696 / 21696 / 21696` | 否 | 否 | 否 | 否 |
| `.data` | `17328 / 17328 / 17328` | 否 | 否 | 否 | 否 |
| `.bss` | `392016 / 392016 / 392016` | **是** | **是** | **是** | **是** |
| `.noptrbss` | `14944 / 14944 / 14944` | **是** | **是** | **是** | **是** |
| `.note.go.buildid` | `100 / 100 / 100` | 否 | 否 | 否 | 否 |
| `.shstrtab` | `152 / 152 / 152` | **是** | **是** | **是** | **是** |

对业务函数 `.text` 机器码做指令级与字节级对比结果如下：

- **`main.main`（128 字节）**：本地同环境编译的 `O` 与 `D` **128 / 128 字节完全相同**（SHA-256 均为 `3f9e4ea2c4df...`）；`S` 与 `O` 仅相差 7 个字节（全为引用全局地址的 RIP 相对偏移）。
- **`main.run`（815 字节，171 条 x86-64 指令）**：三份 ELF 的指令条数、操作码（opcode）、寄存器分配与分支结构 **100% 一致**：
  - `O` vs `D`：仅 6 个字节不同（位于 6 条 `lea` 指令的 RIP 相对位移，对应 `.rodata` 字符串池地址移动 `-4` / `-8` / `+6` 字节）；**源码第 16 行（参数合并写法）与第 29 行（`!= 0` vs `> 0`）产生的机器码 0 字节差异**。
  - `S` vs `O`：仅 9 个字节不同（位于 6 条读写 `.data` / `.bss` 全局变量的 `mov` / `cmp` 指令，虚拟地址统一前移 `0xa0` 即 160 字节，例如 `0x540720 → 0x540680`、`0x5a4810 → 0x5a4770`）。

### 8.5 重点归纳：什么可以一致？什么不能一致？原因是什么？

#### A. 可以完全一致的内容（已实测证实）

| 维度 | 一致性范围 | 实测依据 |
| --- | --- | --- |
| **动态运行行为** | 9 组输入在 5 个发布构建版本下 `stdout` / `stderr` / `exit_code` **100% 一致** | 覆盖无参、`--version`、`-v`、`-v=false`、未知参数、多余位置参数、`-v Alice`、`--help` |
| **业务函数指令结构与操作码** | `main.main`（128 B）与 `main.run`（815 B，171 条指令）的指令序列、寄存器与分支 **100% 一致** | `O` 与 `D` 的 `main.main` 逐字节一致；`main.run` 仅 `.rodata` 引用位移不同，语义差异为 0 |
| **等价语法改写的机器码** | 参数合并写法（第 16 行）与 `fs.NArg() != 0` vs `> 0`（第 29 行）编译结果 **100% 一致** | Go 编译器前端与 SSA 优化后生成相同机器码 |
| **ELF 大小与类型/接口表区段** | 三份 `linux/amd64` ELF 大小均为 `1,331,352` 字节；`.typelink`、`.itablink`、`.gosymtab`、`.bss`、`.noptrbss`、`.shstrtab` **三份逐字节一致** | 业务类型集合与接口实现表完全相同 |
| **同环境 `-trimpath` 下的元数据表** | 追加 `-trimpath` 后，本地重编译的 `O_TP` 与 `D_TP` 的 `.gopclntab` 与 `.go.buildinfo` **100% 逐字节一致** | 去除临时目录路径后，函数名、行号表与构建信息完全对齐 |

#### B. 不能一致的内容与精确原因

| 不能一致的项目 | 对比对象 | 精确原因 |
| --- | --- | --- |
| **整文件 SHA-256** | `S` vs `O` vs `D` | 任一区段存在 1 字节变化（字符串池、路径、VCS、BuildID）都会导致整文件哈希不同 |
| **`.rodata` 字符串池内容与 `main.run` 的 6 处 `lea` 偏移** | `O` vs `D`（同机同参数） | **源码第 10 行初始字面量不同**：原始源码写 `v0.0.0-dev`（10 字节），即使 `-X` 覆盖了变量指针，该 10 字节字面量仍残留在 `.rodata`；反编译版写 `v0.1.2`（6 字节），字符串池排版偏移不同，导致 `main.run` 后续 6 条 `lea` 指令引用的地址平移 `-4` / `-8` / `+6` 字节（如 `0x4a9685 → 0x4a9681`） |
| **不加 `-X` 时的 `--version` / `-v` 输出** | 原始源码默认编译 vs 反编译版默认编译 | 原始源码开发期初始值是 `v0.0.0-dev`，发布构建通过 `-X main.version=v0.1.2` 注入发布值；独立反编译只能确定发布值 `v0.1.2`，无法仅凭二进制断言源码初始值 |
| **`.go.buildinfo` 长度与内容** | `S`（464 B）vs `O` / `D`（320 B） | **VCS 元数据差异**：原发布样本在 Git 仓库中构建，嵌入了 `vcs=git`、`vcs.revision`、`vcs.time`、`vcs.modified=false`（多出 144 字节）；本地隔离目录使用 `-buildvcs=false` 不含 Git 信息 |
| **`.gopclntab` 与源码路径记录** | `S`（444,952 B）vs `O` / `D`（444,600 B）；及未加 `-trimpath` 时的 `O` vs `D` | **构建目录绝对路径不同**：原发布样本嵌入了 GitHub Actions 路径 `/home/runner/work/hello-cli/hello-cli/main.go`；本地编译默认嵌入本地临时构建目录路径（加 `-trimpath` 后 `O_TP` 与 `D_TP` 的 `.gopclntab` 即可一致） |
| **`.text` / `.data` / `.noptrdata` 中的全局地址位移** | `S` vs `O` / `D` | **上游区段长度变化引发的连锁平移**：`.go.buildinfo` 减少 144 字节与 `.rodata` 变化，导致后续 `.data`（`io.Discard`、`main.version`）与 `.bss`（`runtime.writeBarrier`）虚拟地址整体前移 `0xa0`（160 字节），从而使 `main.main`（7 字节）和 `main.run`（9 字节）中引用全局地址的 RIP 相对偏移同步变化 |
| **`.note.go.buildid`（100 字节）** | `S` vs `O` vs `D` | Go 工具链根据编译输入（源码、路径、链接参数、区段内容）自动计算的构建身份哈希；上述任一差异存在时，BuildID 必然不同 |
| **源码级的原始注释、局部变量名（如 `showVersion`）与空行排版** | 独立反编译源码 vs 原始源码 | `-w` 移除了 DWARF 调试信息，二进制中不包含注释与局部变量名（`showVersion` 在二进制中出现 0 次）；即便恰好命名一致，也属于语义推断而非二进制可保证一致的还原项 |

## 九、证据编号与对照文件

- 目标二进制 SHA-256：`ba291161bc35882bf4c9adec9c6ef64fef96f2d16148e987217e779f93097f0d`

| 分析对象 | REA Evidence ID |
| --- | --- |
| Go 构建信息（`inspect_go_binary`） | `ev_d0b4b37476e4859ecd3538042e8ff29fda1dec08c873f5917a6a597b203dc9d1` |
| `main.main`（`0x48b6e0`） | `ev_cd6cf26b2c3b727fc5d48b81855fd6c12dd78ab48376f3db78b36e71ede38abf` |
| `main.run`（`0x48b760`） | `ev_a7dbe0fa1d035703e0d25dfb697418018418063b37888a944e05b2cb75367c7f` |

| 文件 | 用途 |
| --- | --- |
| [samples/hello-cli_v0.1.2_linux_amd64](../samples/hello-cli_v0.1.2_linux_amd64) | 独立反编译阶段唯一读取的原始 ELF 二进制 |
| [code/rea-ghidra.txt](../code/rea-ghidra.txt) | REA 调用 Ghidra 12.2 生成的原始 C 风格伪代码 |
| [code/main.go](../code/main.go) | 独立反编译阶段重建的 Go 业务代码 |
| [reference/main.original.go](../reference/main.original.go) | 事后对照验收使用的原始 Go 源码 |
| [docs/assets/decompile-fidelity-comparison.png](./assets/decompile-fidelity-comparison.png) | 源码逐行对照与版本号证据来源图 |
| [docs/decompile-process.md](./decompile-process.md) | 完整反编译技术过程与二进制区段解析 |
