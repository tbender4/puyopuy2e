"""tools/ps1_build.py - Builds the English files for PlayStation Puyo Puyo Tsuu Ketteiban (SLPS-00530).

Translates the ASCII menus, COCKATRICE spelling, memory card title, 12 Spleen 8x16 tutorial pages,
OPTION credits, OPT/ERR, OPT/EDIT, OPT/AAA, OP/LOGO1, title logo/stamp, level/save/mode/rule/match
screens, MJB.DAT CHAIN, tower wallpaper, OP/END.DAT bad ending, EF/EFFECT01.SPR banner, and
SHOW/SHOW.FLD staff rolls, skit art, and cutscene subtitles (tools/ps1_subs.py)."""
import os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'text'))
import font, menu_credits, ps1_bot, ps1_credits, ps1_iso, ps1_lz, ps1_mips, ps1_screens, ps1_subs, script_en, text, versions
from subtitles import STORY_VALUES
from subtitles_ps1 import SUBTITLES

EXE = 'SLPS_005.30'
FONT_FILE = 'KANJI.DAT'         # the text font, resident at RAM 0x800e1308: glyph of code c at c * 32
RAM = 0x80020000 - 0x800        # EXE file offset -> RAM


def lui_addiu_v0(addr):
    """lui v0, hi; addiu v0, v0, lo (addiu adds a signed 16-bit value)"""
    return 0x3c020000 | ps1_mips.hi(addr), 0x24420000 | ps1_mips.lo(addr)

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

# Credits (menu_credits) on OPTION 1 and 2, rows 23-26 from column 28 (version above handles, beside PAGE
# UP/DOWN). The pages' line lists (8 bytes: 0, palette, column, row, string) draw full-width lines through
# 0x80055158, which maps bytes 'e' 'f' 'g' 'h' to glyphs 0x94-0x97, free in SFONT.DAT (a 240x16 4 bpp image
# after its size; glyph c at x (c & 0x1f) * 8, y (c >> 7) * 8). The screen is not cleared between pages,
# so the credits go into copies of those full-width lines; '%0' switches to palette 0 (PAGE UP/DOWN are 1).
SFONT = 'OPT/SFONT.DAT'
SCREENS = (('OPT/ERR', ps1_screens.ERR, None),     # memory card messages: white text
           ('OPT/EDIT', ps1_screens.EDIT, 1),   # rule editor: outlined text
           ('OPT/AAA', ps1_screens.aaa, None),  # Act Against AIDS message page
           ('OP/LOGO1', ps1_screens.aids_card, None))  # Act Against AIDS attract card
# {archive: (PAT entry, lines or a function of the original PAT and TBL giving them, outlines)}; the TBL is the
# entry after its PAT
ARCHIVE_SCREENS = {'GM/MENU.DAT': ((0, ps1_screens.pick_rival, None),
                                   (2, ps1_screens.wallpaper, None), (10, ps1_screens.mode_select, None),
                                   (24, lambda p, t: ps1_screens.wallpaper(p, t)[:1] + ps1_screens.LEVEL[1:],
                                    ps1_screens.LEVEL_OUTLINE)),
                   'GM/OVER.DAT': ((0, ps1_screens.continue_prompt, None), (5, ps1_screens.record_modes, None)),
                   'OP/DEMO.DAT': ((20, ps1_screens.tutorial_titles, None),
                                   (24, lambda p, t: ps1_screens.tutorial_here(p, t, 0, ((56, 16),)), None),
                                   (26, lambda p, t: ps1_screens.tutorial_here(p, t, 2, ((24, 40), (88, 24))), None),
                                   (28, ps1_screens.tutorial_allclear, None)),
                   'GM/GAME.DAT': ((0, ps1_screens.PAUSE, None),),
                   'OP/END.DAT': ((0, ps1_screens.end_bad_top, None), (2, ps1_screens.end_bad_tower, None))}
ARCHIVE_SPRITES = {'GM/MENU.DAT': ((4, lambda d: ps1_screens.here(d, 3, 3, 0xa)),     # Nomi portraits: tower,
                                   (8, lambda d: ps1_screens.here(d, 9, 7, 0xc)),     # Tsuu select palette
                                   (9, ps1_screens.start), (22, ps1_screens.rule_select),
                                   (26, ps1_screens.level_cards)),    # {archive: (SPR entry, function of it)}
                   'GM/GAME.DAT': tuple((k, lambda d, k=k: ps1_screens.game_texts(d, k)) for k in (2, 5, 6, 14)),
                   'OP/DEMO.DAT': ((19, ps1_screens.title_logo), (31, ps1_screens.title_stamp)),
                   'GM/FACE.DAT': ((3, ps1_screens.nomi_face),),
                   'GM/CHR.DAT': ((3, ps1_screens.nomi_chr),)}
OPTION_LISTS = (0x78a80, 0x78cf0)
CREDIT_ROW, CREDIT_COL, CREDIT_RED = 24, 28, 5      # 5: the red of the circle button glyph
# STORY DEMO (OPTION 2 record y/max/value at 0x80098a10, not saved): OFF / SUBTITLES / SPEAKER / SIGNS ONLY
# instead of OFF / ON, as on Saturn. The skit callers test it for non-zero, the subtitle hooks for 1 and 2.
STORY_MAX = 0x80098a12
STORY_LISTS = (0x80098620, 0x80098630)      # the OFF / ON text lists (8-byte records; ffffffff ends a list)
STORY_SHOW = 0x80053138                     # lbu v0,3(s0), then one of the two lists for 0 or 1, none else
STORY_SHOWN = 0x80053170                    # jal: draws the list in a0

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


def apply_text(exe, font_size):
    """8x16 engine, Spleen font over KANJI.DAT (same size), English tutorial scripts; returns the new font file"""
    for off, old, new in ENGINE:
        assert struct.unpack_from('<I', exe, off)[0] == old, 'engine word at 0x%x' % off
        struct.pack_into('<I', exe, off, new)
    fnt = bytearray(font_size)
    for code, rows in font.font().items():
        fnt[code * 32:code * 32 + 16] = rows
    at = TUT_AT
    for (off, start), part in zip(TUT_REFS, script_en.DISC_TUTORIALS):
        assert struct.unpack_from('<II', exe, off) == lui_addiu_v0(start), 'tutorial pointer at 0x%x' % off
        rebuilt = text.rebuild_tut_script(exe, start - RAM, part, at, RAM, '<')
        assert at + len(rebuilt) <= TUT_END, 'English tutorial scripts do not fit'
        exe[at:at + len(rebuilt)] = rebuilt
        struct.pack_into('<II', exe, off, *lui_addiu_v0(RAM + at))
        at += len(rebuilt)
    return bytes(fnt), at


def apply_credits(exe, sfont, at):
    """the icons and '.' into SFONT.DAT, the credit lines at `at` (exe offset); returns the new SFONT.DAT
    and the offset after the lines"""
    img = bytearray(sfont)
    glyphs = (*menu_credits.ICONS, menu_credits.DOT)
    for k, icon in enumerate(glyphs):
        x0 = (0x94 + k & 0x1f) * 8
        for y, row in enumerate(menu_credits.pixels(icon, CREDIT_RED if k == 2 else menu_credits.FILL)):
            o = 4 + (8 + y) * 120 + x0 // 2
            assert not any(img[o:o + 4]), 'SFONT.DAT glyph 0x%x is in use' % (0x94 + k)
            img[o:o + 4] = bytes(row[x] | row[x + 1] << 4 for x in range(0, 8, 2))
    ver = versions.VERSIONS['ps1'].upper().replace('.', 'h').encode('ascii').ljust(10)
    assert len(ver) == 10, 'PS1 version string too long'
    tags = (ver, *(b'efg'[k:k + 1] + h.ljust(9) for k, h in enumerate(menu_credits.HANDLES)))
    seen, n = {}, 0
    for lst in OPTION_LISTS:
        for e in range(lst, exe.index(b'\xff\xff\xff\xff', lst), 8):
            k = exe[e + 3] - (CREDIT_ROW - 1)
            if 0 <= k < 4:
                src = struct.unpack_from('<I', exe, e + 4)[0] - RAM
                line = bytes(exe[src:src + 36])
                assert line[CREDIT_COL - 2:] == b' ' * 10, 'OPTION line at 0x%x is not free from column 28' % src
                new = line[:CREDIT_COL - 2] + b'%0' + tags[k] + b'\0'
                if new not in seen:
                    assert at + len(new) <= TUT_END, 'credit lines: no room'
                    exe[at:at + len(new)] = new
                    seen[new], at = at, at + len(new)
                struct.pack_into('<I', exe, e + 4, RAM + seen[new])
                n += 1
    assert n == 8, 'expected rows 23-26 on both OPTION pages'
    return bytes(img), at


def apply_subtitles(exe, fnt, at, tail):
    """the cutscene subtitle hooks after the credit lines (which end at `at`), their font into KANJI.DAT, and
    `tail` (the one cue block too big for its script) after the font's scratch; returns KANJI.DAT"""
    code_at, code, patches = ps1_subs.hooks()
    assert at <= code_at and code_at + len(code) <= TUT_END, 'subtitle hooks: no room'
    exe[code_at:code_at + len(code)] = code
    for ram, old, new in patches:
        assert struct.unpack_from('<I', exe, ram - RAM)[0] == old, 'subtitle patch at 0x%x' % ram
        struct.pack_into('<I', exe, ram - RAM, new)
    fnt = bytearray(fnt)
    ps1_subs.put_font(fnt)
    assert not any(fnt[ps1_subs.SCRATCH_END:]) and len(tail) <= len(fnt) - ps1_subs.SCRATCH_END, 'KANJI.DAT tail'
    fnt[ps1_subs.SCRATCH_END:ps1_subs.SCRATCH_END + len(tail)] = tail
    return bytes(fnt), code_at + len(code)


def apply_story(exe, at):
    """the four STORY DEMO value lists (16 bytes each) at `at` (exe offset), the value picker replaced by
    lists + 16 * value"""
    assert exe[STORY_MAX - RAM] == 1, 'STORY DEMO max'
    exe[STORY_MAX - RAM] = len(STORY_VALUES) - 1
    old = [exe[a - RAM:a - RAM + 16] for a in STORY_LISTS]          # value record, end record
    assert all(o[:4] == bytes([0, k ^ 1, 0x18, 0x0a]) and o[8:12] == b'\xff' * 4 for k, o in enumerate(old))
    at += -at % 4
    lists, strings = at, at + 16 * len(STORY_VALUES)
    for k, v in enumerate(STORY_VALUES):
        text = RAM + strings + 11 * k
        exe[text - RAM:text - RAM + 11] = v.ljust(10) + b'\0'      # padded: no value leaves letters behind
        lst = lists + 16 * k
        exe[lst:lst + 16] = old[min(k, 1)][:4] + struct.pack('<I', text) + old[0][8:]
    end = strings + 11 * len(STORY_VALUES)
    assert end <= TUT_END, 'STORY DEMO values: no room'
    a = ps1_mips.Asm(STORY_SHOW)
    a.lbu('v0', 3, 's0'); a.la('a0', RAM + lists); a.sll('v0', 'v0', 4); a.j(STORY_SHOWN); a.addu('a0', 'a0', 'v0')
    assert struct.unpack_from('<I', exe, STORY_SHOW - RAM)[0] == 0x92020003, 'STORY DEMO picker'
    for k, w in enumerate(a.words()):
        struct.pack_into('<I', exe, STORY_SHOW - RAM + 4 * k, w)


def build(src_bin, *, bot=False):
    """{disc file name: new contents} (or when bot=True, also includes '_extra_files' key?
    No: returns {disc file name: new contents}, and ps1_bot.apply(exe) populates extra_files via build_with_extras)"""
    files, _ = build_with_extras(src_bin, bot=bot)
    return files


def build_with_extras(src_bin, *, bot=False):
    """({disc file name: new contents}, extra_files [(name, lba, bytes), ...])"""
    with open(src_bin, 'rb') as f:
        entries = ps1_iso.parse_iso(f)
        exe = bytearray(ps1_iso.read_file(f, EXE, entries))
        sfont = ps1_iso.read_file(f, SFONT, entries)
        screens = {}
        for name, lines, outline in SCREENS:
            pat, tbl = ps1_iso.read_file(f, name + '.PAT', entries), ps1_iso.read_file(f, name + '.TBL', entries)
            pat, tbl = ps1_screens.apply(pat, tbl, lines(pat, tbl) if callable(lines) else lines, outline)
            screens.update({name + '.PAT': pat, name + '.TBL': tbl})
        for name in {**ARCHIVE_SCREENS, **ARCHIVE_SPRITES}:
            arc = ps1_iso.read_file(f, name, entries)
            new = {k: fn(ps1_lz.entry(arc, k)) for k, fn in ARCHIVE_SPRITES.get(name, ())}
            for k, lines, outline in ARCHIVE_SCREENS.get(name, ()):
                pat, tbl = ps1_lz.entry(arc, k), ps1_lz.entry(arc, k + 1)
                new[k], new[k + 1] = ps1_screens.apply(pat, tbl, lines(pat, tbl) if callable(lines) else lines, outline)
            screens[name] = ps1_lz.repack(arc, new)
        screens['OPT/HUTUU.SPR'], screens['OPT/OP_PUYO.SPR'] = ps1_screens.apply_opt_sprites(
            ps1_iso.read_file(f, 'OPT/HUTUU.SPR', entries), ps1_iso.read_file(f, 'OPT/OP_PUYO.SPR', entries))
        screens[ps1_screens.EFFECT01] = ps1_screens.thirty_minutes(ps1_iso.read_file(f, ps1_screens.EFFECT01, entries))
        screens['MJB.DAT'] = ps1_screens.mjb_chain(ps1_iso.read_file(f, 'MJB.DAT', entries))
        screens['GM/ALLFACE.DAT'] = ps1_screens.nomi_allface(ps1_iso.read_file(f, 'GM/ALLFACE.DAT', entries))
        fld = ps1_iso.read_file(f, 'SHOW/SHOW.FLD', entries)
        show_ents = ps1_screens.show_unpack(fld)
        ps1_credits.apply_ents(show_ents)
        ps1_screens.show_skit_art(show_ents)
        tail = b''
        for entry, lines in SUBTITLES.items():
            show_ents[entry], t = ps1_subs.append(show_ents[entry], lines)
            assert not (t and tail), 'shortcut: one cue block fits KANJI.DAT\'s tail; a second needs an offset in the marker'
            tail = tail or t
        screens['SHOW/SHOW.FLD'] = ps1_screens.show_pack(show_ents, len(fld))
    apply_strings(exe)
    fnt, at = apply_text(exe, entries[FONT_FILE]['size'])
    sf, at = apply_credits(exe, sfont, at)
    fnt, at = apply_subtitles(exe, fnt, at, tail)
    apply_story(exe, at)
    extra_files = ps1_bot.apply(exe) if bot else []
    return {EXE: bytes(exe), FONT_FILE: fnt, SFONT: sf, **screens}, extra_files
