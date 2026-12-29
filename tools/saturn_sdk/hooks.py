"""tools/saturn_sdk/hooks.py - Pure-stdlib SH-2 mini-assembler and literal-pool xref verifier."""
import struct

RAM_BASE = 0x06008000


def _sh2(base, items, lits):
    """Assemble SH-2 words with a deduplicated 4-byte-aligned 32-bit literal pool.

    items: u16 opcode | ('L', rn, lit_name) = mov.l literal | ('BF'|'BT'|'BFS'|'BTS', label) | 'label:'
    lits:  dict {name: u32} placed after code, 4-byte aligned.
    """
    pos, pc = {}, base
    for it in items:
        if isinstance(it, str):
            pos[it[:-1]] = pc
        else:
            pc += 2
    pc += pc & 2
    for name in lits:
        pos[name] = pc
        pc += 4
    out, pc = bytearray(), base
    for it in items:
        if isinstance(it, str):
            continue
        if isinstance(it, int):
            w = it
        elif it[0] == 'L':
            d = (pos[it[2]] - ((pc & ~3) + 4)) // 4
            assert 0 <= d < 256, f'mov.l disp out of range for {it[2]}: {d}'
            w = 0xD000 | (it[1] << 8) | d
        else:
            d = (pos[it[1]] - (pc + 4)) // 2
            assert -128 <= d < 128, f'branch disp out of range for {it[1]}: {d}'
            op = {'BF': 0x8B00, 'BT': 0x8900, 'BFS': 0x8F00, 'BTS': 0x8D00}[it[0]]
            w = op | (d & 0xFF)
        out += struct.pack('>H', w)
        pc += 2
    out += bytes((base + len(out)) & 2)
    for v in lits.values():
        out += struct.pack('>I', v)
    return bytes(out)


def find_movl_loaders(prog, lit_ram, ram_base=RAM_BASE):
    """Return sorted SH-2 PCs of every `mov.l @(disp, PC), Rn` instruction in prog that loads lit_ram."""
    lit_off = lit_ram - ram_base
    if lit_off < 0 or lit_off + 4 > len(prog) or (lit_off & 3):
        return []
    # mov.l @(disp,PC) computes ((pc & ~3) + 4) + disp*4 = lit_ram, with 0 <= disp <= 255
    lo = max(0, lit_off - 4 - 255 * 4)
    hi = min(len(prog) - 2, lit_off - 2)
    pcs = []
    for off in range(lo, hi + 1, 2):
        w = (prog[off] << 8) | prog[off + 1]
        if (w >> 12) == 0xD:
            pc = ram_base + off
            target = ((pc & ~3) + 4) + (w & 0xFF) * 4
            if target == lit_ram:
                pcs.append(pc)
    return pcs


def find_literal_xrefs(prog, value, ram_base=RAM_BASE):
    """Find every 4-byte-aligned literal equal to `value` in prog and list its `mov.l` loader PCs."""
    hits = {}
    for off in range(0, len(prog) - 3, 4):
        if struct.unpack_from('>I', prog, off)[0] == value:
            lit_ram = ram_base + off
            hits[lit_ram] = find_movl_loaders(prog, lit_ram, ram_base)
    return hits


def verify_literal_hook(prog, lit_ram, expected_val, expected_loaders=1, ram_base=RAM_BASE):
    """Verify literal at lit_ram is in-bounds/4-aligned, equals expected_val, and has exact loader count."""
    at = lit_ram - ram_base
    if at < 0 or at + 4 > len(prog) or (at & 3):
        raise ValueError(f'literal address {lit_ram:#x} out of bounds or unaligned')
    cur = struct.unpack_from('>I', prog, at)[0]
    if cur != expected_val:
        raise ValueError(f'literal at {lit_ram:#x}: expected {expected_val:#x}, got {cur:#x}')
    loaders = find_movl_loaders(prog, lit_ram, ram_base)
    if len(loaders) != expected_loaders:
        raise ValueError(
            f'literal at {lit_ram:#x} expected {expected_loaders} mov.l loader(s), '
            f'found {len(loaders)}: {[hex(x) for x in loaders]}'
        )
    return loaders
