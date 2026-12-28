#!/usr/bin/env python3
"""Inspect the provided Go 1.22 linux/amd64 ELF without executing it."""
from pathlib import Path
import hashlib
import json
import re
import shutil
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BINARY = ROOT / 'samples/hello-cli_v0.1.2_linux_amd64'
OUTPUT = ROOT / 'analysis'
EXPECTED_SHA256 = 'ba291161bc35882bf4c9adec9c6ef64fef96f2d16148e987217e779f93097f0d'


def inspect():
    data = BINARY.read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    if actual != EXPECTED_SHA256:
        raise ValueError('Sample checksum differs from the v0.1.2 release')
    if data[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<H', data, 18)[0] != 62:
        raise ValueError('Expected a little-endian ELF64 x86-64 binary')

    section_offset = struct.unpack_from('<Q', data, 40)[0]
    section_size, section_count, names_index = struct.unpack_from('<HHH', data, 58)
    headers = [struct.unpack_from('<IIQQQQIIQQ', data, section_offset+i*section_size)
               for i in range(section_count)]
    name_header = headers[names_index]
    names = data[name_header[4]:name_header[4]+name_header[5]]
    sections = {}
    for header in headers:
        name = names[header[0]:names.index(b'\0', header[0])].decode()
        sections[name] = {'address': header[3], 'offset': header[4], 'size': header[5]}

    p = sections['.gopclntab']['offset']
    if data[p:p+4] != b'\xf1\xff\xff\xff' or data[p+7] != 8:
        raise ValueError('Unsupported Go pclntab layout')
    count, files, text, func_names, _, _, _, funcs = struct.unpack_from('<8Q', data, p+8)
    functions = []
    for i in range(count):
        entry, info = struct.unpack_from('<II', data, p+funcs+i*8)
        next_entry = struct.unpack_from('<I', data, p+funcs+(i+1)*8)[0]
        name_offset = struct.unpack_from('<i', data, p+funcs+info+4)[0]
        start = p+func_names+name_offset
        name = data[start:data.index(b'\0', start)].decode()
        functions.append({'name': name, 'start': text+entry, 'end': text+next_entry})

    build = sections['.go.buildinfo']['offset']
    if data[build:build+14] != b'\xff Go buildinf:' or not data[build+15] & 2:
        raise ValueError('Expected inline Go build information')
    position = build+32

    def inline_string():
        nonlocal position
        length, shift = 0, 0
        while True:
            byte = data[position]
            position += 1
            length |= (byte & 127) << shift
            if byte < 128:
                break
            shift += 7
        result = data[position:position+length]
        position += length
        return result

    version, module = inline_string(), inline_string()
    build_info = version.decode()+'\n'+module[16:-16].decode()
    dumper = shutil.which('llvm-objdump') or shutil.which('objdump')
    if not dumper:
        raise RuntimeError('Install LLVM or GNU objdump to generate disassembly')

    by_address = {f['start']: f['name'] for f in functions}
    app_functions = [f for f in functions if f['name'].startswith('main.')]
    OUTPUT.mkdir(exist_ok=True)
    for function in app_functions:
        result = subprocess.run([
            dumper, '-d', '-M', 'intel', '--no-show-raw-insn',
            f"--start-address={function['start']}", f"--stop-address={function['end']}",
            str(BINARY)], capture_output=True, text=True, check=True)
        lines = []
        for line in result.stdout.splitlines():
            if re.match(r'^\s*[0-9a-f]+:', line):
                line = re.sub(r' <[^>]+>', '', line)
            call = re.search(r'\bcallq?\s+(?:0x)?([0-9a-f]+)\b', line)
            if call and int(call.group(1), 16) in by_address:
                line += '  ; '+by_address[int(call.group(1), 16)]
            lines.append(line)
        (OUTPUT/(function['name']+'.asm')).write_text('\n'.join(lines)+'\n')

    (OUTPUT/'functions.json').write_text(json.dumps(functions, indent=2)+'\n')
    (OUTPUT/'sections.json').write_text(json.dumps(sections, indent=2)+'\n')
    (OUTPUT/'build-info.txt').write_text(build_info)
    report = {'sample': BINARY.name, 'size': len(data), 'sha256': actual,
              'format': 'ELF64 little-endian x86-64', 'go_version': version.decode(),
              'go_function_count': count, 'source_file_count': files,
              'application_functions': app_functions,
              'execution': 'Static analysis only; target not executed by this script'}
    (OUTPUT/'sample.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))
    print(build_info)


if __name__ == '__main__':
    inspect()
