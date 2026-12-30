#!/usr/bin/env python3
"""tools/ps1_sdk/psx.py - Deterministic PS1 Puyo Puyo Tsuu Ketteiban (SLPS-00530) RE & asset CLI.

Replaces throwaway scratchpad scripts for ISO inspection, R3000A disassembly with symbol and
paired lui+addiu/lw/sw annotation, jal/j/address xref tracing, string search, LZ archive &
SHOW.FLD inspection, SPU SFX lookup, and memory-map budgeting.

Usage:
  py tools/ps1_sdk/psx.py ls [--disc jp|en|diff]
  py tools/ps1_sdk/psx.py disasm <addr|sym> [bytes] [--disc jp|en]
  py tools/ps1_sdk/psx.py xrefs <addr|sym> [--disc jp|en]
  py tools/ps1_sdk/psx.py strings <query> [--file SLPS_005.30] [--disc jp|en]
  py tools/ps1_sdk/psx.py archive <GM/MENU.DAT|SHOW/SHOW.FLD|...> [--disc jp|en] [-v]
  py tools/ps1_sdk/psx.py audio table [--disc jp|en]
  py tools/ps1_sdk/psx.py memmap [--disc en|jp]
"""
import argparse, os, struct, sys

SDK_DIR = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.dirname(SDK_DIR)
ROOT = os.path.dirname(TOOLS_DIR)
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import json
import ps1_bot, ps1_build, ps1_iso, ps1_lz, ps1_screens, ps1_subs
from ps1_sdk import gen_bindings

JP_BIN = os.path.join(ROOT, 'ps1', 'Puyo Puyo Tsuu - Ketteiban (Japan) (Rev 1).bin')
EN_BIN = os.path.join(ROOT, 'dist', 'ps1', 'Puyo Puyo Tsuu - Definitive Edition (USA) (English) (Rev 1).bin')
RAM_OFF = 0x8001F800  # SLPS_005.30 file offset -> KSEG0 RAM
GP_VAL = 0x800B0ED4


def _disc_path(disc):
    if disc == 'jp':
        return JP_BIN
    if disc == 'en':
        return EN_BIN
    return disc


def _read_disc_file(disc, name='SLPS_005.30'):
    path = _disc_path(disc)
    with open(path, 'rb') as f:
        ents = ps1_iso.parse_iso(f)
        return ps1_iso.read_file(f, name, ents), ents


def _sym_maps():
    syms = gen_bindings.load_symbols()
    name_to_addr = {}
    addr_to_name = {}
    for group in ('functions', 'ram'):
        for k, info in syms[group].items():
            a = int(info['addr'], 16)
            name_to_addr[k.lower()] = a
            addr_to_name[a] = k
    for k, info in syms['hook_sites'].items():
        a = int(info['addr'], 16)
        name_to_addr[f'hook:{k}'.lower()] = a
        addr_to_name.setdefault(a, f'hook:{k}')
    return syms, name_to_addr, addr_to_name


def _resolve_addr(spec):
    _, n2a, _ = _sym_maps()
    key = spec.strip().lower()
    if key in n2a:
        return n2a[key]
    return int(spec, 0)


def cmd_ls(args):
    if args.disc == 'diff':
        with open(JP_BIN, 'rb') as fj:
            ej = ps1_iso.parse_iso(fj)
        with open(EN_BIN, 'rb') as fe:
            ee = ps1_iso.parse_iso(fe)
        print(f'{"FILE":24s} {"JP_LBA":>7s} {"EN_LBA":>7s} {"JP_SIZE":>9s} {"EN_SIZE":>9s} {"DELTA":>8s}')
        for k in sorted(set(ej) | set(ee)):
            j, e = ej.get(k), ee.get(k)
            if j and e and j['size'] == e['size'] and j['lba'] == e['lba']:
                continue
            jl, el = (j['lba'] if j else -1), (e['lba'] if e else -1)
            js, es = (j['size'] if j else 0), (e['size'] if e else 0)
            print(f'{k:24s} {jl:7d} {el:7d} {js:9d} {es:9d} {es - js:+8d}')
        return
    with open(_disc_path(args.disc), 'rb') as f:
        ents = ps1_iso.parse_iso(f)
    print(f'{"FILE":24s} {"LBA":>7s} {"SIZE":>10s} {"SECTORS":>8s}')
    for k, v in sorted(ents.items(), key=lambda kv: kv[1]['lba']):
        print(f'{k:24s} {v["lba"]:7d} {v["size"]:10d} {v["sectors"]:8d}')


def cmd_disasm(args):
    import capstone
    exe, _ = _read_disc_file(args.disc, 'SLPS_005.30')
    start = _resolve_addr(args.addr)
    off = start - RAM_OFF
    if off < 0x800 or off >= len(exe):
        raise SystemExit(f'Address {start:#010x} outside SLPS_005.30')
    _, _, a2n = _sym_maps()
    md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 | capstone.CS_MODE_LITTLE_ENDIAN)
    hi_reg = {}
    caller_saved = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 24, 25)
    for ins in md.disasm(exe[off:off + args.length], start):
        w = struct.unpack_from('<I', exe, ins.address - RAM_OFF)[0]
        op = w >> 26
        rs = (w >> 21) & 31
        rt = (w >> 16) & 31
        rd = (w >> 11) & 31
        fn = w & 0x3F
        imm_u = w & 0xFFFF
        imm_s = imm_u - 0x10000 if imm_u >= 0x8000 else imm_u
        note = ''
        if ins.address in a2n:
            print(f'<{a2n[ins.address]}>:')
        if op in (2, 3):  # j / jal
            tgt = (ins.address & 0xF0000000) | ((w & 0x3FFFFFF) << 2)
            lbl = a2n.get(tgt)
            if lbl:
                note = f' ; <{lbl}>'
            if op == 3:
                for r in caller_saved:
                    hi_reg.pop(r, None)
        elif op == 0x0F:  # lui
            hi_reg[rt] = imm_u << 16
        else:
            addr = None
            if rs == 28 and op in (0x09, 0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B):
                addr = (GP_VAL + imm_s) & 0xFFFFFFFF
            elif rs in hi_reg and op in (0x09, 0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B):
                addr = (hi_reg[rs] + imm_s) & 0xFFFFFFFF
            elif rs in hi_reg and op == 0x0D:  # ori
                addr = (hi_reg[rs] | imm_u) & 0xFFFFFFFF
            if addr is not None:
                lbl = a2n.get(addr)
                note = f' ; {addr:#010x}' + (f' <{lbl}>' if lbl else '')
            if op == 0:
                if fn == 0x09:  # jalr
                    for r in caller_saved:
                        hi_reg.pop(r, None)
                if fn != 0x08:  # non-jr R-type writes rd
                    hi_reg.pop(rd, None)
            elif op in (0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x20, 0x21, 0x23, 0x24, 0x25):
                hi_reg.pop(rt, None)
        print(f'  {ins.address:08x}: {w:08x}  {ins.mnemonic:8s} {ins.op_str:24s}{note}')


def cmd_xrefs(args):
    exe, _ = _read_disc_file(args.disc, 'SLPS_005.30')
    target = _resolve_addr(args.addr)
    _, _, a2n = _sym_maps()
    name = a2n.get(target, '')
    print(f'Xrefs to {target:#010x}' + (f' <{name}>' if name else '') + f' in {args.disc} SLPS_005.30:')
    j_word = 0x08000000 | ((target >> 2) & 0x3FFFFFF)
    jal_word = 0x0C000000 | ((target >> 2) & 0x3FFFFFF)
    hi_s = ((target + 0x8000) >> 16) & 0xFFFF
    lo_s = target & 0xFFFF
    hi_u = (target >> 16) & 0xFFFF
    gp_off = target - GP_VAL
    hits = 0
    for off in range(0x800, len(exe), 4):
        w = struct.unpack_from('<I', exe, off)[0]
        pc = RAM_OFF + off
        if w == jal_word:
            print(f'  {pc:#010x}: jal {target:#010x}')
            hits += 1
        elif w == j_word:
            print(f'  {pc:#010x}: j   {target:#010x}')
            hits += 1
        elif -0x8000 <= gp_off < 0x8000 and ((w >> 21) & 31) == 28 and (w & 0xFFFF) == (gp_off & 0xFFFF) and (w >> 26) in (0x09, 0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B):
            print(f'  {pc:#010x}: gp+{gp_off:#x}')
            hits += 1
        elif (w >> 26) == 0x0F and (w & 0xFFFF) in (hi_s, hi_u):
            rt = (w >> 16) & 31
            for k in range(1, 7):
                if off + 4 * k >= len(exe):
                    break
                w2 = struct.unpack_from('<I', exe, off + 4 * k)[0]
                op2, rs2, imm2 = w2 >> 26, (w2 >> 21) & 31, w2 & 0xFFFF
                if rs2 == rt and imm2 == lo_s:
                    if (w & 0xFFFF) == hi_s and op2 in (0x09, 0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B):
                        print(f'  {pc:#010x}: lui+op @ {pc + 4*k:#010x}')
                        hits += 1
                        break
                    if (w & 0xFFFF) == hi_u and op2 == 0x0D:
                        print(f'  {pc:#010x}: lui+ori @ {pc + 4*k:#010x}')
                        hits += 1
                        break
    if hits == 0:
        print('  (none)')


def cmd_strings(args):
    data, _ = _read_disc_file(args.disc, args.file)
    base = RAM_OFF if args.file.upper() == 'SLPS_005.30' else 0
    needle = args.query.encode('ascii', errors='ignore')
    if not needle:
        raise SystemExit('Query must contain ASCII characters')
    pos, hits = 0, 0
    while True:
        idx = data.find(needle, pos)
        if idx < 0:
            break
        s0 = idx
        while s0 > 0 and 0x20 <= data[s0 - 1] < 0x7F:
            s0 -= 1
        s1 = idx + len(needle)
        while s1 < len(data) and 0x20 <= data[s1] < 0x7F:
            s1 += 1
        txt = data[s0:s1].decode('ascii', errors='replace')
        print(f'  {base + s0:#010x} (off {s0:#07x}): {txt!r}')
        hits += 1
        pos = s1 + 1
    if hits == 0:
        print('  (no matches)')


def cmd_archive(args):
    data, _ = _read_disc_file(args.disc, args.name)
    key = args.name.upper()
    if key == 'SHOW/SHOW.FLD':
        ents = ps1_screens.show_unpack(data)
        used = 2048 + sum((len(e) + 2047) // 2048 * 2048 for e in ents)
        print(f'SHOW/SHOW.FLD ({args.disc}): file={len(data)} B, entries={len(ents)}, used={used} B, free_tail={len(data)-used} B')
        if args.verbose:
            for i, e in enumerate(ents):
                print(f'  entry[{i:3d}]: {len(e):7d} B')
    else:
        n = struct.unpack_from('<I', data, 0)[0]
        last_end = max(struct.unpack_from('<II', data, 8 + 8 * i)[0] + struct.unpack_from('<II', data, 8 + 8 * i)[1] for i in range(n))
        print(f'{key} ({args.disc}): file={len(data)} B, entries={n}, used={last_end} B, free_tail={len(data)-last_end} B')
        if args.verbose:
            for i in range(n):
                off, sz = struct.unpack_from('<II', data, 8 + 8 * i)
                raw = ps1_lz.entry(data, i)
                print(f'  entry[{i:2d}]: off={off:#07x} packed={sz:6d} B raw={len(raw):6d} B')


def cmd_audio(args):
    exe, _ = _read_disc_file(args.disc, 'SLPS_005.30')
    tbl = struct.unpack_from('<143h', exe, 0x80095E94 - RAM_OFF)
    print('PS1 SFX ID -> SPU sequence index (table 0x80095E94, non-empty):')
    for sid, idx in enumerate(tbl):
        if idx >= 0:
            print(f'  sfx 0x{sid:02x} ({sid:3d}) -> spu_seq {idx:2d}')


def cmd_memmap(args):
    syms = gen_bindings.load_symbols()
    print(f'=== PS1 Memory Map ({args.disc}) ===')
    for name, reg in syms['regions'].items():
        s, e = int(reg['start'], 16), int(reg['end'], 16)
        print(f'  {name:18s} {s:#010x}..{e:#010x} ({e - s:7d} B)  [{reg["owner"]}]')
    code_at, code, _ = ps1_subs.hooks()
    print(f'\n=== Dead Profile Slot (0x{ps1_build.TUT_AT:x}..0x{ps1_build.TUT_END:x}, {ps1_build.TUT_END - ps1_build.TUT_AT} B) ===')
    print(f'  ps1_subs code: 0x{code_at:x}..0x{code_at + len(code):x} ({len(code)} B), spare to TUT_END: {ps1_build.TUT_END - (code_at + len(code))} B')
    if os.path.isfile(ps1_bot.BOT_META):
        with open(ps1_bot.BOT_META, 'r', encoding='utf-8') as f:
            bm = json.load(f)
        stub_ram = ps1_bot.EXE_RAM_OFF + ps1_bot.STUB_FILE_START
        stubs, _ = ps1_bot.assemble_hooks(stub_ram, bm)
        slot_sz = ps1_bot.STUB_FILE_END - ps1_bot.STUB_FILE_START
        ram_used = (bm['bss_start'] + bm['bss_size']) - bm['load_addr']
        print('\n=== PS1 Bot Payload & Stub Budget ===')
        print(f'  puyo_bot.bin:  {bm["bin_size"]:5d} B  RAM+BSS={ram_used}/{ps1_bot.BOT_RAM_MAX} B  '
              f'.text.hot={bm["hot_size"]}/4096 B  .scratch={bm["scratch_size"]}/1024 B')
        print(f'  hook stubs:    {len(stubs):5d}/{slot_sz} B @ {stub_ram:#010x} (spare {slot_sz - len(stubs)} B)')
    exe, _ = _read_disc_file(args.disc, 'SLPS_005.30')
    print('\n=== Verified Hook Sites (SLPS_005.30) ===')
    for k, h in syms['hook_sites'].items():
        a = int(h['addr'], 16)
        exp = int(h['expected'], 16)
        cur = struct.unpack_from('<I', exe, a - RAM_OFF)[0]
        status = 'ORIG' if cur == exp else f'PATCHED ({cur:#010x})'
        print(f'  {k:18s} @ {a:#010x}: {status:22s}  {h["notes"]}')


def main():
    ap = argparse.ArgumentParser(description='PlayStation 1 Puyo Puyo 2 (SLPS-00530) RE CLI')
    sub = ap.add_subparsers(dest='cmd', required=True)

    p = sub.add_parser('ls', help='List ISO files or JP vs EN diff')
    p.add_argument('--disc', default='jp')
    p.set_defaults(fn=cmd_ls)

    p = sub.add_parser('disasm', help='Disassemble R3000A code with symbol & paired lui+lo annotations')
    p.add_argument('addr')
    p.add_argument('length', nargs='?', type=lambda s: int(s, 0), default=128)
    p.add_argument('--disc', default='jp')
    p.set_defaults(fn=cmd_disasm)

    p = sub.add_parser('xrefs', help='Find jal/j/lui+lo/gp xrefs in SLPS_005.30')
    p.add_argument('addr')
    p.add_argument('--disc', default='jp')
    p.set_defaults(fn=cmd_xrefs)

    p = sub.add_parser('strings', help='Search ASCII strings in a disc file')
    p.add_argument('query')
    p.add_argument('--file', default='SLPS_005.30')
    p.add_argument('--disc', default='jp')
    p.set_defaults(fn=cmd_strings)

    p = sub.add_parser('archive', help='Inspect LZ archive or SHOW/SHOW.FLD')
    p.add_argument('name')
    p.add_argument('--disc', default='jp')
    p.add_argument('-v', '--verbose', action='store_true')
    p.set_defaults(fn=cmd_archive)

    p = sub.add_parser('audio', help='Inspect PS1 SPU SFX table')
    p.add_argument('action', choices=('table',))
    p.add_argument('--disc', default='jp')
    p.set_defaults(fn=cmd_audio)

    p = sub.add_parser('memmap', help='Audit RAM regions, dead-profile space, and hook sites')
    p.add_argument('--disc', default='jp')
    p.set_defaults(fn=cmd_memmap)

    args = ap.parse_args()
    args.fn(args)


if __name__ == '__main__':
    main()
