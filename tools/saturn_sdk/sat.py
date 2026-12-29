#!/usr/bin/env python3
"""tools/saturn_sdk/sat.py - Deterministic Sega Saturn Puyo Puyo 2 (T-6601G) RE & asset inspection CLI.

Replaces throwaway scratchpad scripts for ISO inspection, SH-2 disassembly with symbol/literal
annotation, literal-pool xref tracing, string search, archive bank inspection, audio/SFX lookup,
and memory-map budgeting.

Usage:
  py tools/saturn_sdk/sat.py ls [--disc jp|en|diff]
  py tools/saturn_sdk/sat.py disasm <addr|sym> [bytes] [--disc jp|en]
  py tools/saturn_sdk/sat.py xrefs <addr|sym> [--disc jp|en]
  py tools/saturn_sdk/sat.py strings <query> [--file 0] [--disc jp|en]
  py tools/saturn_sdk/sat.py bank <H_PUYODT.BIN|DEMO_G00.BIN|...> [--disc jp|en]
  py tools/saturn_sdk/sat.py audio <table|seq|dump> [args...]
  py tools/saturn_sdk/sat.py memmap [--disc en|jp]
"""
import argparse, os, re, struct, sys, wave

SDK_DIR = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.dirname(SDK_DIR)
ROOT = os.path.dirname(TOOLS_DIR)
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import saturn_arch, saturn_bot, saturn_iso
from saturn_sdk import gen_bindings, hooks, toolchain

JP_BIN = os.path.join(ROOT, 'saturn', 'PUYO_PUYO_TSU____ (Track 1).bin')
EN_BIN = os.path.join(ROOT, 'dist', 'saturn', 'Puyo Puyo 2 (English) (Track 1).bin')
RAM_BASE = 0x06008000


def _disc_path(disc):
    if disc == 'jp':
        return JP_BIN
    if disc == 'en':
        return EN_BIN
    return disc


def _read_disc_file(disc, name='0'):
    path = _disc_path(disc)
    with open(path, 'rb') as f:
        ents = saturn_iso.parse_iso(f)
        return saturn_iso.read_iso_file(f, name, ents), ents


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
        a = int(info['lit_addr'], 16)
        name_to_addr[f'lit:{k}'.lower()] = a
        addr_to_name.setdefault(a, f'lit:{k}')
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
            ej = saturn_iso.parse_iso(fj)
        with open(EN_BIN, 'rb') as fe:
            ee = saturn_iso.parse_iso(fe)
        print(f'{"FILE":20s} {"JP_LBA":>7s} {"EN_LBA":>7s} {"JP_SIZE":>9s} {"EN_SIZE":>9s} {"DELTA":>8s}')
        for k in sorted(set(ej) | set(ee)):
            j, e = ej.get(k), ee.get(k)
            if j and e and j['size'] == e['size'] and j['lba'] == e['lba']:
                continue
            jl, el = (j['lba'] if j else -1), (e['lba'] if e else -1)
            js, es = (j['size'] if j else 0), (e['size'] if e else 0)
            print(f'{k:20s} {jl:7d} {el:7d} {js:9d} {es:9d} {es - js:+8d}')
        return
    with open(_disc_path(args.disc), 'rb') as f:
        ents = saturn_iso.parse_iso(f)
    print(f'{"FILE":20s} {"LBA":>7s} {"SIZE":>10s} {"SECTORS":>8s}')
    for k, v in sorted(ents.items(), key=lambda kv: kv[1]['lba']):
        secs = (v['size'] + 2047) // 2048
        print(f'{k:20s} {v["lba"]:7d} {v["size"]:10d} {secs:8d}')


def cmd_disasm(args):
    prog, _ = _read_disc_file(args.disc, '0')
    start = _resolve_addr(args.addr)
    end = start + args.length
    _, _, a2n = _sym_maps()
    raw = toolchain.disasm_bytes(prog, RAM_BASE, start, end)
    movl_re = re.compile(r'^\s*([0-9a-f]+):\s+([0-9a-f]{2}\s+[0-9a-f]{2})\s+mov\.l\s+0x([0-9a-f]+),', re.I)
    for ln in raw.splitlines():
        m = movl_re.match(ln)
        if m:
            lit = int(m.group(3), 16)
            off = lit - RAM_BASE
            if 0 <= off <= len(prog) - 4 and (off & 3) == 0:
                val = struct.unpack_from('>I', prog, off)[0]
                lbl = a2n.get(val)
                note = f' ; *{lit:#010x} = {val:#010x}' + (f' <{lbl}>' if lbl else '')
                ln = ln.rstrip() + note
        print(ln)


def cmd_xrefs(args):
    prog, _ = _read_disc_file(args.disc, '0')
    target = _resolve_addr(args.addr)
    _, _, a2n = _sym_maps()
    name = a2n.get(target, '')
    print(f'Xrefs to {target:#010x}' + (f' <{name}>' if name else '') + f' in {args.disc} /0;1:')
    hits = hooks.find_literal_xrefs(prog, target, RAM_BASE)
    if not hits:
        # Also allow checking direct mov.l loaders if target itself is a literal slot
        loaders = hooks.find_movl_loaders(prog, target, RAM_BASE)
        if loaders:
            val = struct.unpack_from('>I', prog, target - RAM_BASE)[0]
            print(f'  literal slot {target:#010x} (val={val:#010x}) <- mov.l @ {[hex(p) for p in loaders]}')
            return
        print('  (none)')
        return
    for lit_ram, loaders in sorted(hits.items()):
        tag = 'SINGLE' if len(loaders) == 1 else f'{len(loaders)} loaders'
        print(f'  lit {lit_ram:#010x} ({tag}) <- {[hex(p) for p in loaders]}')


def cmd_strings(args):
    data, _ = _read_disc_file(args.disc, args.file)
    base = RAM_BASE if args.file == '0' else 0
    needle = args.query.encode('ascii', errors='ignore')
    if not needle:
        raise SystemExit('Query must contain at least one ASCII character')
    pos = 0
    hits = 0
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


def _hpuyodt_budget(data):
    """Return (hp, packed_sz, bot_tail_sz, used_sz, free_sz) ignoring ISO zero-padding past the tail."""
    hp = saturn_arch.unpack_hpuyodt(data)
    packed = len(saturn_arch.pack_hpuyodt(hp))
    pad = (-packed) & 3
    tail = data[packed + pad:]
    blob, _ = saturn_bot.load_bot_payload()
    if tail.startswith(blob):
        bot_sz = len(blob)
    else:
        bot_sz = len(tail.rstrip(b'\x00'))
    used = (packed + pad + bot_sz) if bot_sz else packed
    return hp, packed, bot_sz, used, saturn_bot.HPUYODT_MAX_SIZE - used


def cmd_bank(args):
    data, ents = _read_disc_file(args.disc, args.name)
    key = args.name.upper()
    if key == 'H_PUYODT.BIN':
        hp, packed, bot_sz, used, free = _hpuyodt_budget(data)
        print(
            f'H_PUYODT.BIN ({args.disc}): iso={len(data)} B, chunks={len(hp["chunks"])}, '
            f'packed={packed} B, bot_tail={bot_sz} B, used={used} B / {saturn_bot.HPUYODT_MAX_SIZE} B orig (free={free} B)'
        )
        for i, ch in enumerate(hp['chunks']):
            if args.verbose:
                print(f'  chunk[{i:2d}]: {len(ch):6d} B')
    else:
        bank = saturn_arch.unpack_bank(data)
        print(f'{key} ({args.disc}): file={len(data)} B, slots={len(bank["table"])}, chunks={len(bank["chunks"])}, raw={len(bank["raw"])}')
        if args.verbose:
            for i, ch in enumerate(bank['chunks']):
                print(f'  chunk[{i:2d}]: {len(ch):6d} B')
            for i, rw in enumerate(bank['raw']):
                print(f'  raw[{i:2d}]:   {len(rw):6d} B')


def _parse_neoseqs(neoseqs):
    cnt = struct.unpack_from('>H', neoseqs, 0)[0]
    offs = [struct.unpack_from('>I', neoseqs, 2 + i * 4)[0] for i in range(cnt)]
    return [(offs[i], offs[i + 1] if i + 1 < cnt else len(neoseqs)) for i in range(cnt)]


def _parse_esb_voice1_layers(esb):
    """Parse Voice 1 layers in INNERVOX.ESB (Saturn SCSP tone bank format)."""
    v1_off = struct.unpack_from('>H', esb, 10)[0]
    nlayers = esb[v1_off + 2] + 1
    layers = []
    for li in range(nlayers):
        lo = v1_off + 4 + li * 32
        start_note = esb[lo]
        end_note = esb[lo + 1]
        sa_hi = esb[lo + 3] & 0x0F
        pcm8 = (esb[lo + 3] & 0x10) != 0
        sa_lo = struct.unpack_from('>H', esb, lo + 4)[0]
        lsa = struct.unpack_from('>H', esb, lo + 6)[0]
        lea = struct.unpack_from('>H', esb, lo + 8)[0]
        sa = (sa_hi << 16) | sa_lo
        layers.append({
            'layer': li, 'note_lo': start_note, 'note_hi': end_note,
            'sa': sa, 'lsa': lsa, 'lea': lea, 'pcm8': pcm8,
        })
    return layers


def cmd_audio(args):
    prog, ents = _read_disc_file(args.disc, '0')
    neoseqs, _ = _read_disc_file(args.disc, 'NEOSEQS')
    seqs = _parse_neoseqs(neoseqs)
    tbl_off = 0x0607A278 - RAM_BASE

    if args.action == 'table':
        print('SFX ID -> NEOSEQS index (non-empty entries in 0x0607A278):')
        for sid in range(128):
            idx = struct.unpack_from('>h', prog, tbl_off + sid * 2)[0]
            if idx >= 0:
                sz = (seqs[idx][1] - seqs[idx][0]) if idx < len(seqs) else -1
                print(f'  sfx 0x{sid:02x} ({sid:3d}) -> seq {idx:2d} ({sz} B)')
    elif args.action == 'seq':
        idx = int(args.target, 0)
        o0, o1 = seqs[idx]
        data = neoseqs[o0:o1]
        print(f'NEOSEQS[{idx}] ({o0:#x}..{o1:#x}, {len(data)} B):')
        print(' ', data.hex(' '))
    elif args.action == 'dump':
        esb, _ = _read_disc_file(args.disc, 'INNERVOX.ESB')
        layers = _parse_esb_voice1_layers(esb)
        li = int(args.target, 0)
        ly = layers[li]
        out_wav = args.out or f'esb_v1_layer{li:02d}.wav'
        n_samp = ly['lea']
        raw = esb[ly['sa']:ly['sa'] + (n_samp if ly['pcm8'] else n_samp * 2)]
        with wave.open(out_wav, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(22050)
            if ly['pcm8']:
                pcm16 = struct.pack(f'<{len(raw)}h', *(struct.unpack('b', bytes([b]))[0] << 8 for b in raw))
            else:
                # SCSP 16-bit PCM is big-endian signed; WAV is little-endian signed
                pcm16 = struct.pack(f'<{len(raw)//2}h', *struct.unpack(f'>{len(raw)//2}h', raw))
            wf.writeframes(pcm16)
        print(f'Wrote {out_wav} (layer {li}, notes {ly["note_lo"]}..{ly["note_hi"]}, {n_samp} samples, {"8-bit" if ly["pcm8"] else "16-bit"})')


def cmd_memmap(args):
    syms = gen_bindings.load_symbols()
    _, meta = saturn_bot.load_bot_payload()
    print('=== Sega Saturn Puyo Puyo 2 Memory Map ===')
    for name, r in syms['regions'].items():
        s, e = int(r['start'], 16), int(r['end'], 16)
        print(f'  {name:18s} {s:#010x}..{e:#010x} ({e - s:6d} B)  [{r["owner"]}]')
    print(f'\nBot payload (puyo_bot.bin):')
    print(f'  code+rodata+data: {meta["bin_size"]:6d} B @ {meta["load_addr"]:#010x}')
    print(f'  BSS:              {meta["bss_size"]:6d} B @ {meta["bss_start"]:#010x}')
    print(f'  total / cap:      {meta["total_ram"]:6d} B / {0x6FD0} B (free below 16 KB Slave stack: {0x6FD0 - meta["total_ram"]} B)')
    if os.path.isfile(_disc_path(args.disc)):
        hp_raw, _ = _read_disc_file(args.disc, 'H_PUYODT.BIN')
        _, packed, bot_sz, used, free = _hpuyodt_budget(hp_raw)
        print(f'  H_PUYODT.BIN ({args.disc}): packed={packed} B, bot_tail={bot_sz} B, used={used} B / {saturn_bot.HPUYODT_MAX_SIZE} B orig (free: {free} B)')


def main():
    ap = argparse.ArgumentParser(description='Sega Saturn Puyo Puyo 2 RE & asset CLI')
    sub = ap.add_subparsers(dest='cmd', required=True)

    p_ls = sub.add_parser('ls', help='List ISO files or diff JP vs EN')
    p_ls.add_argument('--disc', default='jp', help='jp | en | diff | path')
    p_ls.set_defaults(fn=cmd_ls)

    p_dis = sub.add_parser('disasm', help='Disassemble /0;1 with symbol & literal annotation')
    p_dis.add_argument('addr', help='Hex address or symbol name from symbols.json')
    p_dis.add_argument('length', nargs='?', type=lambda s: int(s, 0), default=128)
    p_dis.add_argument('--disc', default='jp')
    p_dis.set_defaults(fn=cmd_disasm)

    p_xr = sub.add_parser('xrefs', help='Find literal-pool entries & mov.l loaders for addr/symbol')
    p_xr.add_argument('addr', help='Hex address or symbol name')
    p_xr.add_argument('--disc', default='jp')
    p_xr.set_defaults(fn=cmd_xrefs)

    p_str = sub.add_parser('strings', help='Search ASCII strings in /0;1 or another ISO file')
    p_str.add_argument('query')
    p_str.add_argument('--file', default='0')
    p_str.add_argument('--disc', default='jp')
    p_str.set_defaults(fn=cmd_strings)

    p_bk = sub.add_parser('bank', help='Inspect H_PUYODT.BIN or a Bits Lab .BIN bank')
    p_bk.add_argument('name')
    p_bk.add_argument('--disc', default='en')
    p_bk.add_argument('-v', '--verbose', action='store_true')
    p_bk.set_defaults(fn=cmd_bank)

    p_au = sub.add_parser('audio', help='Inspect SFX table, NEOSEQS, or dump INNERVOX.ESB WAV')
    p_au.add_argument('action', choices=('table', 'seq', 'dump'))
    p_au.add_argument('target', nargs='?', default='0')
    p_au.add_argument('out', nargs='?')
    p_au.add_argument('--disc', default='jp')
    p_au.set_defaults(fn=cmd_audio)

    p_mm = sub.add_parser('memmap', help='Print Saturn memory map & bot/H_PUYODT budgets')
    p_mm.add_argument('--disc', default='en')
    p_mm.set_defaults(fn=cmd_memmap)

    args = ap.parse_args()
    args.fn(args)


if __name__ == '__main__':
    main()
