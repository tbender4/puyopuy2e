"""PlayStation cutscene subtitles: a cue block appended to each subtitled SHOW.FLD script, a font in
KANJI.DAT's unused slots, and EXE hooks that draw the current lines as sprites over the cutscene.

lines (as saturn's SUBTITLES): [(first, last, (x, y) SPEAKER bottom-centre in Saturn pixels, text[, SPEAKER
text])], frames on the skit counter 0x800b1328 (XA offset already added). The PS1 draws the same
224-line picture (sprite coordinates = Saturn's; measured on a skit and an ending).

Block: u16 offset of lane 1's stream; lane 0's stream; lane 1's stream; u16 block length; 'SB' (the load
hook finds the block from the entry size; length 0 = the block is in KANJI.DAT at SCRATCH_END instead, for the one
entry whose script + block would not fit SCRIPT_BUF). Stream: per cue start u16, end u16, x / 2, y,
bottom text NUL, SPEAKER text NUL ('' = the bottom text); start 0xffff ends it. Numbers little-endian.
A cue with y < TOP is drawn at its own (x, y) in SUBTITLES mode too (above a staff roll).
Frames >= RESET are on the counter after the post-credit voice track restarts it (ending 150)."""
import struct
import ps1_mips
from font import font6, small_text
from subtitles import SUBTITLE_BOTTOM, SUBTITLE_GAP, SUBTITLE_STACK, lanes

SCRIPT_BUF = 4096       # the skit loader's script buffer at 0x8011021c
TOP = 40                # cues above this y: see the docstring (the lowest SPEAKER y is 46)
RESET = 0x8000          # added to the counter once XA_CALL ran (counters stay below it)
MARK = b'SB'
LANE_W, LANE_H, PITCH = 320, 27, 13
BOTTOM_Y = SUBTITLE_BOTTOM[1]


def width(text):
    """ink + 1 px ring each side"""
    return max(len(small_text(line, gap=SUBTITLE_GAP)) for line in text.split('\n')) + 2


def _text(s):
    assert s.count('\n') <= 1 and all(c == '\n' or ' ' <= c <= '~' for c in s), 'subtitle text %r' % s
    assert width(s) <= LANE_W - 8, 'subtitle wider than the screen: %r' % s
    return s.encode('ascii') + b'\0'


def block(lines):
    streams = []
    ls = lanes(sorted(lines))
    for a in (ls[1] if len(ls) > 1 else []):    # lane 1 sits SUBTITLE_STACK px above lane 0: room for one line only
        assert not any(b[0] < a[1] and a[0] < b[1] and '\n' in b[3] for b in ls[0]), ('over a 2-line cue', a)
    for lane in ls + [[]] * (2 - len(ls)):
        s = bytearray()
        for first, last, (x, y), text, *speaker in lane:
            half = width(speaker[0] if speaker else text) // 2
            x = min(max(x, half + 4), 316 - half)     # on screen
            assert 0 <= first < last < 0xffff and LANE_H <= y <= 224, (first, last, y)
            s += struct.pack('<HHBB', first, last, x // 2, y) + _text(text)
            s += _text(speaker[0]) if speaker and speaker[0] != text else b'\0'
        streams.append(s + b'\xff\xff')
    body = struct.pack('<H', 2 + len(streams[0])) + streams[0] + streams[1]
    return body + struct.pack('<H', len(body) + 4) + MARK


def append(script, lines):
    """(SHOW.FLD entry, block for KANJI.DAT's tail or b'' when the block fits after the script)"""
    assert not script.endswith(MARK)
    b = block(lines)
    if len(script) + len(b) <= SCRIPT_BUF:
        return script + b, b''
    out = script + b'\0\0' + MARK
    assert len(out) <= SCRIPT_BUF, 'script + subtitles %d bytes' % len(out)
    return out, b


# Font for the hooks, in KANJI.DAT's unused slots 127..256 (file 0xfe0.., resident at 0x800e1308): per code
# 0x20..0x7e 12 row bytes (the glyph's ink columns, bit 0 = leftmost), then 95 advances (ink + gap; space 3).
# Scratch for the hooks goes after it (the file is reloaded from disc by every mode): ink masks (a zero row,
# 27 rows of 320 bits = 10 words with bit 0 = leftmost pixel, a zero row) and one 4bpp VRAM row.
KANJI_RAM = 0x800e1308
FONT_AT = 0xfe0
ADV_AT = FONT_AT + 95 * 12
MASKS_AT = ADV_AT + 96
ROW_AT = MASKS_AT + (LANE_H + 2) * 40
SCRATCH_END = ROW_AT + LANE_W // 2


def _glyph(c):
    if c == ' ':
        return [0] * 12, 3
    rows = font6()[ord(c)]
    ink = [k for k in range(8) if any(r >> (7 - k) & 1 for r in rows)]
    return [sum((r >> (7 - k) & 1) << (k - ink[0]) for k in ink) for r in rows], ink[-1] - ink[0] + 1 + SUBTITLE_GAP


def put_font(kanji):
    """kanji (bytearray, KANJI.DAT) with the font written into its unused slots"""
    assert len(kanji) >= SCRATCH_END and not any(kanji[FONT_AT:SCRATCH_END]), 'KANJI.DAT slots 127.. are in use'
    gl = [_glyph(chr(c)) for c in range(0x20, 0x7f)]
    kanji[FONT_AT:ADV_AT + 95] = bytes(b for rows, _ in gl for b in rows) + bytes(a for _, a in gl)


def raster(text):
    """the lane image the hooks draw (LANE_H rows of LANE_W values 0 / 1 black / 15 white): lines centred on
    column 160, the last line's ring on the bottom row"""
    ink = [[0] * LANE_W for _ in range(LANE_H)]
    lines = text.split('\n')
    for n, line in enumerate(lines):
        gl = [_glyph(c) for c in line]
        x = LANE_W // 2 - (sum(a for _, a in gl) - SUBTITLE_GAP) // 2
        y0 = LANE_H - PITCH * (len(lines) - n)
        for rows, adv in gl:
            for y, r in enumerate(rows):
                for k in range(8):
                    if r >> k & 1:
                        ink[y0 + y][x + k] = 1
            x += adv
    return [[15 if ink[y][x] else 1 if any(ink[v][u] for v in range(max(0, y - 1), min(LANE_H, y + 2))
                                             for u in range(max(0, x - 1), min(LANE_W, x + 2))) else 0
             for x in range(LANE_W)] for y in range(LANE_H)]


# EXE hooks. VRAM (free in all 74 skits and 4 endings, Gate 2): lane k's 4bpp image at halfwords x 384..463,
# y 320 + 32k (27 rows); CLUT at (384, 384), index = outline bit | ink bit << 1.
CODE_AT = 0xc418                # EXE offset: after the English tutorials and credit lines, up to TUT_END
EXE_RAM = 0x80020000 - 0x800
STUB, OTAG_CALL, LOADS = 0x80059c38, 0x800737f0, (0x80062224, 0x80062a5c)
XA_CALL, XA_PLAY = 0x8003bed8, 0x80063c10    # the only call of the post-credit XA switch (clears the counter)
SHOW_LOAD, DRAW_OTAG, LOAD_IMAGE, DRAW_SYNC = 0x8006fd38, 0x8007fe58, 0x8007fb1c, 0x8007f8f4
SCRIPT, STORY, COUNTER = 0x8011021c, 0x800b14fc, 0x800b1328
VRAM_X, VRAM_Y, CLUT_Y = 384, 320, 384
# data at CODE_AT: flag, block, lane 0 (cue pointer, drawn cue), lane 1, CLUT rect, CLUT, row rect, 2 x prims,
# counter offset (0 or RESET)
FLAG, BLK, LANE, RECT_C, CLUT, RECT_R, PRIM = 0, 4, 8, 24, 32, 64, 72
BASE = PRIM + 2 * 64            # per lane: DR_MODE page 384 (3 words), SPRT 256 (5), DR_MODE page 448, SPRT 64
CODE = BASE + 4


def _data(d):
    out = bytearray(CODE)
    struct.pack_into('<4H', out, RECT_C, VRAM_X, CLUT_Y, 16, 1)
    struct.pack_into('<4H', out, CLUT, 0, 0x8000, 0x7fff, 0x7fff)        # 0 = 0x0000 is transparent: black = 0x8000
    struct.pack_into('<4H', out, RECT_R, VRAM_X, VRAM_Y, LANE_W // 4, 1)
    for k in range(2):
        p = PRIM + 64 * k
        a = lambda off: (d + p + off) & 0xffffff
        v, clut = 64 + 32 * k, CLUT_Y << 6 | VRAM_X >> 4
        for off, page, w in ((0, VRAM_X // 64 | 16, 256), (32, VRAM_X // 64 + 1 | 16, 64)):
            # DR_MODE: draw mode (texture page, drawing to the display area allowed), no texture window
            struct.pack_into('<3I', out, p + off, 2 << 24 | a(off + 12), 0xe1000400 | page, 0xe2000000)
            # SPRT, raw texture (code 0x65): the tag's link and xy are set at run time
            struct.pack_into('<5I', out, p + off + 12, 4 << 24 | a(32), 0x65808080, 0, clut << 16 | v << 8, LANE_H << 16 | w)
    return out


def hooks():
    """(EXE offset, bytes) to write and [(RAM address, old word, new word)] to patch"""
    d = EXE_RAM + CODE_AT
    a = ps1_mips.Asm(d + CODE)

    def u16(dst, tmp, off, base):               # little-endian halfword, any alignment
        a.lbu(tmp, off + 1, base); a.lbu(dst, off, base); a.sll(tmp, tmp, 8); a.or_(dst, dst, tmp)

    # cutscene frame stub (both loops call it once a frame): set the flag
    a.label('mark')
    a.la('t0', d); a.li('t1', 1); a.jr('ra'); a.sw('t1', FLAG, 't0')

    # in place of XA_CALL's jal XA_PLAY: cues from now on are at RESET + the restarted counter
    a.label('reset')
    a.la('t0', d); a.li('t1', RESET); a.j(XA_PLAY); a.sw('t1', BASE, 't0')

    # script load: call the loader, then find the block from the entry size (v0, 0 = failed)
    a.label('load')
    a.addiu('sp', 'sp', -24); a.sw('ra', 16, 'sp')
    a.jal(SHOW_LOAD); a.nop()
    a.lw('ra', 16, 'sp'); a.addiu('sp', 'sp', 24)
    a.la('t0', d)
    a.sw('zero', BLK, 't0'); a.sw('zero', LANE + 4, 't0'); a.sw('zero', LANE + 12, 't0'); a.sw('zero', BASE, 't0')
    a.beq('v0', 'zero', 'load_ret'); a.nop()
    a.la('t1', SCRIPT); a.addu('t1', 't1', 'v0')
    a.lbu('t2', -2, 't1'); a.li('t4', MARK[0]); a.bne('t2', 't4', 'load_ret')
    a.lbu('t2', -1, 't1'); a.li('t4', MARK[1]); a.bne('t2', 't4', 'load_ret')
    u16('t2', 't3', -4, 't1')
    a.bne('t2', 'zero', 'in_script'); a.subu('t1', 't1', 't2')     # block start
    a.la('t1', KANJI_RAM + SCRATCH_END)         # length 0: the block lives in KANJI.DAT's tail
    a.label('in_script')
    a.sw('t1', BLK, 't0')
    a.addiu('t2', 't1', 2); a.sw('t2', LANE, 't0')
    u16('t2', 't3', 0, 't1')
    a.addu('t2', 't1', 't2'); a.sw('t2', LANE + 8, 't0')
    a.label('load_ret')
    a.jr('ra'); a.nop()

    # in place of DrawOTag(a0 = OT): on a cutscene frame with a block and STORY DEMO 1 or 2, bring each lane
    # to the cue of this frame (redraw its image when it changes), link the visible lanes after the OT's last
    # entry, then DrawOTag
    a.label('draw')
    a.addiu('sp', 'sp', -40); a.sw('ra', 36, 'sp'); a.sw('a0', 32, 'sp')
    for k, s in enumerate(('s0', 's1', 's2', 's3')):
        a.sw(s, 16 + 4 * k, 'sp')
    a.la('s3', d)
    a.lw('t0', FLAG, 's3'); a.lw('t1', BLK, 's3')
    a.beq('t0', 'zero', 'draw_out'); a.sw('zero', FLAG, 's3')
    a.beq('t1', 'zero', 'draw_out'); a.lui('t0', STORY >> 16)
    a.lbu('s2', STORY & 0xffff, 't0'); a.nop()  # mode: 1 SUBTITLES, 2 SPEAKER
    a.addiu('t0', 's2', -1); a.sltiu('t0', 't0', 2)
    a.beq('t0', 'zero', 'draw_out'); a.lui('t0', COUNTER >> 16)
    a.lw('s1', COUNTER & 0xffff, 't0')
    a.lw('t0', BASE, 's3'); a.li('s0', 0)
    a.addu('s1', 's1', 't0')                    # t
    a.label('lane')
    a.sll('t0', 's0', 3); a.addu('t0', 's3', 't0')
    a.lw('t1', LANE, 't0'); a.nop()
    a.label('adv')                              # skip the cues that ended
    u16('t2', 't3', 0, 't1')
    a.li('t4', 0xffff); a.beq('t2', 't4', 'none')
    u16('t3', 't4', 2, 't1')
    a.sltu('t4', 's1', 't3')
    a.bne('t4', 'zero', 'have'); a.addiu('t5', 't1', 6)
    for n in ('skip1', 'skip2'):
        a.label(n); a.lbu('t4', 0, 't5'); a.addiu('t5', 't5', 1); a.bne('t4', 'zero', n); a.nop()
    a.move('t1', 't5')
    a.beq('zero', 'zero', 'adv'); a.sw('t1', LANE, 't0')
    a.label('have')                             # shown from start on
    a.sltu('t4', 's1', 't2')
    a.beq('t4', 'zero', 'show'); a.nop()
    a.label('none')
    a.move('t1', 'zero')
    a.label('show')
    a.lw('t2', LANE + 4, 't0'); a.nop()
    a.beq('t1', 't2', 'lane_next'); a.sw('t1', LANE + 4, 't0')
    a.beq('t1', 'zero', 'lane_next'); a.move('a0', 't1')
    a.move('a1', 's0'); a.jal('raster'); a.move('a2', 's2')
    a.label('lane_next')
    a.addiu('s0', 's0', 1); a.slti('t0', 's0', 2)
    a.bne('t0', 'zero', 'lane'); a.nop()
    # link: lane 0 -> lane 1 -> what the OT's last entry pointed to
    a.li('t5', 0xffffff)
    a.lw('t0', 32, 'sp'); a.nop()
    a.label('walk')
    a.lw('t2', 0, 't0'); a.nop()
    a.and_('t3', 't2', 't5')
    a.beq('t3', 't5', 'tail'); a.lui('t4', 0x8000)
    a.beq('zero', 'zero', 'walk'); a.or_('t0', 't3', 't4')
    a.label('tail')
    a.move('t1', 't5')
    for k in (1, 0):
        a.lw('t3', LANE + 8 * k + 4, 's3'); a.nop()
        a.beq('t3', 'zero', 'unlinked%d' % k); a.addiu('t3', 's3', PRIM + 64 * k)
        a.lui('t4', 0x0400); a.or_('t4', 't4', 't1'); a.sw('t4', 44, 't3')
        a.and_('t1', 't3', 't5')
        a.label('unlinked%d' % k)
    a.lui('t4', 0xff00); a.and_('t2', 't2', 't4'); a.or_('t2', 't2', 't1'); a.sw('t2', 0, 't0')
    a.label('draw_out')
    a.lw('a0', 32, 'sp'); a.lw('ra', 36, 'sp')
    for k, s in enumerate(('s0', 's1', 's2', 's3')):
        a.lw(s, 16 + 4 * k, 'sp')
    a.j(DRAW_OTAG); a.addiu('sp', 'sp', 40)

    # raster(a0 = cue, a1 = lane, a2 = mode): place lane a1's sprites, draw its text into the masks, upload
    # the CLUT and the 27 rows. Frame: 16..47 s0-s7, 48 ra, 56..103 12 words (vertical OR row, zero ends)
    a.label('raster')
    a.addiu('sp', 'sp', -112); a.sw('ra', 48, 'sp')
    for k in range(8):
        a.sw('s%d' % k, 16 + 4 * k, 'sp')
    a.move('s7', 'a1')
    a.la('s6', d)
    a.li('t0', 2); a.beq('a2', 't0', 'speaker'); a.addiu('s0', 'a0', 6)
    a.lbu('t3', 5, 'a0'); a.nop()
    a.sltiu('t4', 't3', TOP); a.bne('t4', 'zero', 'speaker'); a.nop()   # a top cue: placed as in SPEAKER
    assert SUBTITLE_STACK == 15
    a.sll('t1', 's7', 4); a.subu('t1', 't1', 's7')     # SUBTITLE_STACK * lane
    a.li('t2', BOTTOM_Y); a.subu('t2', 't2', 't1')     # y
    a.beq('zero', 'zero', 'placed'); a.li('t1', LANE_W // 2)
    a.label('speaker')
    a.lbu('t1', 4, 'a0'); a.lbu('t2', 5, 'a0'); a.sll('t1', 't1', 1)
    a.move('t3', 's0')
    a.label('skipb'); a.lbu('t4', 0, 't3'); a.addiu('t3', 't3', 1); a.bne('t4', 'zero', 'skipb'); a.nop()
    a.lbu('t4', 0, 't3'); a.nop()
    a.beq('t4', 'zero', 'placed'); a.nop()
    a.move('s0', 't3')
    a.label('placed')                           # x t1, y t2 (bottom-centre)
    a.addiu('t1', 't1', -LANE_W // 2); a.addiu('t2', 't2', -LANE_H)
    a.sll('t2', 't2', 16); a.andi('t3', 't1', 0xffff); a.or_('t3', 't3', 't2')
    a.sll('t4', 's7', 6); a.addu('t4', 't4', 's6')
    a.sw('t3', PRIM + 20, 't4')
    a.addiu('t1', 't1', 256); a.andi('t3', 't1', 0xffff); a.or_('t3', 't3', 't2')
    a.sw('t3', PRIM + 52, 't4')
    # clear the masks
    a.la('s4', KANJI_RAM + MASKS_AT)
    a.addiu('t0', 's4', (LANE_H + 2) * 40)
    a.move('t1', 's4')
    a.label('clr'); a.sw('zero', 0, 't1'); a.addiu('t1', 't1', 4); a.bne('t1', 't0', 'clr'); a.nop()
    # lines: s1 = count, s2 = first ink row of the line = 27 - 13 * count (+ the zero row)
    a.move('t0', 's0'); a.li('s1', 1)
    a.label('cnt')
    a.lbu('t1', 0, 't0'); a.addiu('t0', 't0', 1)
    a.beq('t1', 'zero', 'cntd'); a.xori('t1', 't1', 10)
    a.bne('t1', 'zero', 'cnt'); a.nop()
    a.beq('zero', 'zero', 'cnt'); a.addiu('s1', 's1', 1)
    a.label('cntd')
    a.sll('t0', 's1', 3); a.sll('t1', 's1', 2); a.addu('t0', 't0', 't1'); a.addu('t0', 't0', 's1')   # 13 * count
    a.li('s2', LANE_H + 1); a.subu('s2', 's2', 't0')
    a.la('s5', KANJI_RAM + FONT_AT)
    a.label('line')                             # width: advances to NUL or \n, less the last gap
    a.move('t0', 's0'); a.li('t2', -SUBTITLE_GAP)
    a.label('wid')
    a.lbu('t1', 0, 't0'); a.addiu('t0', 't0', 1)
    a.beq('t1', 'zero', 'widd'); a.xori('t3', 't1', 10)
    a.beq('t3', 'zero', 'widd'); a.addu('t3', 's5', 't1')
    a.lbu('t3', ADV_AT - FONT_AT - 0x20, 't3')
    a.beq('zero', 'zero', 'wid'); a.addu('t2', 't2', 't3')
    a.label('widd')
    a.srl('t2', 't2', 1); a.li('s3', LANE_W // 2); a.subu('s3', 's3', 't2')   # x
    a.label('chr')
    a.lbu('t1', 0, 's0'); a.addiu('s0', 's0', 1)
    a.beq('t1', 'zero', 'lined'); a.xori('t3', 't1', 10)
    a.beq('t3', 'zero', 'lined'); a.addiu('t1', 't1', -0x20)
    a.sll('t3', 't1', 2); a.sll('t4', 't1', 3); a.addu('t3', 't3', 't4'); a.addu('t3', 't3', 's5')  # glyph
    a.srl('t7', 's3', 5); a.sll('t7', 't7', 2); a.andi('t8', 's3', 31)
    a.li('t9', 32); a.subu('t9', 't9', 't8')
    a.sll('t4', 's2', 5); a.sll('t5', 's2', 3); a.addu('t4', 't4', 't5')
    a.addu('t4', 't4', 's4'); a.addu('t4', 't4', 't7')                 # mask word
    a.addiu('t6', 't3', 12)
    a.label('grow')
    a.lbu('t0', 0, 't3'); a.lw('t5', 0, 't4')
    a.sllv('t2', 't0', 't8'); a.or_('t5', 't5', 't2'); a.sw('t5', 0, 't4')
    a.slti('t2', 't8', 25); a.bne('t2', 'zero', 'gnext'); a.nop()
    a.lw('t5', 4, 't4'); a.srlv('t2', 't0', 't9'); a.or_('t5', 't5', 't2'); a.sw('t5', 4, 't4')
    a.label('gnext')
    a.addiu('t3', 't3', 1)
    a.bne('t3', 't6', 'grow'); a.addiu('t4', 't4', 40)
    a.addu('t1', 't1', 's5'); a.lbu('t1', ADV_AT - FONT_AT, 't1')
    a.beq('zero', 'zero', 'chr'); a.addu('s3', 's3', 't1')
    a.label('lined')
    a.bne('t1', 'zero', 'line'); a.addiu('s2', 's2', PITCH)   # \n (t1 is 0x0a - 0x20 there): next line
    # CLUT, then each row: o = OR of the ink rows y-1..y+1, outline = o widened 1 px, 2 bits a pixel
    a.addiu('a0', 's6', RECT_C); a.jal(LOAD_IMAGE); a.addiu('a1', 's6', CLUT)
    a.jal(DRAW_SYNC); a.move('a0', 'zero')
    a.sw('zero', 56, 'sp'); a.sw('zero', 100, 'sp')
    a.li('s0', 0)
    a.label('row')
    a.sll('t0', 's0', 5); a.sll('t1', 's0', 3); a.addu('t0', 't0', 't1'); a.addu('t0', 't0', 's4')    # ink row y-1 (zero row first)
    a.addiu('t1', 'sp', 60)
    a.addiu('t6', 't0', 40)
    a.label('vert')
    a.lw('t2', 0, 't0'); a.lw('t3', 40, 't0'); a.lw('t4', 80, 't0')
    a.or_('t2', 't2', 't3'); a.or_('t2', 't2', 't4'); a.sw('t2', 0, 't1')
    a.addiu('t0', 't0', 4)
    a.bne('t0', 't6', 'vert'); a.addiu('t1', 't1', 4)
    a.la('t7', KANJI_RAM + ROW_AT)
    a.addiu('t0', 'sp', 60)                     # o[k]; ink[k] at t6 + 4k
    a.label('word')
    a.lw('t2', 0, 't0'); a.lw('t3', -4, 't0'); a.lw('t4', 4, 't0')
    a.sll('t1', 't2', 1); a.or_('t1', 't1', 't2'); a.srl('t5', 't2', 1); a.or_('t1', 't1', 't5')
    a.srl('t3', 't3', 31); a.or_('t1', 't1', 't3'); a.sll('t4', 't4', 31); a.or_('t1', 't1', 't4')   # outline
    a.subu('t3', 't0', 'sp'); a.addu('t3', 't3', 't6'); a.lw('t2', -60, 't3')                     # ink
    a.addiu('t8', 't7', 16)
    a.label('px')
    a.andi('t3', 't1', 1); a.andi('t4', 't1', 2); a.sll('t4', 't4', 3); a.or_('t3', 't3', 't4')
    a.andi('t4', 't2', 1); a.sll('t4', 't4', 1); a.or_('t3', 't3', 't4')
    a.andi('t4', 't2', 2); a.sll('t4', 't4', 4); a.or_('t3', 't3', 't4')
    a.sb('t3', 0, 't7'); a.srl('t1', 't1', 2); a.srl('t2', 't2', 2)
    a.addiu('t7', 't7', 1)
    a.bne('t7', 't8', 'px'); a.nop()
    a.addiu('t0', 't0', 4); a.addiu('t3', 'sp', 100)
    a.bne('t0', 't3', 'word'); a.nop()
    a.sll('t0', 's7', 5); a.addu('t0', 't0', 's0'); a.addiu('t0', 't0', VRAM_Y)
    a.sh('t0', RECT_R + 2, 's6')
    a.addiu('a0', 's6', RECT_R); a.la('a1', KANJI_RAM + ROW_AT)
    a.jal(LOAD_IMAGE); a.nop()
    a.jal(DRAW_SYNC); a.move('a0', 'zero')      # LoadImage is queued: the row buffer is read later
    a.addiu('s0', 's0', 1); a.slti('t0', 's0', LANE_H)
    a.bne('t0', 'zero', 'row'); a.nop()
    a.lw('ra', 48, 'sp')
    for k in range(8):
        a.lw('s%d' % k, 16 + 4 * k, 'sp')
    a.jr('ra'); a.addiu('sp', 'sp', 112)

    code = bytes(_data(d)) + b''.join(struct.pack('<I', w) for w in a.words())
    lab = a.labels
    j = lambda t: 2 << 26 | t >> 2 & 0x3ffffff
    jal = lambda t: 3 << 26 | t >> 2 & 0x3ffffff
    patches = [(STUB, 0x03e00008, j(lab['mark'])), (OTAG_CALL, jal(DRAW_OTAG), jal(lab['draw']))]
    patches += [(at, jal(SHOW_LOAD), jal(lab['load'])) for at in LOADS] + [(XA_CALL, jal(XA_PLAY), jal(lab['reset']))]
    return CODE_AT, code, patches
