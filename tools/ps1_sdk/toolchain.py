"""tools/ps1_sdk/toolchain.py - Deterministic little-endian MIPS-I R3000A GCC/binutils + host test runner.

Auto-detects native mipsel-none-elf-* or mipsel-linux-gnu-* on PATH first, otherwise falls back
to WSL Docker image ps1-mips-sdk:24.04 (auto-built from tools/ps1_sdk/Dockerfile if absent).
Enforces:
  - ELF32 little-endian EM_MIPS, EF_MIPS_ARCH_1 (MIPS-I only), zero EF_MIPS_PIC
  - Zero MIPS-II+ / MIPS32 / FPU opcodes
  - Zero undefined symbols (zero -lgcc leakage)
  - .text.hot <= 4096 B (100% R3000A 4 KB I-cache residency)
  - .scratch  <= 1024 B (1 KB zero-wait-state Scratchpad fit)
  - 4-byte binary/BSS alignment, Main RAM cap, and entry-table symbol matching.
"""
import json, os, re, shlex, shutil, struct, subprocess, sys, tempfile

SDK_DIR = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.dirname(SDK_DIR)
INC_DIR = os.path.join(SDK_DIR, 'include')
DEFAULT_LD = os.path.join(SDK_DIR, 'memmap.ld')
DOCKER_IMAGE = os.environ.get('PS1_MIPS_IMAGE', 'ps1-mips-sdk:24.04')

MIPS_CFLAGS = [
    '-march=r3000', '-mtune=r3000', '-EL', '-msoft-float',
    '-mno-abicalls', '-fno-pic', '-fno-pie', '-G', '0',
    '-O2', '-ffreestanding', '-nostdlib', '-fno-builtin',
    '-fno-stack-protector', '-fno-asynchronous-unwind-tables',
    '-Wall', '-Wextra', '-Werror',
]

# Instructions illegal on PlayStation 1 MIPS-I R3000A (MIPS-II+, MIPS32, MIPS64, FPU/CP1)
ILLEGAL_R3000_MNEMONICS = frozenset({
    'll', 'sc', 'sync', 'lld', 'scd',
    'beql', 'bnel', 'blezl', 'bgtzl', 'bltzl', 'bgezl', 'bltzall', 'bgezall', 'bc1tl', 'bc1fl',
    'movn', 'movz', 'mul', 'madd', 'maddu', 'msub', 'msubu', 'clz', 'clo',
    'ext', 'ins', 'seb', 'seh', 'wsbh', 'rotr', 'rotrv', 'rdhwr', 'synci',
    'teq', 'tne', 'tlt', 'tltu', 'tge', 'tgeu', 'teqi', 'tnei', 'tlti', 'tltiu', 'tgei', 'tgeiu',
    'ld', 'sd', 'dadd', 'daddu', 'daddi', 'daddiu', 'dsub', 'dsubu', 'dmult', 'ddiv',
    'lwc1', 'swc1', 'ldc1', 'sdc1', 'mtc1', 'mfc1', 'ctc1', 'cfc1',
    'add.s', 'sub.s', 'mul.s', 'div.s', 'sqrt.s', 'abs.s', 'mov.s', 'neg.s',
    'add.d', 'sub.d', 'mul.d', 'div.d', 'cvt.s.w', 'cvt.d.w', 'trunc.w.s', 'trunc.w.d',
})

_INSN_RE = re.compile(r'^\s*[0-9a-f]+:\s+[0-9a-f]{8}\s+([a-z][a-z0-9.]*)', re.I)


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


def native_mips_prefix():
    for pref in ('mipsel-none-elf-', 'mipsel-linux-gnu-'):
        if shutil.which(f'{pref}gcc') is not None:
            return pref
    return None


def _docker_prefix():
    return ['wsl', '-e', 'docker'] if os.name == 'nt' else ['docker']


def _host_path(p):
    return wsl_path(p) if os.name == 'nt' else os.path.abspath(p)


def _ensure_docker_image():
    chk = subprocess.run([*_docker_prefix(), 'image', 'inspect', DOCKER_IMAGE],
                         capture_output=True, text=True)
    if chk.returncode != 0:
        print(f'Building {DOCKER_IMAGE} from {SDK_DIR}/Dockerfile...')
        _run([*_docker_prefix(), 'build', '-t', DOCKER_IMAGE, _host_path(SDK_DIR)])


def check_elf_is_r3000(elf_bytes):
    """Verify little-endian ELF32 MIPS-I non-PIC header (rejects MIPS-II/III/32 and PIC)."""
    if len(elf_bytes) < 52 or elf_bytes[:6] != b'\x7fELF\x01\x01':
        raise ValueError('Not a little-endian ELF32 binary')
    e_machine = struct.unpack_from('<H', elf_bytes, 18)[0]
    e_flags = struct.unpack_from('<I', elf_bytes, 36)[0]
    if e_machine != 8:  # EM_MIPS
        raise ValueError(f'Unexpected ELF e_machine={e_machine} (expected EM_MIPS=8)')
    arch = e_flags & 0xF0000000
    if arch != 0x00000000:  # EF_MIPS_ARCH_1 = 0
        raise ValueError(f'Linked ELF promoted beyond MIPS-I R3000A: e_flags={e_flags:#010x}')
    if e_flags & 0x00000002:  # EF_MIPS_PIC
        raise ValueError(f'Linked ELF has EF_MIPS_PIC set: e_flags={e_flags:#010x}')
    return e_flags


def check_no_illegal_r3000_opcodes(disasm_text):
    """Return list of disassembly lines containing any MIPS-II+/MIPS32/FPU instruction."""
    bad = []
    for ln in disasm_text.splitlines():
        m = _INSN_RE.match(ln)
        if m and m.group(1).lower() in ILLEGAL_R3000_MNEMONICS:
            bad.append(ln.strip())
    return bad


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
        f'tmp=$(mktemp /tmp/ps1_sdk_host_XXXXXX); trap \'rm -f "$tmp"\' EXIT; '
        f'cd {shlex.quote(wsl_path(src_dir))}; '
        f'gcc -O2 -DHOST_TEST -Wall -Wextra -Werror {inc_flags} {shlex.quote(src_name)} -o "$tmp"; '
        f'"$tmp"'
    )
    return _run(['wsl', '-e', 'bash', '-c', script]).stdout.strip()


def build_module(src_path, out_bin, out_meta, entries, load_addr, max_total_ram,
                 ld_script=None, max_hot_bytes=4096, max_scratch_bytes=1024):
    """Compile freestanding MIPS-I R3000A C module -> flat .bin + .json with full safety checks."""
    src_dir = os.path.dirname(os.path.abspath(src_path))
    src_name = os.path.basename(src_path)
    out_bin_abs = os.path.abspath(out_bin)
    out_meta_abs = os.path.abspath(out_meta)
    ld_path = os.path.abspath(ld_script or DEFAULT_LD)
    elf_path = os.path.join(src_dir, '_build_tmp.elf')
    tmp_bin = os.path.join(src_dir, '_build_tmp.bin')
    pref = native_mips_prefix()

    try:
        if pref:
            _run([f'{pref}gcc', *MIPS_CFLAGS, f'-I{INC_DIR}', f'-I{TOOLS_DIR}', '-T', ld_path, src_name, '-o', '_build_tmp.elf'], cwd=src_dir)
            _run([f'{pref}objcopy', '-O', 'binary', '-R', '.scratch', '_build_tmp.elf', '_build_tmp.bin'], cwd=src_dir)
            nm_out = _run([f'{pref}nm', '-n', '_build_tmp.elf'], cwd=src_dir).stdout
            und_out = _run([f'{pref}nm', '-u', '_build_tmp.elf'], cwd=src_dir).stdout
            dis_out = _run([f'{pref}objdump', '-d', '-M', 'no-aliases', '_build_tmp.elf'], cwd=src_dir).stdout
        else:
            _ensure_docker_image()
            try:
                in_sdk = os.path.commonpath([ld_path, SDK_DIR]) == SDK_DIR
            except ValueError:
                in_sdk = False
            if in_sdk:
                ld_cont = '/sdk/' + os.path.relpath(ld_path, SDK_DIR).replace('\\', '/')
                extra = []
            else:
                ld_cont = '/ld/' + os.path.basename(ld_path)
                extra = ['-v', f'{_host_path(os.path.dirname(ld_path))}:/ld:ro']
            cflags_s = ' '.join(MIPS_CFLAGS)
            script = (
                f'set -euo pipefail; '
                f'mipsel-linux-gnu-gcc {cflags_s} -I/sdk/include -I/tools -T {shlex.quote(ld_cont)} {shlex.quote(src_name)} -o _build_tmp.elf; '
                f'mipsel-linux-gnu-objcopy -O binary -R .scratch _build_tmp.elf _build_tmp.bin; '
                f'mipsel-linux-gnu-nm -n _build_tmp.elf; '
                f'echo "===UND==="; mipsel-linux-gnu-nm -u _build_tmp.elf; '
                f'echo "===DIS==="; mipsel-linux-gnu-objdump -d -M no-aliases _build_tmp.elf'
            )
            out = _run([
                *_docker_prefix(), 'run', '--rm',
                '-v', f'{_host_path(src_dir)}:/work',
                '-v', f'{_host_path(SDK_DIR)}:/sdk:ro',
                '-v', f'{_host_path(TOOLS_DIR)}:/tools:ro',
                *extra,
                '-w', '/work',
                DOCKER_IMAGE, 'bash', '-c', script,
            ]).stdout
            nm_out, _, rest = out.partition('===UND===\n')
            und_out, _, dis_out = rest.partition('===DIS===\n')

        with open(elf_path, 'rb') as ef:
            check_elf_is_r3000(ef.read(52))
        with open(tmp_bin, 'rb') as bf:
            blob = bf.read()
    finally:
        for p in (elf_path, tmp_bin):
            if os.path.exists(p):
                os.remove(p)

    und = [ln.strip() for ln in und_out.splitlines() if ln.strip()]
    if und:
        raise SystemExit(f'Undefined symbols in MIPS-I link: {und}')

    bad_ops = check_no_illegal_r3000_opcodes(dis_out)
    if bad_ops:
        raise SystemExit('Non-R3000A opcodes found in PS1 build:\n  ' + '\n  '.join(bad_ops[:10]))

    syms = {}
    for ln in nm_out.splitlines():
        parts = ln.split()
        if len(parts) == 3:
            syms[parts[2]] = int(parts[0], 16)

    def sym(name):
        return syms[name]

    bss_start = sym('_bot_bss_start')
    bss_end = sym('_bot_bss_end')
    bss_size = bss_end - bss_start
    total_ram = bss_end - load_addr
    hot_size = sym('_bot_hot_end') - sym('_bot_hot_start') if '_bot_hot_start' in syms else 0
    scratch_size = sym('_bot_scratch_end') - sym('_bot_scratch_start') if '_bot_scratch_start' in syms else 0

    if len(blob) == 0 or len(blob) % 4 != 0:
        raise SystemExit(f'{out_bin_abs} length must be non-empty 4-byte multiple, got {len(blob)}')
    if bss_start % 4 != 0 or bss_size == 0 or bss_size % 4 != 0:
        raise SystemExit(f'BSS must be non-empty 4-byte aligned, got start={bss_start:#x} size={bss_size}')
    if total_ram > max_total_ram:
        raise SystemExit(f'Main RAM overflow: {total_ram} > {max_total_ram}')
    if hot_size > max_hot_bytes:
        raise SystemExit(f'.text.hot ({hot_size} B) exceeds R3000A 4 KB I-cache budget ({max_hot_bytes} B)')
    if scratch_size > max_scratch_bytes:
        raise SystemExit(f'.scratch ({scratch_size} B) exceeds PS1 1 KB Scratchpad ({max_scratch_bytes} B)')

    unpacked = struct.unpack_from(f'<{len(entries)}I', blob, 0)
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
        'hot_size': hot_size,
        'scratch_size': scratch_size,
        'entries': ent_map,
    }
    os.makedirs(os.path.dirname(out_meta_abs), exist_ok=True)
    with open(out_meta_abs, 'w', encoding='utf-8') as f:
        json.dump(meta, f, indent=2)
    return meta
