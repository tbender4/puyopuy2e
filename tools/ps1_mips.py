"""A tiny R3000 assembler for the build's hooks: a = Asm(base); a.addiu('v0', 'v0', 1); a.label('x');
a.bne('v0', 'zero', 'x'); a.nop(); a.words() -> list of 32-bit words. Branch and jump targets may be
labels or addresses; la/hi/lo take a label or an address. No delay slots are filled for you, but using a
register right after its load (R3000 load delay) raises, along straight-line code."""

REGS = {n: i for i, n in enumerate(
    'zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 k0 k1 gp sp fp ra'.split())}
R3 = {'addu': 0x21, 'subu': 0x23, 'and_': 0x24, 'or_': 0x25, 'xor': 0x26, 'nor': 0x27, 'slt': 0x2a,
      'sltu': 0x2b, 'sllv': 0x04, 'srlv': 0x06, 'srav': 0x07}     # op rd, rs, rt (sllv: rd, rt, rs)
SHIFT = {'sll': 0x00, 'srl': 0x02, 'sra': 0x03}                    # op rd, rt, sa
IMM = {'addiu': 0x09, 'slti': 0x0a, 'sltiu': 0x0b, 'andi': 0x0c, 'ori': 0x0d, 'xori': 0x0e}  # op rt, rs, imm
MEM = {'lb': 0x20, 'lh': 0x21, 'lw': 0x23, 'lbu': 0x24, 'lhu': 0x25, 'sb': 0x28, 'sh': 0x29, 'sw': 0x2b}
BR2 = {'beq': 0x04, 'bne': 0x05}                                   # op rs, rt, target
BR1 = {'blez': (0x06, 0), 'bgtz': (0x07, 0), 'bltz': (0x01, 0), 'bgez': (0x01, 1)}  # op rs, target


def r(name):
    return REGS[name]


class Asm:
    def __init__(self, base):
        self.base, self.out, self.labels, self.loaded = base, [], {}, None

    def here(self):
        return self.base + 4 * len(self.out)

    def label(self, name):
        assert name not in self.labels, name
        self.labels[name] = self.here()

    def word(self, w, reads=(), load=None):
        assert self.loaded is None or self.loaded not in reads, 'load delay: %s at 0x%x' % (self.loaded, self.here())
        self.out.append(w)
        self.loaded = load

    def addr(self, t):
        return self.labels[t] if isinstance(t, str) else t

    def words(self):
        return [w(self) if callable(w) else w for w in self.out]

    def __getattr__(self, op):
        if op in R3:
            if op in ('sllv', 'srlv', 'srav'):
                return lambda rd, rt, rs: self.word(r(rs) << 21 | r(rt) << 16 | r(rd) << 11 | R3[op], (rs, rt))
            return lambda rd, rs, rt: self.word(r(rs) << 21 | r(rt) << 16 | r(rd) << 11 | R3[op], (rs, rt))
        if op in SHIFT:
            return lambda rd, rt, sa: self.word(r(rt) << 16 | r(rd) << 11 | (sa & 31) << 6 | SHIFT[op], (rt,))
        if op in IMM:
            def f(rt, rs, imm):
                assert (-0x8000 <= imm < 0x8000) if op in ('addiu', 'slti', 'sltiu') else 0 <= imm < 0x10000, imm
                self.word(IMM[op] << 26 | r(rs) << 21 | r(rt) << 16 | imm & 0xffff, (rs,))
            return f
        if op in MEM:
            def f(rt, off, base):
                assert -0x8000 <= off < 0x8000, off
                store = op[0] == 's'
                self.word(MEM[op] << 26 | r(base) << 21 | r(rt) << 16 | off & 0xffff,
                          (base, rt) if store else (base,), None if store else rt)
            return f
        if op in BR2 or op in BR1:
            def f(*a):
                rs, rt, t = (a if op in BR2 else (a[0], None, a[1]))
                code = BR2[op] << 26 | r(rs) << 21 | r(rt) << 16 if op in BR2 else \
                    BR1[op][0] << 26 | r(rs) << 21 | BR1[op][1] << 16
                pc = self.here()

                def resolve(s):
                    d = (s.addr(t) - pc - 4) >> 2
                    assert -0x8000 <= d < 0x8000, (op, t)
                    return code | d & 0xffff
                self.word(resolve, (rs, rt))
            return f
        raise AttributeError(op)

    def lui(self, rt, imm):
        self.word(0x0f << 26 | r(rt) << 16 | imm & 0xffff)

    def jr(self, rs):
        self.word(r(rs) << 21 | 0x08, (rs,))

    def jalr(self, rs, rd='ra'):
        self.word(r(rs) << 21 | r(rd) << 11 | 0x09, (rs,))

    def _jump(self, code, t):
        pc = self.here()

        def resolve(s):
            a = s.addr(t)
            assert a >> 28 == (pc + 4) >> 28, hex(a)
            return code << 26 | (a >> 2) & 0x3ffffff
        self.word(resolve)

    def j(self, t):
        self._jump(2, t)

    def jal(self, t):
        self._jump(3, t)

    def nop(self):
        self.word(0)

    def move(self, rd, rs):
        self.addu(rd, rs, 'zero')

    def li(self, rt, v):
        """one instruction for 16-bit values, else lui + ori"""
        v &= 0xffffffff
        if v < 0x8000 or v >= 0xffff8000:
            self.addiu(rt, 'zero', v - (v >> 31 << 32))
        elif v < 0x10000:
            self.ori(rt, 'zero', v)
        else:
            self.lui(rt, v >> 16)
            if v & 0xffff:
                self.ori(rt, rt, v & 0xffff)

    def la(self, rt, t):
        """lui + addiu (two words always, so labels may come later)"""
        self.word(lambda s: 0x0f << 26 | r(rt) << 16 | hi(s.addr(t)))
        self.word(lambda s: IMM['addiu'] << 26 | r(rt) << 21 | r(rt) << 16 | lo(s.addr(t)), (rt,))


def hi(a):
    """upper half for lui when the lower half is added as a signed 16-bit value"""
    return (a + 0x8000) >> 16 & 0xffff


def lo(a):
    return a & 0xffff

