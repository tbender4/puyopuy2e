"""tools/saturn_sdk/sh2_sim.py - Unified pure-stdlib SH-2 behavioral simulator for hook unit tests.

Replaces the 4 separate partial SH-2 interpreters previously duplicated across test_saturn.py.
Checks 16/32-bit alignment, delay-slot execution, stack balance (r15), PR restoration, and
callee-saved register preservation (r8..r14) automatically.
"""


def run_sh2(code_bytes, base_pc, start_pc=None, mem=None, regs=None,
            mocks=None, mmio_read=None, mmio_write=None,
            max_steps=2000, check_callee=True, sentinel_pr=0xDEAD0000):
    """Execute big-endian SH-2 machine code until `rts` (to sentinel_pr) or tail `jmp` outside code.

    Returns dict: {'regs': r, 'mem': mem, 'calls': calls, 'exit': 'rts'|'jmp', 'dest': target_pc}.
    """
    mem = {} if mem is None else mem
    for i, b in enumerate(code_bytes):
        mem[base_pc + i] = b
    r = [0xDEAD0000 + i for i in range(16)]
    r[15] = 0x060F0000
    if regs:
        for k, v in regs.items():
            r[k] = v & 0xFFFFFFFF
    init_sp = r[15]
    saved_callee = list(r[8:15])
    pr = sentinel_pr
    t_bit = 0
    pc = base_pc if start_pc is None else start_pc
    code_end = base_pc + len(code_bytes)
    calls = []

    def s8(v): return v - 256 if v >= 128 else v
    def s16(v): return v - 65536 if v >= 32768 else v

    def u8(a):
        a &= 0xFFFFFFFF
        if mmio_read and a in mmio_read:
            return mmio_read[a](mem, a) & 0xFF
        return mem.get(a, 0)

    def r16(a):
        a &= 0xFFFFFFFF
        assert a % 2 == 0, f'unaligned 16-bit read @ {a:#x}'
        return (u8(a) << 8) | u8(a + 1)

    def r32(a):
        a &= 0xFFFFFFFF
        assert a % 4 == 0, f'unaligned 32-bit read @ {a:#x}'
        return (r16(a) << 16) | r16(a + 2)

    def w8(a, v):
        a &= 0xFFFFFFFF
        v &= 0xFF
        mem[a] = v
        if mmio_write and a in mmio_write:
            mmio_write[a](mem, a, v, calls)

    def w16(a, v):
        a &= 0xFFFFFFFF
        assert a % 2 == 0, f'unaligned 16-bit write @ {a:#x}'
        w8(a, (v >> 8) & 0xFF); w8(a + 1, v & 0xFF)

    def w32(a, v):
        a &= 0xFFFFFFFF
        assert a % 4 == 0, f'unaligned 32-bit write @ {a:#x}'
        w16(a, (v >> 16) & 0xFFFF); w16(a + 2, v & 0xFFFF)

    def exec_one(at):
        nonlocal pr, t_bit
        op = r16(at)
        hi = (op >> 12) & 0xF
        n = (op >> 8) & 0xF
        m = (op >> 4) & 0xF
        lo = op & 0xF
        b1 = op >> 8
        imm8 = op & 0xFF

        if op == 0x0009:  # nop
            return None
        if op == 0x000B:  # rts
            return ('RTS', pr)
        if op == 0x4F22:  # sts.l pr, @-r15
            r[15] = (r[15] - 4) & 0xFFFFFFFF; w32(r[15], pr)
        elif op == 0x4F26:  # lds.l @r15+, pr
            pr = r32(r[15]); r[15] = (r[15] + 4) & 0xFFFFFFFF
        elif hi == 0xE:  # mov #imm, Rn
            r[n] = s8(imm8) & 0xFFFFFFFF
        elif hi == 0x7:  # add #imm, Rn
            r[n] = (r[n] + s8(imm8)) & 0xFFFFFFFF
        elif hi == 0x9:  # mov.w @(disp, PC), Rn
            r[n] = s16(r16(at + 4 + imm8 * 2)) & 0xFFFFFFFF
        elif hi == 0xD:  # mov.l @(disp, PC), Rn
            r[n] = r32(((at + 4) & ~3) + imm8 * 4)
        elif hi == 0x5:  # mov.l @(disp, Rm), Rn
            r[n] = r32(r[m] + lo * 4)
        elif hi == 0x1:  # mov.l Rm, @(disp, Rn)
            w32(r[n] + lo * 4, r[m])
        elif hi == 0xA:  # bra disp
            d = op & 0xFFF
            if d >= 0x800: d -= 0x1000
            return ('DS', (at + 4 + d * 2) & 0xFFFFFFFF)
        elif b1 == 0x80:  # mov.b r0, @(disp, Rn)
            w8(r[m] + lo, r[0])
        elif b1 == 0x81:  # mov.w r0, @(disp, Rn)
            w16(r[m] + lo * 2, r[0])
        elif b1 == 0x84:  # mov.b @(disp, Rm), r0
            r[0] = s8(u8(r[m] + lo)) & 0xFFFFFFFF
        elif b1 == 0x85:  # mov.w @(disp, Rm), r0
            r[0] = s16(r16(r[m] + lo * 2)) & 0xFFFFFFFF
        elif b1 == 0x88:  # cmp/eq #imm, r0
            t_bit = int(r[0] == (s8(imm8) & 0xFFFFFFFF))
        elif b1 == 0x89:  # bt
            if t_bit: return ('BR', (at + 4 + s8(imm8) * 2) & 0xFFFFFFFF)
        elif b1 == 0x8B:  # bf
            if not t_bit: return ('BR', (at + 4 + s8(imm8) * 2) & 0xFFFFFFFF)
        elif b1 == 0x8D:  # bt/s
            if t_bit: return ('DS', (at + 4 + s8(imm8) * 2) & 0xFFFFFFFF)
        elif b1 == 0x8F:  # bf/s
            if not t_bit: return ('DS', (at + 4 + s8(imm8) * 2) & 0xFFFFFFFF)
        elif b1 == 0xC8:  # tst #imm, r0
            t_bit = int((r[0] & imm8) == 0)
        elif b1 == 0xC9:  # and #imm, r0
            r[0] &= imm8
        elif hi == 0x6:
            if lo == 0x0:   r[n] = s8(u8(r[m])) & 0xFFFFFFFF
            elif lo == 0x1: r[n] = s16(r16(r[m])) & 0xFFFFFFFF
            elif lo == 0x2: r[n] = r32(r[m])
            elif lo == 0x3: r[n] = r[m]
            elif lo == 0x4:
                r[n] = s8(u8(r[m])) & 0xFFFFFFFF
                if n != m: r[m] = (r[m] + 1) & 0xFFFFFFFF
            elif lo == 0x6:
                r[n] = r32(r[m])
                if n != m: r[m] = (r[m] + 4) & 0xFFFFFFFF
            elif lo == 0xC: r[n] = r[m] & 0xFF
            elif lo == 0xD: r[n] = r[m] & 0xFFFF
            else: raise AssertionError(f'unhandled SH-2 op {op:04x} @ {at:#x}')
        elif hi == 0x2:
            if lo == 0x0:   w8(r[n], r[m])
            elif lo == 0x1: w16(r[n], r[m])
            elif lo == 0x2: w32(r[n], r[m])
            elif lo == 0x6:
                r[n] = (r[n] - 4) & 0xFFFFFFFF; w32(r[n], r[m])
            elif lo == 0x8: t_bit = int((r[n] & r[m]) == 0)
            elif lo == 0x9: r[n] &= r[m]
            elif lo == 0xB: r[n] |= r[m]
            else: raise AssertionError(f'unhandled SH-2 op {op:04x} @ {at:#x}')
        elif hi == 0x3:
            if lo == 0x0:   t_bit = int(r[n] == r[m])
            elif lo == 0x2: t_bit = int(r[n] >= r[m])
            elif lo == 0x6: t_bit = int(r[n] > r[m])
            elif lo == 0x8: r[n] = (r[n] - r[m]) & 0xFFFFFFFF
            elif lo == 0xC: r[n] = (r[n] + r[m]) & 0xFFFFFFFF
            else: raise AssertionError(f'unhandled SH-2 op {op:04x} @ {at:#x}')
        elif hi == 0x0:
            if lo == 0x5:   w16(r[0] + r[n], r[m])
            elif lo == 0xC: r[n] = s8(u8(r[0] + r[m])) & 0xFFFFFFFF
            elif lo == 0xD: r[n] = s16(r16(r[0] + r[m])) & 0xFFFFFFFF
            elif lo == 0xE: r[n] = r32(r[0] + r[m])
            else: raise AssertionError(f'unhandled SH-2 op {op:04x} @ {at:#x}')
        elif hi == 0x4:
            if imm8 == 0x00:   t_bit = (r[n] >> 31) & 1; r[n] = (r[n] << 1) & 0xFFFFFFFF
            elif imm8 == 0x08: r[n] = (r[n] << 2) & 0xFFFFFFFF
            elif imm8 == 0x09: r[n] = (r[n] >> 2) & 0xFFFFFFFF
            elif imm8 == 0x10: r[n] = (r[n] - 1) & 0xFFFFFFFF; t_bit = int(r[n] == 0)
            elif imm8 == 0x18: r[n] = (r[n] << 8) & 0xFFFFFFFF
            elif imm8 == 0x19: r[n] = (r[n] >> 8) & 0xFFFFFFFF
            elif imm8 == 0x29: r[n] = (r[n] >> 16) & 0xFFFF
            elif imm8 == 0x0B: return ('JSR', r[n])
            elif imm8 == 0x2B: return ('JMP', r[n])
            else: raise AssertionError(f'unhandled SH-2 op {op:04x} @ {at:#x}')
        else:
            raise AssertionError(f'unhandled SH-2 op {op:04x} @ {at:#x}')
        return None

    for _ in range(max_steps):
        res = exec_one(pc)
        if res is None:
            pc = (pc + 2) & 0xFFFFFFFF
        elif res[0] == 'BR':
            pc = res[1]
        elif res[0] == 'DS':
            assert exec_one((pc + 2) & 0xFFFFFFFF) is None, 'branch inside delay slot'
            pc = res[1]
        elif res[0] == 'JSR':
            pr = (pc + 4) & 0xFFFFFFFF
            assert exec_one((pc + 2) & 0xFFFFFFFF) is None, 'branch inside JSR delay slot'
            tgt = res[1]
            calls.append((tgt, r[4]))
            ret = mocks[tgt](mem, r) if (mocks and tgt in mocks) else None
            # SH-2 ABI: callees may clobber caller-saved r0..r7 and T
            for k in range(8):
                r[k] = 0xC10B0000 + k
            t_bit ^= 1
            if ret is not None:
                r[0] = ret & 0xFFFFFFFF
            pc = (pc + 4) & 0xFFFFFFFF
        elif res[0] == 'JMP':
            assert exec_one((pc + 2) & 0xFFFFFFFF) is None, 'branch inside JMP delay slot'
            tgt = res[1]
            if base_pc <= tgt < code_end:
                pc = tgt
                continue
            assert r[15] == init_sp, f'stack imbalance on JMP: {r[15]:#x} != {init_sp:#x}'
            if check_callee:
                assert r[8:15] == saved_callee and pr == sentinel_pr
            calls.append(('TAIL', tgt))
            return {'regs': r, 'mem': mem, 'calls': calls, 'exit': 'jmp', 'dest': tgt}
        elif res[0] == 'RTS':
            assert exec_one((pc + 2) & 0xFFFFFFFF) is None, 'branch inside RTS delay slot'
            tgt = res[1]
            assert tgt == sentinel_pr, f'unexpected RTS target {tgt:#x}'
            assert r[15] == init_sp, f'stack imbalance on RTS: {r[15]:#x} != {init_sp:#x}'
            if check_callee:
                assert r[8:15] == saved_callee
            return {'regs': r, 'mem': mem, 'calls': calls, 'exit': 'rts', 'dest': tgt}
    raise AssertionError(f'SH-2 simulation exceeded {max_steps} steps @ {pc:#x}')
