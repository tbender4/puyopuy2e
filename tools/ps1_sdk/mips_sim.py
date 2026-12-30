"""tools/ps1_sdk/mips_sim.py - Unified pure-stdlib MIPS-I R3000A behavioral simulator for hook unit tests.

Checks 16/32-bit alignment, R3000A 1-instruction load-delay hazards, branch/jump delay slots,
O32 ABI callee-saved register preservation ($s0..$s7, $fp, $gp, $sp, $ra), and PS1 BIOS calls
(e.g., A(0x44) FlushCache).
"""
import struct

REG_NAMES = 'zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 k0 k1 gp sp fp ra'.split()
REG_IDX = {n: i for i, n in enumerate(REG_NAMES)}


def run_mips(code_bytes, base_pc, start_pc=None, mem=None, regs=None,
             mocks=None, mmio_read=None, mmio_write=None,
             max_steps=4000, check_callee=True, check_load_delay=True,
             sentinel_ra=0xDEAD0000):
    """Execute little-endian MIPS-I R3000A machine code until `jr $ra` (sentinel_ra) or tail `j` outside code.

    Returns dict: {'regs': r, 'mem': mem, 'calls': calls, 'exit': 'jr'|'j', 'dest': target_pc}.
    """
    mem = {} if mem is None else mem
    for i, b in enumerate(code_bytes):
        mem[(base_pc + i) & 0xFFFFFFFF] = b

    r = [0] + [0xDEAD0000 + i for i in range(1, 32)]
    r[28] = 0x800B0ED4  # SLPS_005.30 $gp
    r[29] = 0x801FFF00  # $sp
    r[30] = 0x801FFF00  # $fp
    r[31] = sentinel_ra
    if regs:
        for k, v in regs.items():
            idx = REG_IDX[k] if isinstance(k, str) else k
            if idx != 0:
                r[idx] = v & 0xFFFFFFFF

    init_sp = r[29]
    init_gp = r[28]
    init_fp = r[30]
    saved_s = list(r[16:24])
    pc = base_pc if start_pc is None else start_pc
    code_end = base_pc + len(code_bytes)
    calls = []
    pending_load = None  # (reg_idx, val) committed after next instruction

    def s8(v): return v - 256 if v >= 128 else v
    def s16(v): return v - 65536 if v >= 32768 else v
    def s32(v): return v - 0x100000000 if v >= 0x80000000 else v

    def u8(a):
        a &= 0xFFFFFFFF
        if mmio_read and a in mmio_read:
            return mmio_read[a](mem, a) & 0xFF
        return mem.get(a, 0)

    def r16(a):
        a &= 0xFFFFFFFF
        assert a % 2 == 0, f'unaligned 16-bit read @ {a:#x}'
        return u8(a) | (u8(a + 1) << 8)

    def r32(a):
        a &= 0xFFFFFFFF
        assert a % 4 == 0, f'unaligned 32-bit read @ {a:#x}'
        return r16(a) | (r16(a + 2) << 16)

    def w8(a, v):
        a &= 0xFFFFFFFF
        v &= 0xFF
        mem[a] = v
        if mmio_write and a in mmio_write:
            mmio_write[a](mem, a, v, calls)

    def w16(a, v):
        a &= 0xFFFFFFFF
        assert a % 2 == 0, f'unaligned 16-bit write @ {a:#x}'
        w8(a, v & 0xFF); w8(a + 1, (v >> 8) & 0xFF)

    def w32(a, v):
        a &= 0xFFFFFFFF
        assert a % 4 == 0, f'unaligned 32-bit write @ {a:#x}'
        w16(a, v & 0xFFFF); w16(a + 2, (v >> 16) & 0xFFFF)

    def check_reads(at, *reg_list):
        if check_load_delay and pending_load is not None:
            lreg, _ = pending_load
            if lreg != 0 and lreg in reg_list:
                raise AssertionError(f'R3000A load-delay hazard reading ${REG_NAMES[lreg]} @ {at:#x}')

    def exec_one(at):
        nonlocal pending_load
        w = r32(at)
        op = (w >> 26) & 0x3F
        rs = (w >> 21) & 0x1F
        rt = (w >> 16) & 0x1F
        rd = (w >> 11) & 0x1F
        sa = (w >> 6) & 0x1F
        fn = w & 0x3F
        imm_u = w & 0xFFFF
        imm_s = s16(imm_u)
        next_load = None
        flow = None

        if w == 0:
            pass
        elif op == 0:  # SPECIAL
            if fn == 0x00:  # sll
                check_reads(at, rt); r[rd] = (r[rt] << sa) & 0xFFFFFFFF
            elif fn == 0x02:  # srl
                check_reads(at, rt); r[rd] = (r[rt] >> sa) & 0xFFFFFFFF
            elif fn == 0x03:  # sra
                check_reads(at, rt); r[rd] = (s32(r[rt]) >> sa) & 0xFFFFFFFF
            elif fn == 0x04:  # sllv
                check_reads(at, rs, rt); r[rd] = (r[rt] << (r[rs] & 31)) & 0xFFFFFFFF
            elif fn == 0x06:  # srlv
                check_reads(at, rs, rt); r[rd] = (r[rt] >> (r[rs] & 31)) & 0xFFFFFFFF
            elif fn == 0x07:  # srav
                check_reads(at, rs, rt); r[rd] = (s32(r[rt]) >> (r[rs] & 31)) & 0xFFFFFFFF
            elif fn == 0x08:  # jr
                check_reads(at, rs); flow = ('JR', r[rs])
            elif fn == 0x09:  # jalr
                check_reads(at, rs); flow = ('JALR', r[rs], rd)
            elif fn == 0x21:  # addu
                check_reads(at, rs, rt); r[rd] = (r[rs] + r[rt]) & 0xFFFFFFFF
            elif fn == 0x23:  # subu
                check_reads(at, rs, rt); r[rd] = (r[rs] - r[rt]) & 0xFFFFFFFF
            elif fn == 0x24:  # and
                check_reads(at, rs, rt); r[rd] = r[rs] & r[rt]
            elif fn == 0x25:  # or
                check_reads(at, rs, rt); r[rd] = r[rs] | r[rt]
            elif fn == 0x26:  # xor
                check_reads(at, rs, rt); r[rd] = r[rs] ^ r[rt]
            elif fn == 0x27:  # nor
                check_reads(at, rs, rt); r[rd] = (~(r[rs] | r[rt])) & 0xFFFFFFFF
            elif fn == 0x2A:  # slt
                check_reads(at, rs, rt); r[rd] = int(s32(r[rs]) < s32(r[rt]))
            elif fn == 0x2B:  # sltu
                check_reads(at, rs, rt); r[rd] = int(r[rs] < r[rt])
            else:
                raise AssertionError(f'unhandled MIPS SPECIAL fn={fn:#x} @ {at:#x}')
        elif op == 0x01:  # REGIMM
            check_reads(at, rs)
            tgt = (at + 4 + (imm_s << 2)) & 0xFFFFFFFF
            if rt == 0 and s32(r[rs]) < 0:
                flow = ('BR', tgt)
            elif rt == 1 and s32(r[rs]) >= 0:
                flow = ('BR', tgt)
            elif rt not in (0, 1):
                raise AssertionError(f'unhandled MIPS REGIMM rt={rt} @ {at:#x}')
        elif op == 0x02:  # j
            flow = ('J', ((at + 4) & 0xF0000000) | ((w & 0x03FFFFFF) << 2))
        elif op == 0x03:  # jal
            flow = ('JAL', ((at + 4) & 0xF0000000) | ((w & 0x03FFFFFF) << 2))
        elif op == 0x04:  # beq
            check_reads(at, rs, rt)
            if r[rs] == r[rt]:
                flow = ('BR', (at + 4 + (imm_s << 2)) & 0xFFFFFFFF)
        elif op == 0x05:  # bne
            check_reads(at, rs, rt)
            if r[rs] != r[rt]:
                flow = ('BR', (at + 4 + (imm_s << 2)) & 0xFFFFFFFF)
        elif op == 0x06:  # blez
            check_reads(at, rs)
            if s32(r[rs]) <= 0:
                flow = ('BR', (at + 4 + (imm_s << 2)) & 0xFFFFFFFF)
        elif op == 0x07:  # bgtz
            check_reads(at, rs)
            if s32(r[rs]) > 0:
                flow = ('BR', (at + 4 + (imm_s << 2)) & 0xFFFFFFFF)
        elif op == 0x09:  # addiu
            check_reads(at, rs); r[rt] = (r[rs] + imm_s) & 0xFFFFFFFF
        elif op == 0x0A:  # slti
            check_reads(at, rs); r[rt] = int(s32(r[rs]) < imm_s)
        elif op == 0x0B:  # sltiu
            check_reads(at, rs); r[rt] = int(r[rs] < (imm_s & 0xFFFFFFFF))
        elif op == 0x0C:  # andi
            check_reads(at, rs); r[rt] = r[rs] & imm_u
        elif op == 0x0D:  # ori
            check_reads(at, rs); r[rt] = r[rs] | imm_u
        elif op == 0x0E:  # xori
            check_reads(at, rs); r[rt] = r[rs] ^ imm_u
        elif op == 0x0F:  # lui
            r[rt] = (imm_u << 16) & 0xFFFFFFFF
        elif op == 0x20:  # lb
            check_reads(at, rs); next_load = (rt, s8(u8(r[rs] + imm_s)) & 0xFFFFFFFF)
        elif op == 0x21:  # lh
            check_reads(at, rs); next_load = (rt, s16(r16(r[rs] + imm_s)) & 0xFFFFFFFF)
        elif op == 0x23:  # lw
            check_reads(at, rs); next_load = (rt, r32(r[rs] + imm_s))
        elif op == 0x24:  # lbu
            check_reads(at, rs); next_load = (rt, u8(r[rs] + imm_s))
        elif op == 0x25:  # lhu
            check_reads(at, rs); next_load = (rt, r16(r[rs] + imm_s))
        elif op == 0x28:  # sb
            check_reads(at, rs, rt); w8(r[rs] + imm_s, r[rt])
        elif op == 0x29:  # sh
            check_reads(at, rs, rt); w16(r[rs] + imm_s, r[rt])
        elif op == 0x2B:  # sw
            check_reads(at, rs, rt); w32(r[rs] + imm_s, r[rt])
        else:
            raise AssertionError(f'unhandled MIPS op={op:#x} word={w:#010x} @ {at:#x}')

        # Commit previous load delay slot (unless overwritten by current instruction)
        if pending_load is not None:
            lreg, lval = pending_load
            # If current instruction wrote lreg synchronously, current write wins
            wrote_sync = (
                (op == 0 and fn not in (0x08,) and rd == lreg)
                or (op in (0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F) and rt == lreg)
            )
            if lreg != 0 and not wrote_sync:
                r[lreg] = lval
        pending_load = next_load
        r[0] = 0
        return flow

    def _flush_load():
        nonlocal pending_load
        if pending_load is not None:
            lreg, lval = pending_load
            if lreg != 0:
                r[lreg] = lval
            pending_load = None

    def _clobber_caller_saved(ret_val):
        for k in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 24, 25):
            r[k] = 0xC10B0000 + k
        if ret_val is not None:
            r[2] = ret_val & 0xFFFFFFFF

    for _ in range(max_steps):
        flow = exec_one(pc)
        if flow is None:
            pc = (pc + 4) & 0xFFFFFFFF
            continue
        # Execute branch/jump delay slot
        ds = exec_one((pc + 4) & 0xFFFFFFFF)
        assert ds is None, f'branch/jump inside delay slot @ {(pc + 4) & 0xFFFFFFFF:#x}'
        kind = flow[0]
        if kind == 'BR':
            pc = flow[1]
        elif kind == 'J':
            tgt = flow[1]
            if base_pc <= tgt < code_end:
                pc = tgt
                continue
            _flush_load()
            assert r[29] == init_sp, f'stack imbalance on J: {r[29]:#x} != {init_sp:#x}'
            if check_callee:
                assert r[16:24] == saved_s and r[28] == init_gp and r[30] == init_fp and r[31] == sentinel_ra
            calls.append(('TAIL', tgt, r[4], r[5]))
            return {'regs': r, 'mem': mem, 'calls': calls, 'exit': 'j', 'dest': tgt}
        elif kind in ('JAL', 'JALR'):
            tgt = flow[1]
            link_reg = 31 if kind == 'JAL' else flow[2]
            if link_reg != 0:
                r[link_reg] = (pc + 8) & 0xFFFFFFFF
            if base_pc <= tgt < code_end:
                pc = tgt
                continue
            _flush_load()
            # PS1 BIOS vector A0/B0/C0 call (e.g., A(0x44) FlushCache)
            if tgt in (0x000000A0, 0x000000B0, 0x000000C0, 0x800000A0, 0x800000B0, 0x800000C0):
                calls.append(('BIOS', tgt & 0xFF, r[9]))
                _clobber_caller_saved(0)
                pc = (pc + 8) & 0xFFFFFFFF
                continue
            calls.append((tgt, r[4], r[5], r[6], r[7]))
            ret = mocks[tgt](mem, r) if (mocks and tgt in mocks) else None
            _clobber_caller_saved(ret)
            pc = (pc + 8) & 0xFFFFFFFF
        elif kind == 'JR':
            tgt = flow[1]
            if base_pc <= tgt < code_end:
                pc = tgt
                continue
            _flush_load()
            # Support BIOS tail call jr $t2 to 0xA0/0xB0/0xC0 when ra != sentinel_ra
            if tgt in (0x000000A0, 0x000000B0, 0x000000C0, 0x800000A0, 0x800000B0, 0x800000C0):
                calls.append(('BIOS', tgt & 0xFF, r[9]))
                _clobber_caller_saved(0)
                pc = r[31]
                if pc == sentinel_ra:
                    assert r[29] == init_sp
                    return {'regs': r, 'mem': mem, 'calls': calls, 'exit': 'jr', 'dest': pc}
                continue
            assert tgt == sentinel_ra, f'unexpected JR target {tgt:#x}'
            assert r[29] == init_sp, f'stack imbalance on JR: {r[29]:#x} != {init_sp:#x}'
            if check_callee:
                assert r[16:24] == saved_s and r[28] == init_gp and r[30] == init_fp
            return {'regs': r, 'mem': mem, 'calls': calls, 'exit': 'jr', 'dest': tgt}
    raise AssertionError(f'MIPS simulation exceeded {max_steps} steps @ {pc:#x}')
