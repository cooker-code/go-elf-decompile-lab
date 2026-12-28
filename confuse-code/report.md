---
id: blind-decompile-target-bin-report
type: report
title: target_bin 纯静态反编译与混淆还原分析报告
status: draft
---

# `target_bin` 纯静态反编译与混淆还原分析报告

## 一、执行摘要与核心结论

本次实验在严格隔离、零执行（100% 纯静态）约束下，综合使用 **REA（Reverse Engineer Anything）7.2.0 + Ghidra 12.2** 及只读 ELF/反汇编解析，完成了对 `target_bin` 的指纹识别、混淆判定、入口溯源、编译期加密字符串全量静态解码以及业务源码重建。

- **样本本质**：Linux x86-64 静态链接 Go 可执行文件（推断 Go 1.22 系列），未加壳，使用 `-s -w` 去符号并经过 **Garble（开启 `-tiny` 与 `-literals`）** 混淆。
- **核心业务功能**：一个极简命令行工具（`FlagSet` 名称 `"hello"`），支持 `-version` / `-v` 布尔标志，无参数时向 `stdout` 输出 `Hello, world!`，指定 `-version`/`-v` 时输出版本变量值 `v0.1.2`（退出码 `0`）；标志解析错误或存在多余位置参数时向 `stderr` 输出错误提示并返回退出码 `2`。
- **字符串混淆破解**：目标业务路径中存在 **5 处** Garble `-literals` 加密字符串（覆盖 `simple`、`seed`、`split`、`swap` 四种混淆器），已全部通过汇编指令与跳转表静态模拟 100% 无损还原。

---

## 二、样本指纹与混淆/保护判定

### 2.1 基础文件与区段特征（直接观测事实）

| 属性 | 观测值 | 证据来源 / REA `evidence_id` |
| --- | --- | --- |
| 文件路径 | `.../scratch/blind-decompile/target_bin` | 文件系统只读检查 |
| 文件大小 | `1,872,007` 字节（约 1.8 MB） | `inspect_go_binary`（`ev_3632bd234a2ca803502b9fa052122cc6e5c185a4079ca94e94435cdddb4fd1da`） |
| SHA-256 | `cf83d24a9c55c0d125737b7ab67fe9fae79173bfd4ab83617d216559c12807a7` | `shasum -a 256` / REA |
| 格式与架构 | ELF 64-bit LSB executable, x86-64, statically linked, stripped | `file` / `binary_overview`（`ev_66acb7693f11ce7e3cf62459a1d470c8e50a26ccc9b52d2e0cd5a128cb1d7dad`） |
| 入口地址（`e_entry`） | `0x457b60` | ELF 头 / `analyze_function`（`ev_a10dad37041a1fe4bb52a596a0b1d70397b99deb32d6e042a08f613ae47be86a`） |
| 符号与调试表 | `.symtab=无`，DWARF=无（13 个节，含 `.text`、`.rodata`、`.typelink`、`.itablink`、`.gopclntab`、`.go.buildinfo`、`.noptrdata`、`.data`、`.bss`、`.noptrbss`） | ELF 节表解析 / `binary_overview` |
| 整文件香农熵 | `5.9529`，高熵区间（`>=7.2`）为 `0` 个，低熵区间（`<=1.0`）为 `0` 个 | `inspect_byte_entropy`（`ev_a0b3f17498d1759d703e8080cc91ca480ee09778f0ed9b99dda0950cf763e4ea`） |

### 2.2 保护与混淆机制判定（直接二进制证据）

1. **排除加壳（如 UPX）**：
   - 整文件字节熵 `5.9529`，无任何 `>=7.2` 的高熵压缩块；ELF 保留全部标准 Go 节布局（`.text` `0x401000` 起、`1,022,581` 字节；`.rodata` `0x4fb000` 起）。
2. **确认去符号（`-ldflags="-s -w"`）**：
   - ELF 节表不含 `.symtab`、`.strtab` 及任何 `.debug_*` DWARF 区段。
3. **确认 Garble 混淆（含 `-tiny` 元数据裁剪与 `-literals` 字面量混淆）**：
   - **证据 1 — `.go.buildinfo` 被清空**：`.go.buildinfo`（`0x5b6000`，48 字节）仅含 `\xff Go buildinf:\x08\x02`、内联版本字符串 `"unknown"`（7 字节）及长度为 `0` 的模块区段，主模块路径、依赖与 `-ldflags` 均被抹除（`ev_3632bd234a2ca803502b9fa052122cc6e5c185a4079ca94e94435cdddb4fd1da`）。
   - **证据 2 — `.gopclntab` 魔数篡改**：`.gopclntab`（`0x5476e0`，`449,792` 字节）头部前 4 字节为 **`0x4fabcda1`**（而非 Go 1.20+ 标准魔数 `0xfffffff1`），导致 Ghidra 12.2 的 `GoSymtab` 分析器无法自动识别 Go 符号表（`search_procedures("main")` 返回 `0` 行，`ev_8bf0122835a44c3ac2a455ad376d02580660c5033c9c853edfbaa8356e8d987d`），常规 `.gopclntab` 校验脚本亦拒认。但跳过魔数按 Go 1.20+ `pcHeader` 布局解析时，表内 `nfunc=2219`、`nfiles=147`、`textStart=0x401000` 等偏移全部自洽。
   - **证据 3 — 函数名大规模置空与标识符随机化（`-tiny` + 标识符混淆）**：在 `2,219` 个函数中，多达 **`1,996` 个**函数名被置为空字符串 `""`，仅剩 `223` 个运行时/反射/接口方法保留非空名称；其中非 runtime 标准库包名与类型名被替换为随机短标识符（如 `l91IBv.(*BEmGbt).Parse` 对应 `flag.(*FlagSet).Parse`、`svo_4n.BJr2sFDl7iB` 对应 `fmt.Fprintf`、`s2DaU_rz.L5nDDZLLX` 对应 `os.Exit`），汇编源文件名亦被随机化（如 `runtime/G5FaVTLqr8.s`、`internal/bytealg/ZXHVmYmL.s`）并出现占位路径 `??`。
   - **证据 4 — 编译期字符串字面量加密（`-literals`）**：在核心业务函数中直接观测到 Garble 四类典型字面量解密桩（内联加表 `simple`、链式闭包 `seed`、跳转表状态机 `split`、字节对换异或 `swap`），在 `os.init`（`0x4e0e69`）等标准库初始化代码中亦存在同类解码桩。
   - **Go 版本系列推断**：尽管 `.go.buildinfo` 报告 `unknown`，`.gopclntab` 文件表包含 `internal/chacha8rand` 与 `runtime/trace2*.go`（均为 Go 1.22 引入的标准库/运行时文件），结合 Go 1.20+ `pcHeader` 布局及 `ABIInternal` 寄存器调用约定，可推断编译器为 **Go 1.22 系列**（具体补丁号静态不可知）。

---

## 三、绕过混淆的静态定位路径

由于 `.gopclntab` 魔数被改写且 `main.*` 名称全部置空，常规符号搜索失效。本次通过**双路径交叉验证**精准锁定全部业务函数：

1. **启动链精确溯源（从 ELF 入口到 `main.main`）**：
   - ELF `e_entry` = `0x457b60`（`_rt0_amd64_linux`）跳转至 `0x454460`（`runtime.rt0_go`，`ev_a10dad37041a1fe4bb52a596a0b1d70397b99deb32d6e042a08f613ae47be86a`）。
   - `0x454460` 将 `0x541cc8`（`runtime.mainPC`）传入 `runtime.newproc`；经 `read_bytes(0x541cc8, 16)`（`ev_660714e96de097e0c52a63b98594880f1d20bbcbee676b1f0efe23e821721e53`）读得 `runtime.main` 地址为 **`0x4305a0`**。
   - 反汇编 `0x4305a0` 在 `0x430834` 处加载 `0x528410`（`runtime.main_main` 的 `funcval`）并间接调用；经 `read_bytes(0x528410, 8)`（`ev_f9ecf749db2ef87534f6f54237edba9270cb83ea4dde036663e036ed708455ed`）直接读得 **`0x4f9b20`**，唯一确认 `0x4f9b20` 为 `main.main`。
2. **`.text` 尾部与 `.gopclntab` 边界核对**：
   - 忽略魔数解析 `.gopclntab` 全部 `2,219` 个函数边界后，发现 `flag` 包（`l91IBv`）止于 `0x4f9a20..0x4f9b20`（`type:.eq.l91IBv.PcgvT6lV`），而从 **`0x4f9b20`** 直至 `.text` 末尾 **`0x4faa74`** 恰好仅有 **7 个连续函数**，完整覆盖 `main` 包全部代码（无任何 `main.init` 或遗漏函数）：

| 地址范围 | 大小（字节） | Ghidra 名称 | 经静态分析确认的职责 | REA `evidence_id` |
| --- | ---: | --- | --- | --- |
| `0x4f9b20` – `0x4f9ba0` | 128 | `FUN_004f9b20` | **`main.main`**（入口包装，传参并调用 `os.Exit`） | `ev_0fbe9fa1ed881e593bef999efd92173f27a3561d09d4446c85629c7684e4750a` |
| `0x4f9ba0` – `0x4f9fc0` | 1056 | `FUN_004f9ba0` | **核心业务逻辑函数**（推断签名 `run(stdout, stderr io.Writer, args []string) int`） | `ev_541852b13a07068a1e5984c103b4ad82c8c149b8d7312f72c071f7da9ce46d24` |
| `0x4f9fc0` – `0x4fa160` | 416 | `FUN_004f9fc0` | Garble `seed` 解码器 #2（返回 `"print version"`） | `ev_62e2ce78275db9ed27a52437fd7d34fe102ab2e57e68f70d85c0d181655971ad` |
| `0x4fa160` – `0x4fa240` | 224 | `FUN_004fa160` | Garble `seed` 链式闭包体（被 `0x4f9fc0` 连续调用 13 次） | `ev_0a1e9a4a1a28cdbad79dc1ba56d967ca6a4422ecf0e6b58a0cc6984c660cc880` |
| `0x4fa240` – `0x4fa5e0` | 928 | `FUN_004fa240` | Garble `split` 状态机解码器 #3（返回 `"hello: %v\n"`） | `ev_f437c47a748b4899cc7711955e4dc804ef782c6438509d5594c0576aa2dc2792` |
| `0x4fa5e0` – `0x4fa9a0` | 960 | `FUN_004fa5e0` | Garble `split` 状态机解码器 #4（返回 `"hello: unexpected argument: %s\n"`） | `ev_c46c9b8b4c977b36b1cc418e8b36b8e04e325c6e716254a020bb4d5f5b3f8270` |
| `0x4fa9a0` – `0x4faa74` | 212 | `FUN_004fa9a0` | Garble `swap` 置换异或解码器 #5（返回 `"Hello, world!"`） | `ev_8d3485eb89afa45d95935cb8031668ef945e479114a33c1138da33df6235dc78` |

3. **标准库依赖函数与全局变量锚定**：
   - `0x5c8150` = `os.Stdout`（`xrefs` `ev_c225a7242c33a0f098b029362b6cc116d4b628e47e980c65181e9ffbc845ab80` 指向 `os.init` `0x4e0e56`，由 `0x5b6158` = `fd 1` 初始化）
   - `0x5c8158` = `os.Stderr`（`xrefs` `ev_4f3782f1f7ff5b93fa2a2f7402bed879538a5e2825de1fec4947e23e22b75c85` 指向 `os.init` `0x4e0edd`，由 `0x5b6160` = `fd 2` 初始化）
   - `0x5c1c00` = `io.Discard`（`itab 0x542018`，具体类型 `z1HAws2LKV.bq2JOoH_` 实现 `io.Writer`，数据指针 `0x6288c0`）
   - `0x4e2f20`（`s2DaU_rz.L5nDDZLLX`）= `os.Exit`（`ev_04d24094dfe0eab769501cdb4c344972b0c14371636f1f920ac2481d31ca523c`）
   - `0x4e6d40`（`svo_4n.BJr2sFDl7iB`）= `fmt.Fprintf`（`ev_7cc451d2ac0b444ffa026c48fff51a6d6cc36b6329d78adbd145606be0df26fd`）
   - `0x4e7020`（`svo_4n.G7eEf4X3S41`）= `fmt.Fprintln`（`ev_4707f41d1f19d64dd8a190860905995f10c2f6f9c8499783a2d942cd553c545e`，且核对 `0x4edee0` 末尾 `0x4ee041` 写入换行符 `0x0a`）
   - `0x4f5fc0`（`l91IBv.(*BEmGbt).Var`）= `flag.(*FlagSet).Var`、`0x4f72e0`（`l91IBv.(*BEmGbt).Parse`）= `flag.(*FlagSet).Parse`

---

## 四、静态字符串解码与明文字面量汇总

### 4.1 5 处 Garble `-literals` 加密字符串静态还原

所有加密字符串均依据原始机器指令与只读数据区字节通过 Python 精确模拟解码：

| 序号 | 解码位置 | 混淆器类型 | 算法核心细节与静态输入 | 还原结果（精确字节） | 关联 REA `evidence_id` |
| --- | --- | --- | --- | --- | --- |
| 1 | `0x4f9ca6`–`0x4f9cf9`（内联于 `0x4f9ba0`） | `simple`（字节逐位相加） | 13 字节栈初始数组（`0x58b3766822a9728a` + `0xb80741733358b376` 重叠写入）与 `.rodata` 表 `0x52234a`（`e600c04c0caac30d3f002868b6`）逐字节模 256 相加 | `"print version"`（13B） | `ev_704b5b05ec2936ccd214a77dd33c81c7232a6b62a25621beb02a9889e16e7d66` |
| 2 | `0x4f9fc0` + `0x4fa160` | `seed`（链式闭包增量累加） | 初始状态 `*state = 0xa0`，连续 13 次调用自返回闭包 `0x4fa160`，累加差分序列 `[-0x30, +2, -9, +5, +6, -0x54, +0x56, -0x11, +0xd, +1, -0xa, +6, -1]` 并追加到 `[]byte` | `"print version"`（13B） | `ev_62e2ce78275db9ed27a52437fd7d34fe102ab2e57e68f70d85c0d181655971ad`、`ev_0a1e9a4a1a28cdbad79dc1ba56d967ca6a4422ecf0e6b58a0cc6984c660cc880` |
| 3 | `0x4fa240` | `split`（状态机 + 跳转表 `0x5438c0`） | 初值 `state=2, key=0x21, step=0`，按 `2→3→11→8→5→4→10→6→7→0→9→1` 逐字节拼接 10 字节密文，每步 `key = (state*step)^key`，在 `case 9` 对每字节加 `(i ^ key)` | `"hello: %v\n"`（10B） | `ev_a1d5710835231623213a0403b75bcb6649f28d409e543ce7b3bba50ddb74d0d5` |
| 4 | `0x4fa5e0` | `split`（状态机 + 跳转表 `0x543320`） | 初值 `state=0, key=0x68, step=0`，按 `0→6→10→7→4→1→8→3→2→9→5` 分 9 块（3/4 字节）拼接 31 字节密文，在 `case 9`（此时 `key=0x1e`）逐字节异或 `(i ^ 0x1e)`；**注：Ghidra 伪代码因跳转表分析缺漏了奇数分支 `1,3,7,9`，通过原始汇编与跳转表 `0x543320` 完整补齐** | `"hello: unexpected argument: %s\n"`（31B） | `ev_dc4934f69ad0076f5f958e76b6c8781b331eb749a9be4dcd903cbe9688d9c03c` |
| 5 | `0x4fa9a0` | `swap`（索引对换 + 异或） | 13 字节初始缓冲（`54 65 ce de a1 00 d2 94 6f f1 a9 6f 21`）按 8 组索引对 `(d, s)`（16 字节表）迭代，以 `mask = ((s^d)+i-0x50) & 0xff` 对 `buf[d]` 与 `buf[s]` 异或并互换 | `"Hello, world!"`（13B） | `ev_8d3485eb89afa45d95935cb8031668ef945e479114a33c1138da33df6235dc78` |

### 4.2 未混淆明文常量与全局变量（直接观测事实）

| 虚拟地址 | 区段 | 长度 | 明文值 | 使用点与语义 | REA `evidence_id` |
| --- | --- | ---: | --- | --- | --- |
| `0x521a28` | `.rodata` | 5 | `"hello"` | `0x4f9c0c`：`flag.NewFlagSet("hello", flag.ContinueOnError)` 名称 | `ev_68b90dc9eb8ec2869645b138942c1941a8147d7e157e41ddd4d2568dc0ed3271` |
| `0x521c78` | `.rodata` | 7 | `"version"` | `0x4f9d08`：`fs.BoolVar(&showVersion, "version", false, ...)` 标志名 | `ev_d32a48f24b62356fe95ad1427f2799f9e55e784423325343bd8acf8d23b46126` |
| `0x521918` | `.rodata` | 1 | `"v"` | `0x4f9d3a`：`fs.BoolVar(&showVersion, "v", false, ...)` 短标志名 | `ev_50aaa3f2b8be8c24c7bfd183d7a99f59596ccceda5f14a2e4fb0fa103dfe9c2f` |
| `0x5c1be0` → `0x541bf4` | `.data` → `.rodata` | 6 | `"v0.1.2"` | `0x4f9da9`：包级字符串变量（`xrefs` 仅此 1 处读引用，无写入点） | `ev_d492796fe5899cf14f372ea2057e489d955734c41f49c97d1e832f5bb9103a7d`、`ev_0c3c04758a8a7ef07f5d2a94759d8e0a1cb98c221b36cf5fbf14aa230eb25a0e`、`ev_6737fed1ac7e32a7ddf64318599070bdaddc8305e360882e158ffb7abf04929b` |

---

## 五、Go ABI 纠偏与恢复出的控制流

### 5.1 关键 Ghidra 纠偏点

1. **寄存器参数重组（Go `ABIInternal`）**：Ghidra 将 `0x4f9ba0` 拆成 7 个独立 `undefined8` 参数；核对调用点 `0x4f9b3b`–`0x4f9b79` 确认其真实 Go 签名为 `(stdout io.Writer, stderr io.Writer, args []string) int`（`(RAX, RBX)` = `os.Stdout`，`(RCX, RDI)` = `os.Stderr`，`(RSI, R8, R9)` = `os.Args[1:]`，返回 `RAX` 直接传入 `os.Exit`）。
2. **内联标准库调用还原**：`0x4f9bf3`–`0x4f9c90` 直接分配 `*flag.FlagSet`（`0x51bb60`，104B）并填充 `name="hello"`、`errorHandling=0`、`Usage=defaultUsage`、`output=io.Discard`，对应源码中的 `flag.NewFlagSet("hello", flag.ContinueOnError)` 与 `fs.SetOutput(io.Discard)`；`0x4f9e60`–`0x4f9e7a` 为内联的 `fs.Arg(0)`。
3. **不完整跳转表纠偏**：`0x4fa5e0` 在 Ghidra 中出现 `Could not find normalized switch variable to match jumptable` 且函数体非连续（缺失奇数分支 `1, 3, 7, 9`）；通过 `read_bytes(0x543320, 88)` 与完整 `.text` 反汇编补全全部 11 个跳转项，完整还原 31 字节格式串。

### 5.2 恢复出的完整控制流

```mermaid
flowchart TD
    M["main.main (0x4f9b20)<br/>os.Exit(run(os.Stdout, os.Stderr, os.Args[1:]))"] --> R["run (0x4f9ba0)<br/>NewFlagSet('hello', ContinueOnError)<br/>SetOutput(io.Discard)<br/>BoolVar(-version / -v, false, 'print version')"]
    R --> P["fs.Parse(args) (0x4f72e0)"]
    P -->|err != nil| E1["fmt.Fprintf(stderr, 'hello: %v\\n', err)<br/>return 2"]
    P -->|err == nil| N{"fs.NArg() > 0?<br/>([fs+0x38] != 0)"}
    N -->|是| E2["fmt.Fprintf(stderr, 'hello: unexpected argument: %s\\n', fs.Arg(0))<br/>return 2"]
    N -->|否| V{"showVersion == true?<br/>(*local_30 != 0)"}
    V -->|是| O1["fmt.Fprintln(stdout, version)<br/>输出 'v0.1.2' · return 0"]
    V -->|否| O2["fmt.Fprintln(stdout, 'Hello, world!')<br/>return 0"]

    classDef entry fill:#dbeafe,stroke:#2563eb,color:#1e3a8a;
    classDef err fill:#fee2e2,stroke:#dc2626,color:#7f1d1d;
    classDef ok fill:#dcfce7,stroke:#16a34a,color:#14532d;
    classDef dec fill:#fef3c7,stroke:#d97706,color:#78350f;
    class M,R,P entry;
    class N,V dec;
    class E1,E2 err;
    class O1,O2 ok;
```

---

## 六、证据分级：已观测事实 / 语义推断 / 静态未知项

### 6.1 已观测事实（Observed Facts）

- `target_bin` 为静态链接、无 `.symtab`/DWARF、未加壳（熵 `5.9529`）的 Linux x86-64 ELF Go 二进制；`.go.buildinfo` 仅保留 `"unknown"`，`.gopclntab` 魔数被改为 `0x4fabcda1` 且 `1996/2219` 函数名为空。
- `runtime.main`（`0x4305a0`）经 `0x528410` 调用 `0x4f9b20`；`0x4f9b20` 切分 `os.Args[1:]` 并连同 `os.Stdout`/`os.Stderr` 传入 `0x4f9ba0`，再以返回值调用 `os.Exit`（`0x4e2f20`）。
- `0x4f9ba0` 注册了共享同一 `*bool` 的 `"version"` 与 `"v"` 标志，调用 `flag.(*FlagSet).Parse`，按“解析错误 → 位置参数非空 → 版本标志为真 → 默认输出”四分支执行，返回值分别为 `2`、`2`、`0`、`0`。
- `.data` `0x5c1be0` 处存在静态字符串头 `{ptr: 0x541bf4, len: 6}`，指向 `"v0.1.2"`，全程序仅 `0x4f9da9` 读取，无写入点。
- 5 处混淆字符串经原始指令与跳转表静态模拟分别精确还原为 `"print version"`、`"print version"`、`"hello: %v\n"`、`"hello: unexpected argument: %s\n"`、`"Hello, world!"`。

### 6.2 语义推断（Inferences）

- 混淆工具与参数推断为 **Garble** 并启用了 **`-tiny`**（魔数改写、`.go.buildinfo` 清空、大量函数名置空）与 **`-literals`**（`simple`/`seed`/`split`/`swap` 四类字面量解密桩）。
- 编译器版本系列推断为 **Go 1.22.x**（依据 `.gopclntab` 中 `internal/chacha8rand` 与 `runtime/trace2*.go` 源文件记录）。
- `0x4f9ba0` 命名为 `run`，包级变量 `0x5c1be0` 命名为 `version`，局部变量命名为 `fs`、`showVersion`、`err`；`[fs+0x38] != 0` 还原为 `fs.NArg() > 0`（与 `fs.NArg() != 0` 机器码等价）。
- `0x5c1be0`（`"v0.1.2"`）作为 `.data` 中未被 `-literals` 混淆的只读包级字符串变量，高度可能由构建期 `-ldflags "-X main.<var>=v0.1.2"` 注入（或被 Garble 跳过混淆）。

### 6.3 静态未知项（Static Unknowns）

- **原始非入口标识符名称**：`0x4f9ba0`（重建为 `run`）、包级变量 `0x5c1be0`（重建为 `version`）以及所有局部变量在原始源码中的确切名称（已被 `-s -w` 与 Garble `-tiny` 永久剥离）。
- **精确编译器补丁版本、模块路径与构建参数**：`.go.buildinfo` 已被剥离为 `"unknown"`，无法从二进制直接确认 Go 精确补丁号、原始 `go.mod` 模块路径、Garble 具体版本号/随机种子及 `-ldflags` 原文。
- **版本变量的源码初始值**：若 `0x5c1be0` 确系链接期 `-X` 覆写，则其覆写前在源码中的原始字面默认值静态不可知。
- **动态运行行为**：遵循本次纯静态盲测铁律，未执行 `target_bin`，所有行为结论均源自静态指令、元数据与算法模拟。
