"""tools/ps1_sdk/hooks.py - Shared MIPS-I R3000A hook assembler wrapper & jal/j xref checker.

Wraps tools/ps1_mips.py (Asm, hi, lo) and adds strict hook-site verification for SLPS_005.30.
100% pure Python stdlib.
"""
import os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.dirname(HERE)
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import ps1_mips

Asm = ps1_mips.Asm
hi = ps1_mips.hi
lo = ps1_mips.lo

EXE_RAM_OFF = 0x8001F800


def enc_j(target):
    return 0x08000000 | ((target >> 2) & 0x03FFFFFF)


def enc_jal(target):
    return 0x0C000000 | ((target >> 2) & 0x03FFFFFF)


def asm_bytes(a):
    return b''.join(struct.pack('<I', w) for w in a.words())


def find_jal_callers(exe_bytes, target_addr, ram_off=EXE_RAM_OFF):
    """Return list of KSEG0 PCs in exe_bytes containing `jal target_addr`."""
    want = enc_jal(target_addr)
    return [
        ram_off + off
        for off in range(0x800, len(exe_bytes) - 3, 4)
        if struct.unpack_from('<I', exe_bytes, off)[0] == want
    ]


def verify_word_hook(exe_bytes, ram_addr, expected_word, ram_off=EXE_RAM_OFF):
    """Verify the original 32-bit MIPS instruction at ram_addr matches expected_word."""
    off = ram_addr - ram_off
    if off < 0x800 or off + 4 > len(exe_bytes) or (off & 3):
        raise ValueError(f'Hook address {ram_addr:#x} out of range or unaligned')
    cur = struct.unpack_from('<I', exe_bytes, off)[0]
    if cur != expected_word:
        raise ValueError(f'SLPS_005.30 word at {ram_addr:#x}: expected {expected_word:#010x}, got {cur:#010x}')
    return off


def patch_jal(exe_buf, ram_addr, expected_word, new_target, ram_off=EXE_RAM_OFF):
    """Verify original instruction at ram_addr, then overwrite with `jal new_target`."""
    off = verify_word_hook(exe_buf, ram_addr, expected_word, ram_off)
    struct.pack_into('<I', exe_buf, off, enc_jal(new_target))
    return off
