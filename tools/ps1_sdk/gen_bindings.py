#!/usr/bin/env python3
"""Generate C and Lua address bindings from tools/ps1_sdk/symbols.json.

Usage:
  py tools/ps1_sdk/gen_bindings.py          # write generated headers/Lua
  py tools/ps1_sdk/gen_bindings.py --check  # exit non-zero if out of sync
"""
import argparse, json, os, sys

SDK_DIR = os.path.dirname(os.path.abspath(__file__))
SYM_PATH = os.path.join(SDK_DIR, 'symbols.json')
OUT_C = os.path.join(SDK_DIR, 'include', 'puyo2_ps1_addrs.h')
OUT_LUA = os.path.join(SDK_DIR, 'lua', 'ps1_syms.lua')


def load_symbols():
    with open(SYM_PATH, 'r', encoding='utf-8') as f:
        return json.load(f)


def _u32(val):
    return int(val, 16) if isinstance(val, str) else int(val)


def render_c(syms):
    lines = [
        '/* AUTO-GENERATED from tools/ps1_sdk/symbols.json by gen_bindings.py - DO NOT EDIT. */',
        '#ifndef PUYO2_PS1_ADDRS_H',
        '#define PUYO2_PS1_ADDRS_H',
        '',
        '/* Memory-map metadata */',
    ]
    for k, v in syms['meta'].items():
        if isinstance(v, str) and v.startswith('0x'):
            lines.append(f'#define PS1_{k.upper():24s} 0x{_u32(v):08X}u')
        elif isinstance(v, int):
            lines.append(f'#define PS1_{k.upper():24s} {v}u')
    lines.append('')
    lines.append('/* Verified SLPS_005.30 function addresses */')
    for k, info in syms['functions'].items():
        lines.append(f'#define PS1_FN_{k.upper():21s} 0x{_u32(info["addr"]):08X}u')
    lines.append('')
    lines.append('/* Verified SLPS_005.30 RAM addresses (KSEG0 0x80xxxxxx) */')
    for k, info in syms['ram'].items():
        lines.append(f'#define PS1_ADDR_{k.upper():19s} 0x{_u32(info["addr"]):08X}u')
    lines.append('')
    lines.append('/* Main game state IDs (PS1_ADDR_GAME_STATE) */')
    for k, v in syms['states'].items():
        lines.append(f'#define PS1_STATE_{k.upper():18s} 0x{_u32(v):04X}u')
    lines.append('')
    lines.append('#endif /* PUYO2_PS1_ADDRS_H */')
    lines.append('')
    return '\n'.join(lines)


def render_lua(syms):
    lines = [
        '-- AUTO-GENERATED from tools/ps1_sdk/symbols.json by gen_bindings.py - DO NOT EDIT.',
        'local S = {}',
        '',
        '-- Full KSEG0 MIPS addresses (for PC/pointer comparisons)',
        'S.FN = {',
    ]
    for k, info in syms['functions'].items():
        lines.append(f'  {k.upper()} = 0x{_u32(info["addr"]):08X},')
    lines.append('}')
    lines.append('')
    lines.append('-- Physical RAM offsets (addr & 0x1FFFFF, ready for BizHawk memory.read_*(off, "System Bus"))')
    lines.append('S.PHYS = {')
    for k, info in syms['ram'].items():
        a = _u32(info['addr'])
        if 0x80000000 <= a < 0x80200000:
            lines.append(f'  {k.upper()} = 0x{a & 0x1FFFFF:06X},')
    lines.append('}')
    lines.append('')
    lines.append('-- Full KSEG0 RAM addresses (for PCSX-Redux / pointer bounds checks)')
    lines.append('S.RAM = {')
    for k, info in syms['ram'].items():
        lines.append(f'  {k.upper()} = 0x{_u32(info["addr"]):08X},')
    lines.append('}')
    lines.append('')
    lines.append('-- Main game states (S.PHYS.GAME_STATE)')
    lines.append('S.STATE = {')
    for k, v in syms['states'].items():
        lines.append(f'  {k.upper()} = 0x{_u32(v):04X},')
    lines.append('}')
    lines.append('')
    lines.append('return S')
    lines.append('')
    return '\n'.join(lines)


def sync(check_only=False):
    syms = load_symbols()
    targets = [(OUT_C, render_c(syms)), (OUT_LUA, render_lua(syms))]
    stale = []
    for path, content in targets:
        if check_only:
            cur = open(path, 'r', encoding='utf-8').read() if os.path.exists(path) else None
            if cur != content:
                stale.append(path)
        else:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w', encoding='utf-8', newline='\n') as f:
                f.write(content)
    if check_only and stale:
        sys.stderr.write('Generated PS1 SDK bindings out of sync (run gen_bindings.py):\n')
        for p in stale:
            sys.stderr.write(f'  {p}\n')
        return 1
    return 0


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true', help='Verify generated files match symbols.json')
    args = ap.parse_args()
    raise SystemExit(sync(check_only=args.check))
