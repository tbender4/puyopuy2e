"""tools/saturn_sdk/toolchain.py - Deterministic big-endian SH-2 GCC/binutils + host test runner.

Uses native sh2eb-elf-* on PATH when available, otherwise WSL Docker ubuntu:24.04 + /opt/janus.
Zero shell=True on native paths; enforces zero undefined symbols, SH-2 ELF ISA flag (EF_SH1/EF_SH2),
zero SH-4-only opcodes, 4-byte binary/BSS alignment, RAM cap, and entry-table symbol matching.
"""
import json, os, re, shlex, shutil, struct, subprocess, sys, tempfile

SDK_DIR = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.dirname(SDK_DIR)
INC_DIR = os.path.join(SDK_DIR, 'include')
DEFAULT_LD = os.path.join(SDK_DIR, 'memmap.ld')
JANUS_DIR = os.environ.get('SATURN_JANUS_DIR', '/opt/janus')
JANUS_BIN = os.environ.get('SATURN_SH2_BIN', f'{JANUS_DIR}/janus-0.1.0-linux-x64/bin')

SH2_CFLAGS = [
    '-m2', '-mb', '-Os', '-ffreestanding', '-nostdlib', '-fno-builtin',
    '-fno-pic', '-fno-pie', '-fno-stack-protector', '-fno-asynchronous-unwind-tables',
    '-Wall', '-Wextra', '-Werror',
]

# Instructions valid on SH-3/SH-4 but illegal on Sega Saturn SH-2 (7604)
SH4_ONLY_MNEMONICS = frozenset({
    'fmov', 'fmov.s', 'fadd', 'fsub', 'fmul', 'fdiv', 'fsqrt', 'fneg', 'fabs',
    'fcmp/eq', 'fcmp/gt', 'fsts', 'flds', 'fldi0', 'fldi1', 'float', 'ftrc',
    'fmac', 'fipr', 'ftrv', 'fcnvsd', 'fcnvds', 'fsca', 'fsrra', 'frchg', 'fschg',
    'ocbi', 'ocbp', 'ocbwb', 'pref', 'movca.l', 'shad', 'shld', 'ldtlb',
})

_INSN_RE = re.compile(r'^\s*[0-9a-f]+:\s+[0-9a-f]{2}\s+[0-9a-f]{2}\s+([a-z][a-z0-9./]*)', re.I)


def wsl_path(win_path):
    p = os.path.abspath(win_path).replace('\\', '/')
    if len(p) >= 2 and p[1] == ':':
        return f'/mnt/{p[0].lower()}{p[2:]}'
    return p


def _run(argv, cwd=None):
    r = subprocess.run(argv, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stdout + r.stderr)
        raise SystemExit(r.returncode)
    return r


def has_native_sh2():
    return shutil.which('sh2eb-elf-gcc') is not None


def run_sh2_tool(tool, args, work_dir):
    """Run a sh2eb-elf-* tool (e.g. 'gcc', 'objdump', 'nm', 'objcopy') with list args."""
    if has_native_sh2():
        return _run([f'sh2eb-elf-{tool}', *args], cwd=work_dir)
    return _run([
        'wsl', '-e', 'docker', 'run', '--rm',
        '-v', f'{JANUS_DIR}:{JANUS_DIR}:ro',
        '-v', f'{wsl_path(work_dir)}:/work',
        '-v', f'{wsl_path(SDK_DIR)}:/sdk:ro',
        '-w', '/work',
        'ubuntu:24.04',
        f'{JANUS_BIN}/sh2eb-elf-{tool}', *args,
    ])


def check_elf_is_sh2(elf_bytes):
    """Verify big-endian ELF32 SuperH header has ISA flag EF_SH1 (1) or EF_SH2 (2), rejecting SH-3/SH-4."""
    if len(elf_bytes) < 52 or elf_bytes[:6] != b'\x7fELF\x01\x02':
        raise ValueError('Not a big-endian ELF32 binary')
    e_machine = struct.unpack_from('>H', elf_bytes, 18)[0]
    e_flags = struct.unpack_from('>I', elf_bytes, 36)[0]
    if e_machine != 42:  # EM_SH
        raise ValueError(f'Unexpected ELF e_machine={e_machine} (expected EM_SH=42)')
    isa = e_flags & 0x1F
    if isa not in (1, 2):  # EF_SH1=1, EF_SH2=2
        raise ValueError(f'Linked ELF promoted beyond SH-2: e_flags={e_flags:#x} (isa={isa})')
    return isa


def check_no_sh4_opcodes(disasm_text):
    """Return list of lines containing any SH-3/SH-4-only instruction mnemonic."""
    bad = []
    for ln in disasm_text.splitlines():
        m = _INSN_RE.match(ln)
        if m and m.group(1).lower() in SH4_ONLY_MNEMONICS:
            bad.append(ln.strip())
    return bad


def disasm_bytes(data, base_addr, start_addr=None, end_addr=None):
    """Disassemble big-endian SH-2 raw bytes via sh2eb-elf-objdump."""
    with tempfile.TemporaryDirectory() as td:
        bin_p = os.path.join(td, 'blob.bin')
        with open(bin_p, 'wb') as f:
            f.write(data)
        args = ['-D', '-b', 'binary', '-m', 'sh2', '-EB', f'--adjust-vma={base_addr:#x}']
        if start_addr is not None:
            args.append(f'--start-address={start_addr:#x}')
        if end_addr is not None:
            args.append(f'--stop-address={end_addr:#x}')
        args.append('blob.bin')
        return run_sh2_tool('objdump', args, td).stdout


def run_host_tests(src_path, extra_includes=()):
    """Compile src_path natively with -DHOST_TEST and execute self-tests."""
    src_dir = os.path.dirname(os.path.abspath(src_path))
    src_name = os.path.basename(src_path)
    incs = [INC_DIR, TOOLS_DIR, *extra_includes]
    if shutil.which('gcc') and os.name != 'nt':
        with tempfile.TemporaryDirectory() as td:
            exe = os.path.join(td, 'host_test')
            _run(['gcc', '-O2', '-DHOST_TEST', '-Wall', '-Wextra', '-Werror',
                  *[f'-I{p}' for p in incs], src_path, '-o', exe], cwd=src_dir)
            return _run([exe], cwd=src_dir).stdout.strip()
    if not shutil.which('wsl'):
        raise SystemExit('Host C compiler not found: install gcc (Linux/macOS) or WSL gcc (Windows)')
    inc_flags = ' '.join(f'-I{shlex.quote(wsl_path(p))}' for p in incs)
    script = (
        f'set -euo pipefail; '
        f'tmp=$(mktemp /tmp/sat_sdk_host_XXXXXX); trap \'rm -f "$tmp"\' EXIT; '
        f'cd {shlex.quote(wsl_path(src_dir))}; '
        f'gcc -O2 -DHOST_TEST -Wall -Wextra -Werror {inc_flags} {shlex.quote(src_name)} -o "$tmp"; '
        f'"$tmp"'
    )
    # wsl -e: exec bash directly (plain `wsl bash -c` re-expands $vars in WSL's login shell first)
    return _run(['wsl', '-e', 'bash', '-c', script]).stdout.strip()


def build_module(src_path, out_bin, out_meta, entries, load_addr=0x060D8030, max_total_ram=0x6FD0, ld_script=None):
    """Compile a freestanding SH-2 C module -> flat .bin + .json metadata with full safety verification."""
    src_dir = os.path.dirname(os.path.abspath(src_path))
    src_name = os.path.basename(src_path)
    out_bin_abs = os.path.abspath(out_bin)
    out_meta_abs = os.path.abspath(out_meta)
    ld_path = os.path.abspath(ld_script or DEFAULT_LD)
    elf_path = os.path.join(src_dir, '_build_tmp.elf')
    tmp_bin = os.path.join(src_dir, '_build_tmp.bin')

    try:
        if has_native_sh2():
            _run(['sh2eb-elf-gcc', *SH2_CFLAGS, f'-I{INC_DIR}', f'-I{TOOLS_DIR}', '-T', ld_path, src_name, '-lgcc', '-o', '_build_tmp.elf'], cwd=src_dir)
            _run(['sh2eb-elf-objcopy', '-O', 'binary', '_build_tmp.elf', '_build_tmp.bin'], cwd=src_dir)
            nm_out = _run(['sh2eb-elf-nm', '-n', '_build_tmp.elf'], cwd=src_dir).stdout
            und_out = _run(['sh2eb-elf-nm', '-u', '_build_tmp.elf'], cwd=src_dir).stdout
            dis_out = _run(['sh2eb-elf-objdump', '-d', '_build_tmp.elf'], cwd=src_dir).stdout
        else:
            try:
                in_sdk = os.path.commonpath([ld_path, SDK_DIR]) == SDK_DIR
            except ValueError:
                in_sdk = False
            if in_sdk:
                ld_cont = '/sdk/' + os.path.relpath(ld_path, SDK_DIR).replace('\\', '/')
                extra = []
            else:
                ld_cont = '/ld/' + os.path.basename(ld_path)
                extra = ['-v', f'{wsl_path(os.path.dirname(ld_path))}:/ld:ro']
            cflags_s = ' '.join(SH2_CFLAGS)
            script = (
                f'set -euo pipefail; '
                f'{JANUS_BIN}/sh2eb-elf-gcc {cflags_s} -I/sdk/include -I/tools -T {shlex.quote(ld_cont)} {shlex.quote(src_name)} -lgcc -o _build_tmp.elf; '
                f'{JANUS_BIN}/sh2eb-elf-objcopy -O binary _build_tmp.elf _build_tmp.bin; '
                f'{JANUS_BIN}/sh2eb-elf-nm -n _build_tmp.elf; '
                f'echo "===UND==="; {JANUS_BIN}/sh2eb-elf-nm -u _build_tmp.elf; '
                f'echo "===DIS==="; {JANUS_BIN}/sh2eb-elf-objdump -d _build_tmp.elf'
            )
            out = _run([
                'wsl', '-e', 'docker', 'run', '--rm',
                '-v', f'{JANUS_DIR}:{JANUS_DIR}:ro',
                '-v', f'{wsl_path(src_dir)}:/work',
                '-v', f'{wsl_path(SDK_DIR)}:/sdk:ro',
                '-v', f'{wsl_path(TOOLS_DIR)}:/tools:ro',
                *extra,
                '-w', '/work',
                'ubuntu:24.04', 'bash', '-c', script,
            ]).stdout
            nm_out, _, rest = out.partition('===UND===\n')
            und_out, _, dis_out = rest.partition('===DIS===\n')

        with open(elf_path, 'rb') as ef:
            check_elf_is_sh2(ef.read(52))

        with open(tmp_bin, 'rb') as bf:
            blob = bf.read()
    finally:
        for p in (elf_path, tmp_bin):
            if os.path.exists(p):
                os.remove(p)

    und = [ln.strip() for ln in und_out.splitlines() if ln.strip()]
    if und:
        raise SystemExit(f'Undefined symbols in SH-2 link: {und}')

    sh4_bad = check_no_sh4_opcodes(dis_out)
    if sh4_bad:
        raise SystemExit('SH-4-only opcodes found in SH-2 build:\n  ' + '\n  '.join(sh4_bad[:10]))

    syms = {}
    for ln in nm_out.splitlines():
        parts = ln.split()
        if len(parts) == 3:
            syms[parts[2]] = int(parts[0], 16)

    def sym(name):
        return syms[name] if name in syms else syms['_' + name]

    bss_start = sym('_bot_bss_start')
    bss_end = sym('_bot_bss_end')
    bss_size = bss_end - bss_start
    total_ram = bss_end - load_addr
    if len(blob) == 0 or len(blob) % 4 != 0:
        raise SystemExit(f'{out_bin_abs} length must be non-empty 4-byte multiple, got {len(blob)}')
    if bss_start % 4 != 0 or bss_size == 0 or bss_size % 4 != 0:
        raise SystemExit(f'BSS must be non-empty 4-byte aligned, got start={bss_start:#x} size={bss_size}')
    if total_ram > max_total_ram:
        raise SystemExit(f'RAM overflow: {total_ram} > {max_total_ram}')

    unpacked = struct.unpack_from(f'>{len(entries)}I', blob, 0)
    ent_map = {}
    for idx, name in enumerate(entries):
        expected = sym(name)
        assert unpacked[idx] == expected, f'entry[{idx}] ({name}) mismatch: {unpacked[idx]:#x} != {expected:#x}'
        ent_map[name] = unpacked[idx]

    os.makedirs(os.path.dirname(out_bin_abs), exist_ok=True)
    with open(out_bin_abs, 'wb') as f:
        f.write(blob)

    meta = {
        'load_addr': load_addr,
        'bin_size': len(blob),
        'bss_start': bss_start,
        'bss_size': bss_size,
        'total_ram': total_ram,
        'entries': ent_map,
    }
    os.makedirs(os.path.dirname(out_meta_abs), exist_ok=True)
    with open(out_meta_abs, 'w', encoding='utf-8') as f:
        json.dump(meta, f, indent=2)
    return meta
