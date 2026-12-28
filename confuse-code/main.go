// 基于 target_bin（SHA-256: cf83d24a9c55c0d125737b7ab67fe9fae79173bfd4ab83617d216559c12807a7）
// 纯静态逆向分析独立重建的 Go 源码。
//
// 证据边界说明：
// - 已观测事实：全部控制流、标志名（"hello"、"version"、"v"）、经静态解码还原的 5 处混淆字符串、
//   输出流选择（os.Stdout / os.Stderr / io.Discard）、退出码（0 / 2）以及 .data 中存放的
//   包级字符串变量现值 "v0.1.2"（位于 0x5c1be0，指向 .rodata 0x541bf4 长度 6）。
// - 语义推断与未知项：目标二进制经 -s -w 去符号及 Garble（-tiny + -literals）混淆，
//   非入口函数名（run）、包级变量名（version）、局部变量名（fs、showVersion、err）以及
//   包级变量在可能的 -ldflags -X 覆写之前的源码默认值均无法从二进制唯一恢复，已在对应位置注明。
package main

import (
	"flag"
	"fmt"
	"io"
	"os"
)

// version 为推断变量名（原符号名已剥离）。
// 对应 .data 区段 0x5c1be0 处的静态字符串头 {ptr: 0x541bf4, len: 6}，现值为 "v0.1.2"，
// 仅在 0x4f9da9 处被读取，无任何运行时写入点。
// 未知项：由于 .go.buildinfo 已被剥离，静态分析无法确认 "v0.1.2" 是源码字面初值，
// 还是在链接期通过 -ldflags "-X main.<var>=v0.1.2" 注入覆写后的结果（后者更符合其未被 -literals 混淆的现象）。
var version = "v0.1.2"

// main 对应二进制 0x4f9b20（经 runtime.main @ 0x4305a0 -> 0x528410 确认）。
// 将 os.Stdout、os.Stderr 和 os.Args[1:] 传入核心处理函数，并以返回值调用 os.Exit。
func main() {
	os.Exit(run(os.Stdout, os.Stderr, os.Args[1:]))
}

// run 为推断函数名（原函数名在 .gopclntab 中被 Garble -tiny 置空），对应 0x4f9ba0。
// 参数顺序由 Go 1.17+ ABIInternal 寄存器传参精确还原：
//   - stdout (RAX, RBX): io.Writer（由 main 传入 os.Stdout，0x5c8150）
//   - stderr (RCX, RDI): io.Writer（由 main 传入 os.Stderr，0x5c8158）
//   - args   (RSI, R8, R9): []string（由 main 传入 os.Args[1:]，0x5c8720..0x5c8730）
// 返回值（RAX）：进程退出码 int（0 或 2）。
func run(stdout, stderr io.Writer, args []string) int {
	// 对应 0x4f9bf3..0x4f9c90：内联的 flag.NewFlagSet("hello", flag.ContinueOnError) 与 fs.SetOutput(io.Discard)。
	// 其中 "hello" 为 0x521a28（长度 5），errorHandling=0（ContinueOnError），output=0x5c1c00（io.Discard）。
	fs := flag.NewFlagSet("hello", flag.ContinueOnError)
	fs.SetOutput(io.Discard)

	// showVersion 为推断变量名，对应 0x4f9c94 处通过 runtime.newobject 堆分配的 *bool。
	// 两个标志共享同一个 *bool 指针：
	// - "version"（0x521c78，len=7），说明文本由 0x4f9ca6 内联 simple 解码器还原为 "print version"
	// - "v"（0x521918，len=1），说明文本由 0x4f9fc0/0x4fa160 seed 闭包解码器还原为 "print version"
	var showVersion bool
	fs.BoolVar(&showVersion, "version", false, "print version")
	fs.BoolVar(&showVersion, "v", false, "print version")

	// 对应 0x4f9d5d..0x4f9d83：调用 flag.(*FlagSet).Parse（0x4f72e0）。
	// 解析失败分支（0x4f9edd..0x4f9f52）：通过 0x4fa240 split 状态机还原格式串 "hello: %v\n"，
	// 调用 fmt.Fprintf（0x4e6d40）写入 stderr 并返回退出码 2。
	if err := fs.Parse(args); err != nil {
		fmt.Fprintf(stderr, "hello: %v\n", err)
		return 2
	}

	// 对应 0x4f9d89..0x4f9d93 与 0x4f9e51..0x4f9edc：检查 fs.args 切片长度是否为非零（[fs+0x38] != 0）。
	// 注：Go 编译器对非负切片长度的 fs.NArg() > 0 与 fs.NArg() != 0 生成相同指令，源码字面写法属等价推断。
	// 非零分支通过 0x4fa5e0 split 状态机还原格式串 "hello: unexpected argument: %s\n"，
	// 并内联 fs.Arg(0)（0x4f9e60..0x4f9e7a），调用 fmt.Fprintf 写入 stderr 并返回退出码 2。
	if fs.NArg() > 0 {
		fmt.Fprintf(stderr, "hello: unexpected argument: %s\n", fs.Arg(0))
		return 2
	}

	// 对应 0x4f9d99..0x4f9dfc：若 showVersion 为 true，读取 0x5c1be0（"v0.1.2"），
	// 调用 fmt.Fprintln（0x4e7020）写入 stdout 并返回 0。
	if showVersion {
		fmt.Fprintln(stdout, version)
		return 0
	}

	// 对应 0x4f9dfd..0x4f9e50：默认分支通过 0x4fa9a0 swap 解码器还原 "Hello, world!"，
	// 调用 fmt.Fprintln（0x4e7020）写入 stdout 并返回 0。
	fmt.Fprintln(stdout, "Hello, world!")
	return 0
}
