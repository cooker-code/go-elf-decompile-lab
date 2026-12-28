#!/usr/bin/env python3
"""
通用 Go ELF64 只读前置侦察、混淆判定与元数据解析脚本（零第三方依赖）。

用途：
  在不启动 Ghidra、不执行目标二进制的前提下，作为 Go 反编译流程第 1 步（混淆/保护前置判定）
  与第 3 步（函数定位/字符串切片）的核心只读工具：
  1. 解析 ELF64 节头表，计算整文件与各区段香农熵，识别 UPX/高熵加壳与去符号（-s -w）状态；
  2. 检查 .go.buildinfo 完整性（是否被清空或置为 "unknown"）；
  3. 解析 .gopclntab（支持标准 Go 1.18+/1.20+ 魔数 0xfffffff0/0xfffffff1，以及被 Garble 篡改魔数时的启发式回退解析），
     统计空函数名比例、随机化标识符特征、残余源码路径与 Go 版本线索；
  4. 输出结构化的「是否混淆 + 混淆/保护方式判定结论」与下一步路由建议；
  5. 支持按前缀/子串过滤业务函数，以及按 <vaddr>:<len> 精确切片读取无 '\\0' Go 字符串。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import struct
import sys
from collections import Counter
from pathlib import Path
from typing import Any


ELF_MAGIC = b"\x7fELF"
BUILDINFO_MAGIC = b"\xff Go buildinf:"
PCLNTAB_MAGIC_102 = 0xFFFFFFFB  # Go 1.2 - 1.15
PCLNTAB_MAGIC_116 = 0xFFFFFFFA  # Go 1.16 - 1.17
PCLNTAB_MAGIC_118 = 0xFFFFFFF0  # Go 1.18 - 1.19
PCLNTAB_MAGIC_120 = 0xFFFFFFF1  # Go 1.20+

STANDARD_PCLN_MAGICS = {
    PCLNTAB_MAGIC_102: "Go 1.2-1.15",
    PCLNTAB_MAGIC_116: "Go 1.16-1.17",
    PCLNTAB_MAGIC_118: "Go 1.18-1.19",
    PCLNTAB_MAGIC_120: "Go 1.20+",
}

# 常见 Go 运行时与标准库前缀（用于粗分“未被随机化的标准包”与“疑似混淆包名”）
KNOWN_STD_PREFIXES = (
    "runtime",
    "internal/",
    "syscall",
    "sync",
    "os",
    "io",
    "fmt",
    "flag",
    "reflect",
    "strconv",
    "strings",
    "bytes",
    "errors",
    "time",
    "math",
    "sort",
    "unicode",
    "net",
    "crypto",
    "encoding",
    "context",
    "bufio",
    "path",
    "regexp",
    "type:",
    "go:",
    "main.",
    "plugin.",
)

# 匹配典型的 Garble 随机化标识符（混合大小写+数字/下划线且非标准可读词）
OBF_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{5,24}$")


def shannon_entropy(blob: bytes) -> float:
    """计算字节序列的香农熵（范围 0.0 ~ 8.0）。"""
    if not blob:
        return 0.0
    counts = Counter(blob)
    total = len(blob)
    return -sum((c / total) * math.log2(c / total) for c in counts.values())


def read_cstr(blob: bytes, offset: int) -> str:
    """从字节流指定偏移读取以 \\x00 结尾的 UTF-8 字符串。"""
    if offset < 0 or offset >= len(blob):
        return ""
    end = blob.find(b"\x00", offset)
    if end == -1:
        end = len(blob)
    return blob[offset:end].decode("utf-8", errors="replace")


def read_uvarint(blob: bytes, offset: int) -> tuple[int, int]:
    """读取 Go encoding/binary 风格的无符号变长整数，返回 (value, next_offset)。"""
    val = 0
    shift = 0
    pos = offset
    while pos < len(blob) and shift < 64:
        b = blob[pos]
        pos += 1
        val |= (b & 0x7F) << shift
        if (b & 0x80) == 0:
            return val, pos
        shift += 7
    raise ValueError("uvarint 解码越界")


def parse_elf64_sections(data: bytes) -> dict[str, Any]:
    """解析小端 64 位 ELF 文件头与全部节区（Section）。"""
    if len(data) < 64 or data[:4] != ELF_MAGIC:
        raise ValueError("目标文件不是有效的 ELF 二进制。")
    ei_class, ei_data = data[4], data[5]
    if ei_class != 2 or ei_data != 1:
        raise ValueError(f"当前脚本仅支持 ELF64 小端格式（检测到 class={ei_class}, data={ei_data}）。")

    e_machine = struct.unpack_from("<H", data, 18)[0]
    e_entry = struct.unpack_from("<Q", data, 24)[0]
    e_shoff = struct.unpack_from("<Q", data, 40)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", data, 58)

    sections: dict[str, dict[str, Any]] = {}
    section_headers_present = e_shoff != 0 and e_shnum != 0

    if section_headers_present:
        shstr_hdr_off = e_shoff + e_shstrndx * e_shentsize
        if shstr_hdr_off + 40 <= len(data):
            _, _, _, _, shstr_off, shstr_size = struct.unpack_from("<IIQQQQ", data, shstr_hdr_off)
            shstrtab = data[shstr_off : shstr_off + shstr_size]
            for idx in range(e_shnum):
                off = e_shoff + idx * e_shentsize
                if off + 40 > len(data):
                    break
                sh_name, sh_type, sh_flags, sh_addr, sh_offset, sh_size = struct.unpack_from(
                    "<IIQQQQ", data, off
                )
                name = read_cstr(shstrtab, sh_name)
                if not name:
                    continue
                sections[name] = {
                    "name": name,
                    "type": sh_type,
                    "flags": sh_flags,
                    "vaddr": sh_addr,
                    "offset": sh_offset,
                    "size": sh_size,
                }

    machine_map = {62: "x86_64", 183: "aarch64", 243: "riscv64"}
    return {
        "arch": machine_map.get(e_machine, f"machine_{e_machine}"),
        "entry": e_entry,
        "section_headers_present": section_headers_present,
        "sections": sections,
    }


def vaddr_to_file_offset(sections: dict[str, dict[str, Any]], vaddr: int, length: int) -> tuple[str, int] | None:
    """将虚拟地址映射回 ELF 文件偏移，并确认读取区间落在有文件实体（非 NOBITS）的节内。"""
    for name, sec in sections.items():
        if sec["type"] == 8 or sec["vaddr"] == 0 or sec["size"] == 0:
            continue
        start = sec["vaddr"]
        end = start + sec["size"]
        if start <= vaddr and (vaddr + length) <= end:
            return name, sec["offset"] + (vaddr - start)
    return None


def inspect_buildinfo_section(data: bytes, sections: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """只读检查 .go.buildinfo（Go 1.18+ 内联编码），判断构建信息是否完整或被清空。"""
    if ".go.buildinfo" not in sections:
        return {"present": False, "status": "missing"}
    sec = sections[".go.buildinfo"]
    blob = data[sec["offset"] : sec["offset"] + sec["size"]]
    if len(blob) < 32 or not blob.startswith(BUILDINFO_MAGIC):
        return {
            "present": True,
            "size": sec["size"],
            "status": "invalid_magic",
            "leading_hex": blob[:16].hex(),
        }

    ptr_size = blob[14]
    flags = blob[15]
    inline = bool(flags & 0x02)
    info: dict[str, Any] = {
        "present": True,
        "size": sec["size"],
        "ptr_size": ptr_size,
        "inline": inline,
        "status": "ok",
    }

    if inline:
        # Go 1.18+ 内联格式：偏移 32 起依次为 uvarint-prefixed version 与 uvarint-prefixed modinfo
        try:
            vlen, pos = read_uvarint(blob, 32)
            go_ver = blob[pos : pos + vlen].decode("utf-8", errors="replace")
            pos += vlen
            mlen, pos = read_uvarint(blob, pos)
            mod_raw = blob[pos : pos + mlen]
            # modinfo 通常前后各带 16 字节哨兵
            mod_text = mod_raw[16:-16].decode("utf-8", errors="replace") if len(mod_raw) >= 32 else ""
            info["go_version"] = go_ver
            info["module_bytes_len"] = mlen
            info["module_preview_lines"] = [l for l in mod_text.splitlines() if l.strip()][:12]
            if go_ver in ("", "unknown") and mlen == 0:
                info["status"] = "cleared_or_unknown"
        except Exception as exc:
            info["status"] = f"parse_error:{exc}"
    return info


def looks_like_obfuscated_pkg_symbol(name: str) -> bool:
    """启发式判断函数名是否疑似 Garble 随机化包/符号名（仅检测 pkg.sym 形态，排除无点号运行时汇编符号与标准库）。"""
    if not name or "." not in name or name.startswith(KNOWN_STD_PREFIXES):
        return False
    # 排除编译器/运行时内置的 go: / type: / runtime/internal 等
    pkg = name.split(".", 1)[0]
    seg = pkg.rsplit("/", 1)[-1] if "/" in pkg else pkg
    if not OBF_IDENT_RE.match(seg):
        return False
    # 常规 Go 包名规范为全小写（偶含末尾数字如 sha256/utf8）；Garble 随机包名常混杂大小写与数字/下划线
    has_upper = any(c.isupper() for c in seg)
    has_lower = any(c.islower() for c in seg)
    has_digit_or_us = any(c.isdigit() or c == "_" for c in seg)
    return has_upper and has_lower and has_digit_or_us


def parse_gopclntab(data: bytes, sec: dict[str, Any], text_sec: dict[str, Any] | None) -> dict[str, Any]:
    """
    解析 .gopclntab 函数表与文件表。
    支持 Go 1.18+/1.20+ 标准魔数；若魔数被篡改（如 Garble），自动校验结构字段并尝试按 Go 1.18+/1.20+ 布局回退解析。
    """
    base = sec["offset"]
    pcln = data[base : base + sec["size"]]
    if len(pcln) < 72:
        raise ValueError(".gopclntab 长度不足，无法解析 pcHeader。")

    magic, pad1, pad2, min_lc, ptr_size = struct.unpack_from("<IBBBB", pcln, 0)
    magic_tampered = False

    if magic in (PCLNTAB_MAGIC_118, PCLNTAB_MAGIC_120):
        generation = STANDARD_PCLN_MAGICS[magic]
    elif magic in (PCLNTAB_MAGIC_102, PCLNTAB_MAGIC_116):
        raise ValueError(f"检测到旧版 .gopclntab（{STANDARD_PCLN_MAGICS[magic]}, 0x{magic:08x}），本脚本仅完整解析 Go 1.18+ 布局。")
    else:
        # 启发式检测：pad1/pad2 为 0，minLC 合法，ptrSize 为 8，尝试按 Go 1.18+/1.20+ 布局验证
        if pad1 == 0 and pad2 == 0 and min_lc in (1, 2, 4) and ptr_size == 8:
            magic_tampered = True
            generation = "Go 1.18+/1.20+ (魔数已篡改，启发式回退解析)"
        else:
            raise ValueError(
                f"无法识别的 .gopclntab 头部：magic=0x{magic:08x}, pad=({pad1},{pad2}), minLC={min_lc}, ptrSize={ptr_size}"
            )

    if ptr_size != 8:
        raise ValueError(f"当前脚本仅支持 64 位指针（ptrSize={ptr_size}）。")

    (
        nfunc,
        nfiles,
        text_start,
        funcname_off,
        cu_off,
        filetab_off,
        pctab_off,
        pcln_off,
    ) = struct.unpack_from("<QQQQQQQQ", pcln, 8)

    # 结构一致性校验（尤其用于确认启发式回退解析是否可靠）
    pcln_len = len(pcln)
    if not (
        0 < nfunc < 2_000_000
        and funcname_off < pcln_len
        and cu_off < pcln_len
        and filetab_off <= pcln_len
        and pctab_off <= pcln_len
        and pcln_off + (nfunc + 1) * 8 <= pcln_len
    ):
        raise ValueError(
            f".gopclntab 头部偏移校验失败（magic=0x{magic:08x}, nfunc={nfunc}, pcln_len={pcln_len}），表结构可能已加密或损坏。"
        )
    if text_sec is not None and text_sec["vaddr"] > 0:
        if not (text_sec["vaddr"] <= text_start < text_sec["vaddr"] + text_sec["size"]):
            raise ValueError(
                f".gopclntab textStart ({hex(text_start)}) 未落在 .text 范围内，无法安全回退解析。"
            )

    functab_base = pcln_off
    entry_list: list[tuple[int, int]] = []
    for i in range(nfunc):
        entry_off, func_off = struct.unpack_from("<II", pcln, functab_base + i * 8)
        entry_list.append((entry_off, func_off))
    end_sentinel_off = struct.unpack_from("<I", pcln, functab_base + nfunc * 8)[0]

    functions: list[dict[str, Any]] = []
    empty_name_count = 0
    obf_name_samples: list[str] = []

    for i, (entry_off, func_off) in enumerate(entry_list):
        next_entry_off = entry_list[i + 1][0] if i + 1 < nfunc else end_sentinel_off
        if pcln_off + func_off + 8 > pcln_len:
            continue
        name_off = struct.unpack_from("<i", pcln, pcln_off + func_off + 4)[0]
        func_name = read_cstr(pcln, funcname_off + name_off) if name_off >= 0 else ""
        if not func_name:
            empty_name_count += 1
        elif looks_like_obfuscated_pkg_symbol(func_name) and len(obf_name_samples) < 20:
            obf_name_samples.append(func_name)
        functions.append(
            {
                "name": func_name,
                "start": hex(text_start + entry_off),
                "end": hex(text_start + next_entry_off),
                "size": max(0, next_entry_off - entry_off),
            }
        )

    files: list[str] = []
    cursor = filetab_off
    filetab_end = min(pcln_len, pctab_off if pctab_off > filetab_off else pcln_len)
    while cursor < filetab_end and len(files) < nfiles:
        end = pcln.find(b"\x00", cursor, filetab_end)
        if end == -1:
            break
        item = pcln[cursor:end].decode("utf-8", errors="replace")
        if item:
            files.append(item)
        cursor = end + 1

    # 基于 runtime 源码文件特征推断 Go 最低/大致版本（在 .go.buildinfo 被清空时尤为有用）
    version_clues: list[str] = []
    joined_files = "\n".join(files)
    if "internal/chacha8rand" in joined_files or "runtime/trace2" in joined_files:
        version_clues.append("检测到 internal/chacha8rand 或 runtime/trace2* → Go 1.22+")
    if "internal/runtime/atomic" in joined_files or "unique/" in joined_files:
        version_clues.append("检测到 internal/runtime/* 或 unique → Go 1.23+")
    if "internal/runtime/maps" in joined_files:
        version_clues.append("检测到 internal/runtime/maps (SwissTable) → Go 1.24+")

    return {
        "magic": hex(magic),
        "magic_tampered": magic_tampered,
        "go_pclntab_generation": generation,
        "min_lc": min_lc,
        "ptr_size": ptr_size,
        "nfunc": nfunc,
        "nfiles": nfiles,
        "empty_name_count": empty_name_count,
        "empty_name_ratio": round(empty_name_count / nfunc, 4) if nfunc else 0.0,
        "obf_name_samples": obf_name_samples,
        "version_clues": version_clues,
        "text_start": hex(text_start),
        "functions": functions,
        "files": files,
    }


def assess_obfuscation(
    data: bytes,
    elf: dict[str, Any],
    buildinfo: dict[str, Any],
    pcln: dict[str, Any] | None,
    pcln_error: str | None,
) -> dict[str, Any]:
    """综合熵值、节表、.go.buildinfo 与 .gopclntab 证据，给出明确的混淆/保护判定结论与分析路由。"""
    sections = elf["sections"]
    whole_entropy = round(shannon_entropy(data), 4)
    high_entropy_sections: list[dict[str, Any]] = []
    for name, sec in sections.items():
        if sec["type"] == 8 or sec["size"] < 4096:
            continue
        ent = round(shannon_entropy(data[sec["offset"] : sec["offset"] + sec["size"]]), 4)
        if ent >= 7.2:
            high_entropy_sections.append({"section": name, "entropy": ent, "size": sec["size"]})

    upx_markers = (
        any(name.upper().startswith("UPX") for name in sections)
        or (b"UPX!" in data[:4096])
        or (b"UPX!" in data[-4096:])
    )

    has_symtab = ".symtab" in sections
    has_dwarf = any(name.startswith(".debug_") for name in sections)
    is_stripped = (not has_symtab) and (not has_dwarf)

    mechanisms: list[str] = []
    evidence: list[str] = []

    # 1. 加壳判定
    is_packed = False
    if upx_markers:
        is_packed = True
        mechanisms.append("加壳压缩：UPX（或魔改 UPX）")
        evidence.append("检测到 UPX 节名或头部/尾部 UPX! 特征标记。")
    elif (not elf["section_headers_present"]) or (whole_entropy >= 7.2 and ".gopclntab" not in sections):
        is_packed = True
        mechanisms.append("疑似加壳或自定义加密装载器")
        evidence.append(
            f"整文件熵值={whole_entropy}，节头表存在={elf['section_headers_present']}，且缺失 .gopclntab。"
        )
    elif high_entropy_sections:
        evidence.append(f"存在高熵区段（>=7.2）：{high_entropy_sections}（需检查是否为内嵌压缩资源或局部加密壳）。")
    else:
        evidence.append(f"整文件香农熵 {whole_entropy}（<7.2），无高熵大区段，判定未加壳。")

    # 2. 去符号判定
    if is_stripped:
        mechanisms.append("基础编译裁剪：去符号（-ldflags '-s -w'，无 .symtab 与 DWARF）")
        evidence.append("ELF 节表中不存在 .symtab 与 .debug_* 节。")

    # 3. 编译期混淆判定（重点针对 Garble 及同类 AST/元数据混淆）
    garble_signals = 0
    garble_tiny_signal = False

    if buildinfo.get("status") == "cleared_or_unknown":
        garble_signals += 1
        evidence.append(
            f".go.buildinfo 被清空（size={buildinfo.get('size')}B, go_version={buildinfo.get('go_version')!r}, module_bytes=0）。"
        )
    elif buildinfo.get("status") == "missing" and not is_packed:
        garble_signals += 1
        evidence.append("缺失 .go.buildinfo 区段。")
    elif buildinfo.get("status") == "ok":
        evidence.append(
            f".go.buildinfo 完整（go_version={buildinfo.get('go_version')}, module_bytes={buildinfo.get('module_bytes_len')}）。"
        )

    if pcln is not None:
        if pcln["magic_tampered"]:
            garble_signals += 2
            evidence.append(
                f".gopclntab 头部魔数被篡改为 {pcln['magic']}（标准 Go 1.20+ 应为 0xfffffff1），将导致 Ghidra GoSymtab 失效。"
            )
        if pcln["empty_name_ratio"] >= 0.5:
            garble_signals += 2
            garble_tiny_signal = True
            evidence.append(
                f".gopclntab 中 {pcln['empty_name_count']}/{pcln['nfunc']}（{pcln['empty_name_ratio']*100:.1f}%）函数名被置空（典型 Garble -tiny 特征）。"
            )
        if pcln["obf_name_samples"]:
            garble_signals += 2
            evidence.append(
                f"检测到随机化非 runtime 包/符号名（共采样 {len(pcln['obf_name_samples'])} 项），例如：{pcln['obf_name_samples'][:5]}。"
            )
    elif pcln_error and not is_packed:
        garble_signals += 1
        evidence.append(f".gopclntab 异常：{pcln_error}")

    is_obfuscated = False
    if is_packed:
        verdict = "已加壳（需先脱壳后再判断内部 Go 代码是否混淆）"
        next_route = "脱壳优先路径：确认壳类型（如 upx -d 或隔离环境内存 dump）→ 对脱壳镜像重跑第 1 步判定。"
    elif garble_signals >= 3:
        is_obfuscated = True
        if garble_tiny_signal:
            mechanisms.append("AST/元数据强混淆：高度疑似 Garble（含 -tiny；是否启用 -literals 需在反编译核心业务函数时核对解码桩）")
        else:
            mechanisms.append("AST/标识符混淆：高度疑似 Garble（默认模式或同类符号混淆器；是否启用 -literals 需核对反编译字符串桩）")
        verdict = "已混淆（编译期 Go 混淆，高度疑似 Garble）"
        next_route = (
            "混淆逆向路径：绕过失效的 Ghidra 符号搜索，走 ELF Entry → rt0_go → runtime.mainPC → main.main 硬链路定位业务入口；"
            "利用本脚本回退解析的 .gopclntab 函数边界定位业务函数，并对可能存在的 simple/seed/split/swap 字符串解码桩执行静态模拟解码。"
        )
    elif garble_signals in (1, 2):
        is_obfuscated = True
        mechanisms.append("疑似轻度混淆或自定义元数据裁剪")
        verdict = "疑似存在部分混淆/元数据篡改"
        next_route = "谨慎分析路径：先核对异常元数据来源，若 Ghidra 符号恢复不完整则走 ELF 入口链定位 main.main。"
    else:
        if is_stripped:
            verdict = "未混淆（仅常规 -s -w 去符号发布构建）"
        else:
            verdict = "未混淆（保留完整符号/元数据）"
        next_route = "常规 Go 反编译路径：inspect_go_binary 提取构建信息 → 按主模块前缀筛选业务函数 → REA + Ghidra 常规反编译与 ABI 纠偏。"

    return {
        "verdict": verdict,
        "is_packed": is_packed,
        "is_stripped": is_stripped,
        "is_obfuscated": is_obfuscated,
        "whole_file_entropy": whole_entropy,
        "high_entropy_sections": high_entropy_sections,
        "detected_mechanisms": mechanisms,
        "evidence": evidence,
        "next_step_route": next_route,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Go ELF64 只读前置侦察、混淆判定与元数据解析工具"
    )
    parser.add_argument("binary", help="目标 Go ELF64 二进制路径")
    parser.add_argument(
        "--prefix",
        action="append",
        default=[],
        help="按前缀精确过滤 .gopclntab 函数名（可多次指定，如 --prefix main. --prefix github.com/org/app）",
    )
    parser.add_argument(
        "--filter",
        action="append",
        default=[],
        help="按子串过滤 .gopclntab 函数名（可多次指定）",
    )
    parser.add_argument(
        "--tail-funcs",
        type=int,
        default=0,
        help="输出 .gopclntab 末尾 N 个函数（在 -tiny 清空函数名时用于快速观察位于 .text 尾部的 main 包函数候选）",
    )
    parser.add_argument(
        "--files",
        action="store_true",
        help="输出与过滤词匹配的源文件路径（未传过滤词时输出非标准库候选路径前 50 条）",
    )
    parser.add_argument(
        "--read-str",
        action="append",
        default=[],
        help="按虚拟地址与字节长度读取精确字符串切片，格式 <hex_vaddr>:<len>（可多次指定，如 0x4a86bb:5）",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="以 JSON 格式输出结果",
    )
    args = parser.parse_args()

    target = Path(args.binary).expanduser().resolve()
    if not target.is_file():
        print(f"错误：找不到目标文件 {target}", file=sys.stderr)
        return 1

    data = target.read_bytes()
    sha256 = hashlib.sha256(data).hexdigest()

    try:
        elf = parse_elf64_sections(data)
    except ValueError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2

    sections = elf["sections"]
    key_section_names = [
        ".text",
        ".rodata",
        ".typelink",
        ".itablink",
        ".gopclntab",
        ".go.buildinfo",
        ".noptrdata",
        ".data",
        ".bss",
    ]
    key_sections = {
        name: {
            "vaddr": hex(sections[name]["vaddr"]),
            "offset": hex(sections[name]["offset"]),
            "size": sections[name]["size"],
        }
        for name in key_section_names
        if name in sections
    }

    buildinfo = inspect_buildinfo_section(data, sections)

    pcln: dict[str, Any] | None = None
    pcln_error: str | None = None
    if ".gopclntab" in sections:
        try:
            pcln = parse_gopclntab(data, sections[".gopclntab"], sections.get(".text"))
        except ValueError as exc:
            pcln_error = str(exc)
    else:
        pcln_error = "未找到 .gopclntab 区段（可能非 Go 二进制、已加壳或被移除）。"

    obfuscation = assess_obfuscation(data, elf, buildinfo, pcln, pcln_error)

    result: dict[str, Any] = {
        "path": str(target),
        "size_bytes": len(data),
        "sha256": sha256,
        "arch": elf["arch"],
        "entry": hex(elf["entry"]),
        "obfuscation_assessment": obfuscation,
        "buildinfo_check": buildinfo,
        "key_sections": key_sections,
        "has_symtab": ".symtab" in sections,
        "has_dwarf": any(name.startswith(".debug_") for name in sections),
    }

    if pcln is not None:
        if args.prefix or args.filter:
            matched_funcs = [
                fn
                for fn in pcln["functions"]
                if any(fn["name"].startswith(p) for p in args.prefix)
                or any(token in fn["name"] for token in args.filter)
            ]
            filter_desc = [f"prefix:{p}" for p in args.prefix] + [
                f"contains:{t}" for t in args.filter
            ]
        else:
            matched_funcs = [fn for fn in pcln["functions"] if fn["name"].startswith("main.")]
            filter_desc = ["prefix:main. (默认)"]

        g_out: dict[str, Any] = {
            "magic": pcln["magic"],
            "magic_tampered": pcln["magic_tampered"],
            "generation": pcln["go_pclntab_generation"],
            "total_functions": pcln["nfunc"],
            "empty_name_count": pcln["empty_name_count"],
            "empty_name_ratio": pcln["empty_name_ratio"],
            "total_files": pcln["nfiles"],
            "text_start": pcln["text_start"],
            "version_clues": pcln["version_clues"],
            "obf_name_samples": pcln["obf_name_samples"],
            "filter_used": filter_desc,
            "matched_count": len(matched_funcs),
            "matched_functions": matched_funcs,
        }
        if args.tail_funcs > 0:
            g_out["tail_functions"] = pcln["functions"][-args.tail_funcs :]
        if args.files:
            file_tokens = [t.rstrip(".") for t in (args.prefix + args.filter)]
            if file_tokens:
                matched_files = [
                    fp for fp in pcln["files"] if any(token in fp for token in file_tokens)
                ]
            else:
                matched_files = [
                    fp for fp in pcln["files"] if "/src/" not in fp or "/work/" in fp
                ][:50]
            g_out["matched_files"] = matched_files
        result["gopclntab"] = g_out
    elif pcln_error:
        result["gopclntab_error"] = pcln_error

    if args.read_str:
        slices_out: list[dict[str, Any]] = []
        for spec in args.read_str:
            if ":" not in spec:
                slices_out.append({"spec": spec, "error": "格式应为 <hex_vaddr>:<len>"})
                continue
            addr_s, len_s = spec.split(":", 1)
            vaddr = int(addr_s, 0)
            length = int(len_s, 0)
            mapped = vaddr_to_file_offset(sections, vaddr, length)
            if mapped is None:
                slices_out.append({"vaddr": hex(vaddr), "len": length, "error": "地址或长度超出已映射文件区段"})
                continue
            sec_name, file_off = mapped
            raw = data[file_off : file_off + length]
            slices_out.append(
                {
                    "vaddr": hex(vaddr),
                    "len": length,
                    "section": sec_name,
                    "file_offset": hex(file_off),
                    "text": raw.decode("utf-8", errors="replace"),
                    "hex": raw.hex(),
                }
            )
        result["string_slices"] = slices_out

    if args.as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    # 人类可读输出（首屏突出第 1 步「混淆与保护判定结论」）
    print(f"目标文件 : {result['path']}")
    print(f"架构/入口: {result['arch']} | entry={result['entry']} | 大小={result['size_bytes']} bytes")
    print(f"SHA-256  : {result['sha256']}")

    obf = result["obfuscation_assessment"]
    print("\n================ [第一步：混淆与保护判定结论] ================")
    print(f"判定结论 : {obf['verdict']}")
    print(
        f"状态标记 : 加壳={'是' if obf['is_packed'] else '否'} | "
        f"去符号(-s -w)={'是' if obf['is_stripped'] else '否'} | "
        f"混淆={'是' if obf['is_obfuscated'] else '否'} | "
        f"整文件熵={obf['whole_file_entropy']}"
    )
    if obf["detected_mechanisms"]:
        print("识别机制 :")
        for m in obf["detected_mechanisms"]:
            print(f"  - {m}")
    print("直接证据 :")
    for ev in obf["evidence"]:
        print(f"  * {ev}")
    print(f"建议路由 : {obf['next_step_route']}")
    print("==============================================================")

    print("\n[核心区段]")
    for name, info in key_sections.items():
        print(f"  {name:<15} vaddr={info['vaddr']:<12} offset={info['offset']:<12} size={info['size']}")

    if "gopclntab" in result:
        g = result["gopclntab"]
        print(
            f"\n[.gopclntab] {g['generation']} ({g['magic']}) | 函数总数={g['total_functions']} | "
            f"空名={g['empty_name_count']} ({g['empty_name_ratio']*100:.1f}%) | "
            f"源文件数={g['total_files']} | textStart={g['text_start']}"
        )
        if g["version_clues"]:
            print("[Go 版本线索（源自残余 runtime 文件名）]")
            for clue in g["version_clues"]:
                print(f"  - {clue}")
        print(f"[匹配函数] 过滤条件={g['filter_used']} (命中 {g['matched_count']} 项)")
        for fn in g["matched_functions"]:
            print(f"  {fn['start']} .. {fn['end']} ({fn['size']:>5} B)  {fn['name'] or '<empty>'}")
        if "tail_functions" in g:
            print(f"\n[.text 末尾 {len(g['tail_functions'])} 个函数（混淆下常含 main 包候选）]")
            for fn in g["tail_functions"]:
                print(f"  {fn['start']} .. {fn['end']} ({fn['size']:>5} B)  {fn['name'] or '<empty>'}")
        if "matched_files" in g:
            print(f"\n[候选源码路径] ({len(g['matched_files'])} 项)")
            for fp in g["matched_files"]:
                print(f"  {fp}")
    elif "gopclntab_error" in result:
        print(f"\n[.gopclntab 警告] {result['gopclntab_error']}")

    if "string_slices" in result:
        print("\n[精确字符串切片]")
        for item in result["string_slices"]:
            if "error" in item:
                print(f"  {item}")
            else:
                print(
                    f"  {item['vaddr']} (+{item['len']}B @ {item['section']}:{item['file_offset']}) => "
                    f"{item['text']!r}"
                )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
