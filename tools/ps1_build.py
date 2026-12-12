"""tools/ps1_build.py - Builds the English files for PlayStation Puyo Puyo Tsuu Ketteiban (SLPS-00530).

So far: the romaji of the ASCII menus (OPTION, sound test, ending record) and the COCKATRICE
spelling, as on Saturn, the memory card title, and the 12 tutorial pages in the Spleen 8x16 font."""
import os, struct, sys
import font, ps1_iso, text
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'text'))
import script_en

EXE = 'SLPS_005.30'
FONT_FILE = 'KANJI.DAT'         # the text font, resident at RAM 0x800e1308: glyph of code c at c * 32
RAM = 0x80020000 - 0x800        # EXE file offset -> RAM


def lui_addiu_v0(addr):
    """lui v0, hi; addiu v0, v0, lo (addiu adds a signed 16-bit value)"""
    hi = (addr + 0x8000) >> 16
    return 0x3c020000 | hi, 0x24420000 | (addr - (hi << 16)) & 0xffff

# The glyph routine 0x8005f19c draws 16x16 1bpp glyphs: 8x16 instead (16 bytes, 8 px wide, 8 px advance)
ENGINE = (
    (0x3fa20, 0x2c420020, 0x2c420010),     # 0x8005f220 sltiu v0,v0,0x20: bytes of glyph to convert
    (0x54f8c, 0x34020004, 0x34020002),     # 0x8007478c ori v0,zero,4: VRAM upload width (4 bpp halfwords)
    (0x3fa4c, 0x24420200, 0x24420100),     # 0x8005f24c addiu v0,v0,0x200: cursor advance
)

# The two attract tutorial scripts (9 + 3 pages; lui/addiu pairs that load their start) are rebuilt in
# English in the profile script, which the PS1 never shows (as on Saturn)
TUT_REFS = ((0x2ba9c, 0x8002c466), (0x2c004, 0x8002c762))
TUT_AT, TUT_END = 0xbb3c, 0xcc64

# In-place same-length replacements in the EXE (file offsets; the old bytes are checked)
PS1_STRINGS = (
    (0x13b2, b'SOUSAI',        b'OFFSET'),
    (0x13da, b'RULE HENKA',    b'RULE SET  '),
    (0x16ca, b'MANZAI DEMO',   b'STORY DEMO '),
    (0x171a, b'RENSA SHIBARI', b'CHAIN LIMIT  '),
    (0x1bda, b'MANZAI',        b'STORY '),          # sound test voice group
    (0x1d28, b'MAX RENSA',     b'MAX CHAIN'),
    (0x2c48, b'COOKATRICE',    b'COCKATRICE'),
    (0x7ab41, b'COOK',         b'COCK'),
    (0x7b6e8, b'COOKA',        b'COCKA'),
)

# Memory card title (Shift-JIS, 64-byte field) in the save buffer's header and in the new-file template.
# Loading skips the header, so Japanese and English saves stay interchangeable.
TITLE_JP = 'ぷよぷよ通　決定盤　ＳＡＶＥ　ＤＡＴＡ'.encode('cp932').ljust(64, b'\0')
TITLE_EN = 'ＰＵＹＯ　ＰＵＹＯ　ＴＳＵＵ　ＳＡＶＥ　ＤＡＴＡ'.encode('cp932').ljust(64, b'\0')
PS1_STRINGS += ((0x77914, TITLE_JP, TITLE_EN), (0x7d258, TITLE_JP, TITLE_EN))


def apply_strings(exe):
    for off, old, new in PS1_STRINGS:
        assert len(old) == len(new) and exe[off:off + len(old)] == old, 'string at 0x%x' % off
        exe[off:off + len(new)] = new


def apply_text(exe, kanji):
    """8x16 engine, Spleen font over KANJI.DAT (same size), English tutorial scripts; returns the new font file"""
    for off, old, new in ENGINE:
        assert struct.unpack_from('<I', exe, off)[0] == old, 'engine word at 0x%x' % off
        struct.pack_into('<I', exe, off, new)
    fnt = bytearray(len(kanji))
    for code, rows in font.font().items():
        fnt[code * 32:code * 32 + 16] = rows
    pages = [lines for _, _, lines in script_en.TEXT[58:70]]
    at = TUT_AT
    for (off, start), part in zip(TUT_REFS, (pages[:9], pages[9:])):
        assert struct.unpack_from('<II', exe, off) == lui_addiu_v0(start), 'tutorial pointer at 0x%x' % off
        rebuilt = text.rebuild_tut_script(exe, start - RAM, part, at, RAM, '<')
        assert at + len(rebuilt) <= TUT_END, 'English tutorial scripts do not fit'
        exe[at:at + len(rebuilt)] = rebuilt
        struct.pack_into('<II', exe, off, *lui_addiu_v0(RAM + at))
        at += len(rebuilt)
    return bytes(fnt)


def build(src_bin):
    """{disc file name: new contents}"""
    with open(src_bin, 'rb') as f:
        entries = ps1_iso.parse_iso(f)
        exe = bytearray(ps1_iso.read_file(f, EXE, entries))
        kanji = ps1_iso.read_file(f, FONT_FILE, entries)
    apply_strings(exe)
    fnt = apply_text(exe, kanji)
    return {EXE: bytes(exe), FONT_FILE: fnt}
