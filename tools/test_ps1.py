#!/usr/bin/env python3
"""Stdlib-only test for the PlayStation build: usage test_ps1.py [ORIGINAL_BIN]

The Form 1 encoder must reproduce original sectors bit for bit; the build may change only the
sectors of the files it replaces (which must read back) and the movie and license sectors; the
English tutorial scripts must chain from their new pointers."""
import os, shutil, struct, sys, tempfile

class BlockPIL:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'PIL' or fullname.startswith('PIL.'):
            raise ImportError('Pillow blocked: runtime builder must be stdlib-only')

sys.meta_path.insert(0, BlockPIL())
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import make_puyopuy2e_ps1 as builder
import font, movie_subs, ps1_bot, ps1_build, ps1_credits, ps1_iso, ps1_lz, ps1_mips, ps1_screens, ps1_subs
from ps1_sdk import gen_bindings, hawk as ps1_hawk, hooks as ps1_hooks, mips_sim, toolchain as ps1_tc
from cdrom import SECTOR_RAW
from subtitles import lanes, STORY_VALUES

# Two-byte copies can overlap, and only the short distance encoding saves a byte.
assert ps1_lz.compress(b'aaa') == b'\x01a\x81'
for distance in (31, 32):
    raw = bytes(range(distance)) + b'\x00\x01'
    packed = ps1_lz.compress(raw)
    assert packed.endswith(b'\x9f' if distance == 31 else b'\x00\x01')
    assert ps1_lz.decompress(packed) == raw

# 0. the hook assembler (expected words checked against capstone); a register used right after its load raises
a = ps1_mips.Asm(0x80062224)
a.jal(0x8006fd38); a.jr('ra'); a.ori('v0', 'zero', 4); a.sltiu('v0', 'v0', 0x20)
a.addiu('v0', 'v0', 0x200); a.label('x'); a.bne('v0', 'zero', 'x'); a.sw('ra', -4, 'sp')
a.lw('ra', 0x10, 'sp'); a.sll('t0', 't1', 2); a.move('a0', 's1'); a.la('t0', 0x8011821c)
a.beq('zero', 'zero', 'y'); a.label('y'); a.bgez('a0', 'x'); a.j(0x8007fe58); a.li('t3', 0x12345678)
assert a.words() == [0x0c01bf4e, 0x03e00008, 0x34020004, 0x2c420020, 0x24420200, 0x1440ffff, 0xafbffffc,
                     0x8fbf0010, 0x00094080, 0x02202021, 0x3c088012, 0x2508821c, 0x10000000, 0x0481fff7,
                     0x0801ff96, 0x3c0b1234, 0x356b5678], [hex(w) for w in a.words()]
try:
    a.lw('t0', 0, 'sp'); a.addu('t1', 't0', 't0')
    raise SystemExit('FAIL ps1_mips: load delay not caught')
except AssertionError:
    pass
print('PASS ps1_mips encodings')

src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'ps1', builder.ORIG_NAME)
DATA = ps1_iso.DATA
builder.verify_disc(src)

with open(src, 'rb') as f:
    entries = ps1_iso.parse_iso(f)
    exe = entries[ps1_build.EXE]
    # 1. the encoder reproduces original Form 1 sectors (of the system area 0-15, only the license sector)
    checked = [ps1_iso.LICENSE_LBA, *range(16, exe['lba'] + exe['sectors'])]
    for lba in checked:
        f.seek(lba * SECTOR_RAW)
        raw = f.read(SECTOR_RAW)
        assert ps1_iso.encode_form1_sector(raw, raw[DATA:DATA + 2048]) == raw, 'encoder differs at LBA %d' % lba
print('PASS Form 1 encoder reproduces %d original sectors' % len(checked))

repl = ps1_build.build(src)
# The exposed tower must reach the rim without a gap where the Japanese text was.
ending = repl['OP/END.DAT']
tower = ps1_screens.map_img(ps1_lz.entry(ending, 2), ps1_lz.entry(ending, 3), 0)
for y in range(110, 132):
    left = max(310, 315 - (y - 110) // 2)
    assert max(tower[y][left:]) <= 6, ('tower gap', y)  # Sky and lettering use indices 7 and up.
movie_files = repl.copy()
sectors = movie_subs.prepare(src, movie_files)
allowed = {ps1_iso.LICENSE_LBA, *range(movie_subs.FIRST_SECTOR, movie_subs.FIRST_SECTOR + 8)}
for name in repl:
    e = entries[name]
    allowed |= set(range(e['lba'], e['lba'] + e['sectors']))
with tempfile.TemporaryDirectory() as tmp:
    out = os.path.join(tmp, 'out.bin')
    builder.build_bin(src, out)
    with open(src, 'rb') as a, open(out, 'rb') as b:
        assert os.path.getsize(src) == os.path.getsize(out)
        changed = []
        lba = 0
        while True:
            x, y = a.read(SECTOR_RAW * 256), b.read(SECTOR_RAW * 256)
            if not x:
                break
            if x != y:
                for i in range(0, len(x), SECTOR_RAW):
                    if x[i:i + SECTOR_RAW] != y[i:i + SECTOR_RAW]:
                        changed.append(lba + i // SECTOR_RAW)
            lba += 256
        assert changed and set(changed) <= allowed, 'unexpected sectors changed: %s' % changed[:8]
        out_entries = ps1_iso.parse_iso(b)
        assert ps1_bot.BOT_FILE_NAME not in out_entries, 'default PS1 build must not include PUYOBOT.BIN'
        b.seek(movie_subs.FIRST_SECTOR * SECTOR_RAW)
        assert b.read(len(sectors)) == sectors
        for name in movie_files:
            assert ps1_iso.read_file(b, name, out_entries) == movie_files[name], '%s does not read back' % name
        b.seek(ps1_iso.LICENSE_LBA * SECTOR_RAW + DATA)
        assert b.read(2048) == ps1_iso.US_LICENSE, 'license sector is not NTSC-U'
    # Manual JP builds keep the original license, including on a compatible shorter disc.
    modified = os.path.join(tmp, 'modified.bin')
    shutil.copyfile(src, modified)
    last = max(e['lba'] + e['sectors'] for e in entries.values())
    with open(modified, 'r+b') as f:
        f.seek(-1, 2)
        old = f.read(1)
        f.seek(-1, 2)
        f.write(bytes([old[0] ^ 1]))
    def rejects(size, override, error):
        os.truncate(modified, size)
        try:
            builder.build_bin(modified, out, allow_modified=override)
        except (SystemExit, ValueError) as exc:
            assert error in str(exc), exc
        else:
            raise AssertionError('accepted incompatible disc')
    rejects(builder.ORIG_SIZE, False, 'CRC32')
    with open(modified, 'ab') as f:
        f.write(b'X' * SECTOR_RAW)
    builder.build_bin(modified, out, allow_modified=True)
    with open(out, 'rb') as f:
        f.seek(builder.ORIG_SIZE)
        assert f.read() == b'X' * SECTOR_RAW
    rejects(builder.ORIG_SIZE - 1, True, 'complete sectors')
    rejects(last * SECTOR_RAW, False, 'Rev 1')
    builder.build_bin(modified, out, 'jp', allow_modified=True)
    assert os.path.getsize(out) == last * SECTOR_RAW
    with open(src, 'rb') as a, open(out, 'rb') as b:
        a.seek(ps1_iso.LICENSE_LBA * SECTOR_RAW)
        b.seek(ps1_iso.LICENSE_LBA * SECTOR_RAW)
        assert a.read(SECTOR_RAW) == b.read(SECTOR_RAW)
    rejects((last - 1) * SECTOR_RAW, True, 'extends past')
print('PASS source checks, modified disc size and original JP license')
new = repl[ps1_build.EXE]
print('PASS build: %d sectors changed (%s, NTSC-U license), the files read back' % (len(changed), ', '.join(repl)))

# 2. the English tutorial scripts, followed from their new pointers
for (off, _), want in zip(ps1_build.TUT_REFS, (9, 3)):
    hi, lo = struct.unpack_from('<II', new, off)
    p = ((hi & 0xffff) << 16) + ((lo & 0xffff) ^ 0x8000) - 0x8000 - ps1_build.RAM
    pages = 0
    while new[p + 1] != 0x0a:                       # op 0a ends the script
        assert ps1_build.TUT_AT <= p < ps1_build.TUT_END, 'script outside the profile area at 0x%x' % p
        if new[p + 1] == 0x03:                      # a page: resume address, then words up to ffff
            resume = struct.unpack_from('<I', new, p + 2)[0] - ps1_build.RAM
            end = p + 6
            while struct.unpack_from('<H', new, end)[0] != 0xffff:
                end += 2
            assert resume == end + 2, 'page at 0x%x does not resume after its end' % p
            pages, p = pages + 1, resume
        else:
            p += 4 if new[p + 1] == 0x0d else 2
    assert pages == want, 'tutorial script at 0x%x: %d pages' % (off, pages)
print('PASS text: 12 English tutorial pages in 2 scripts')

# 3. screens: every line's pixels, read through the map cells, show its text (the circle tile aside);
# every cell no line clears still shows its original 16x16 pixels (the art repack)
win = lambda p, c, x, y: p[4 + ((c >> 8) + 240 * (c & 1) + y) * 120 + ((c & 0xfe) + x) // 2] >> 4 * (x & 1) & 15
with open(src, 'rb') as f:
    checks = []
    for name, screens, outline in ps1_build.SCREENS:
        opat, otbl = ps1_iso.read_file(f, name + '.PAT', entries), ps1_iso.read_file(f, name + '.TBL', entries)
        checks.append((name, opat, otbl, repl[name + '.PAT'], repl[name + '.TBL'],
                       screens(opat, otbl) if callable(screens) else screens, outline))
    for name, specs in ps1_build.ARCHIVE_SCREENS.items():
        old = ps1_iso.read_file(f, name, entries)
        for k, lines, outline in specs:
            opat, otbl = ps1_lz.entry(old, k), ps1_lz.entry(old, k + 1)
            checks.append(('%s %d' % (name, k), opat, otbl, ps1_lz.entry(repl[name], k), ps1_lz.entry(repl[name], k + 1),
                           lines(opat, otbl) if callable(lines) else lines, outline))
    oents0, nents0 = ps1_screens.show_unpack(ps1_iso.read_file(f, 'SHOW/SHOW.FLD', entries)), ps1_screens.show_unpack(repl['SHOW/SHOW.FLD'])
    e0, f0 = ps1_credits.ENDINGS[0]
    oarc0, narc0 = oents0[e0], nents0[e0]
    for i, page in enumerate(ps1_credits.PAGES):
        k = f0 + 2 * i
        opat, otbl = ps1_lz.entry(oarc0, k), ps1_lz.entry(oarc0, k + 1)
        _, _, h = ps1_screens.maps(otbl)[0]
        checks.append(('SHOW.FLD %d/%d' % (e0, k), opat, otbl, ps1_lz.entry(narc0, k), ps1_lz.entry(narc0, k + 1),
                       [ps1_credits.page_lines(page, h)], 1))
for name, opat, otbl, pat, tbl, screens, outline in checks:
    outlines = outline if isinstance(outline, list) else [outline] * len(screens)
    whole = not any(oo and isinstance(t, str) and yy % 16
                    for ls, oo in zip(screens, outlines) for _, yy, t, _ in ls)
    height = 16 * ((struct.unpack_from('<I', pat)[0] + 14) // 15)
    if name.startswith('SHOW.FLD'):
        assert height <= ps1_screens.HALF, (name, 'credit PAT exceeds 240-px VRAM slot', height)
        page_img = ps1_screens.map_img(pat, tbl, 0)
        assert all(x > 0 and row[x - 1] and x + 1 < len(row) and row[x + 1]
                   for row in page_img for x, v in enumerate(row) if v == 15), (name, 'credit outline clipped')
    for (off, w, h), lines, outline in zip(ps1_screens.maps(tbl), screens, outlines):
        cells = struct.unpack_from('<%dH' % (w * h), tbl, off)
        assert all(c & 0xfe <= 224 and (c >> 8) + 16 + 240 * (c & 1) <= height for c in cells if c & 0xff != 0xff), name
        ocells = struct.unpack_from('<%dH' % (w * h), otbl, off)
        cleared = set().union(*(ps1_screens.covered(*line) for line in lines))
        assert all(cells[i] == ocells[i] if ocells[i] & 0xff == 0xff else win(pat, cells[i], x, y) == win(opat, ocells[i], x, y)
                   for i in range(w * h) if divmod(i, w) not in cleared for y in range(16) for x in range(16)), (name, 'art moved wrong')
        px = lambda x, y: win(pat, cells[y // 16 * w + x // 16], x % 16, y % 16)
        for x, y, text, line_w in lines:
            if not isinstance(text, str):
                assert all(px(x + i, y + j) == v for j, row in enumerate(text) for i, v in enumerate(row)), name
                continue
            clean = text.replace('○', ' ')
            img = ps1_screens.text_img(ps1_screens._line_text(x, clean, line_w, w, outline, whole), outline) if outline and whole else ps1_screens._strip_img(clean, outline)
            for k, ch in enumerate(text):
                if '○' not in text[k - 1:k + 1]:
                    assert all(px(x + 8 * k + i, y + j) == img[j][8 * k + i] for j in range(16) for i in range(8)), \
                        (name, text, k)
    print('PASS %s: every line shows its text, the art is kept' % name)

for code in range(0x20, 0x7f):
    ch = chr(code)
    raw, out = font.line_img(ch), ps1_screens.text_img(ch + ' ', 1)
    assert sum(v == 15 for r in raw for v in r) == sum(v == 15 for r in out for v in r), ('ink clipped', ch)
    assert all(x > 0 and r[x - 1] and x + 1 < len(r) and r[x + 1] for r in out for x, v in enumerate(r) if v == 15), \
        ('outline clipped', ch)
print('PASS text_img: all 95 printable ASCII glyphs keep full ink and left/right outlines')

# 4. OPT sprites: records keep their place and size, the AAA item keeps both hearts, the text is drawn
with open(src, 'rb') as f:
    ohut, oop = (ps1_iso.read_file(f, 'OPT/' + n, entries) for n in ('HUTUU.SPR', 'OP_PUYO.SPR'))
hut, op = repl['OPT/HUTUU.SPR'], repl['OPT/OP_PUYO.SPR']
for old, new in ((ohut, hut), (oop, op)):
    assert ps1_screens.spr_records(old) == ps1_screens.spr_records(new) and len(old) == len(new), 'sprite records moved'
rec = ps1_screens.spr_records(op)
a, b = ps1_screens.spr_get(oop, rec[4]), ps1_screens.spr_get(op, rec[4])
end = 16 + 8 * len(ps1_screens.AAA_ITEM) + 1
assert all(r[:16] == s[:16] and r[192:] == s[end:end + 16] for r, s in zip(a, b)), 'AAA hearts lost'
checks = [(hut, k, w, None, 0) for k, w in enumerate(ps1_screens.HARDNESS)] + \
         [(op, 3, w, 0, y) for y, w in zip((0, 24), ps1_screens.VIDEOS)] + [(op, 4, ps1_screens.AAA_ITEM, 16, 0)]
for d, k, word, x, y in checks:
    img = ps1_screens.spr_get(d, ps1_screens.spr_records(d)[k])
    t = ps1_screens._placed_img(word, 1, len(img[0]))
    x = len(img[0]) - len(t[0]) if x is None else x       # None: right-aligned
    assert [r[x:x + len(t[0])] for r in img[y:y + 16]] == t, word
print('PASS OPT sprites: the nuisance values and OPTION items are English, the hearts kept')

# 5. archive sprites: only the records the English replaces change
# MENU: Nomi, START!, rule select, level cards; GAME: the match texts
expected = {'GM/MENU.DAT': {4: {3}, 8: {9}, 9: {0}, 22: {0, 1, 2, 3, 4, 5, 6, 7}, 26: {0, 1, 2, 3, 4, 5}},
            'GM/GAME.DAT': {2: set(range(15)), 5: set(range(14)), 6: set(range(10, 20)), 14: {9, 10, *range(18, 28)}},
            'OP/DEMO.DAT': {31: {0}}, 'GM/FACE.DAT': {3: {3}}, 'GM/CHR.DAT': {3: {4, 5}}}
for name, specs in ps1_build.ARCHIVE_SPRITES.items():
    with open(src, 'rb') as f:
        old = ps1_iso.read_file(f, name, entries)
    records = ps1_screens.face_records if name == 'GM/FACE.DAT' else ps1_screens.spr_records
    for k, _ in specs:
        o, n = ps1_lz.entry(old, k), ps1_lz.entry(repl[name], k)
        if (name, k) == ('OP/DEMO.DAT', 19):        # groups 0-4 repacked; groups 5-8 (通 + green puyos) untouched
            assert len(o) == len(n) and o[0x104:0x1f4] == n[0x104:0x1f4] and o[0x0df4:] == n[0x0df4:], (name, k)
            orecs, nrecs = records(o), records(n)
            assert len(orecs) == len(nrecs), (name, k)
            assert all(not any(v for r in ps1_screens.spr_get(n, nrecs[i]) for v in r) for i in (8, 9, 10)), (name, k)
            used = set()
            for p in range(4, 0x1e4, 16):
                w, h, u, v = n[p:p + 4]
                if not w:
                    continue
                assert u + w <= 240 and v + h <= 80, (name, k, p, w, h, u, v)
                if p not in (0x0a4, 0x0c4, 0x0e4):
                    box = {(u + x, v + y) for y in range(h) for x in range(w)}
                    assert not (used & box), (name, k, 'VRAM overlap at', hex(p))
                    used |= box
            continue
        recs = records(o)
        assert recs == records(n) and len(o) == len(n), (name, k)
        changed = {i for i, r in enumerate(recs) if ps1_screens.spr_get(o, r) != ps1_screens.spr_get(n, r)}
        assert changed == expected[name][k], (name, k, changed)
        if name == 'GM/MENU.DAT' and k in (4, 8):
            index, fill, arrow = (3, 3, 8) if k == 4 else (9, 7, 5)
            portrait = ps1_screens.spr_get(n, recs[index])
            assert portrait[17][2:22] == [fill] * 9 + [1, 1] + [fill] * 9
            assert portrait[18][2:22] == [fill] * 8 + [1, arrow, 1] + [fill] * 9
with open(src, 'rb') as f:
    oaf = ps1_iso.read_file(f, 'GM/ALLFACE.DAT', entries)
    omjb = ps1_iso.read_file(f, 'MJB.DAT', entries)
naf = repl['GM/ALLFACE.DAT']
assert len(oaf) == len(naf) and [k for k in range(38) if oaf[k * 2240:(k + 1) * 2240] != naf[k * 2240:(k + 1) * 2240]] == [3]
import labels
nmjb = repl['MJB.DAT']
assert len(omjb) == len(nmjb)
mjb_diff = [i for i in range(len(omjb)) if omjb[i] != nmjb[i]]
assert mjb_diff and all(0 <= (i - 4) % 128 < 12 and 72 <= (i - 4) // 128 < 80 for i in mjb_diff), 'MJB.DAT changed outside 24x8 CHAIN'
assert [[nmjb[4 + (72 + y) * 128 + x // 2] >> 4 * (x & 1) & 15 for x in range(24)] for y in range(8)] == labels.chain_img()
print('PASS archive sprites + MJB.DAT CHAIN: only the records with Japanese text replaced')

# 6. SHOW/SHOW.FLD: skit signs/captions/SFX + 5 staff rolls replaced, zero VRAM overlap
with open(src, 'rb') as f:
    ofld = ps1_iso.read_file(f, 'SHOW/SHOW.FLD', entries)
nfld = repl['SHOW/SHOW.FLD']
assert len(ofld) == len(nfld)
oents, nents = ps1_screens.show_unpack(ofld), ps1_screens.show_unpack(nfld)
changed_ents = {i for i in range(158) if oents[i] != nents[i]}
import subtitles_ps1
SUBTITLES = subtitles_ps1.SUBTITLES
assert set(SUBTITLES) == set(range(0, 156, 2)) and all(SUBTITLES.values())
assert changed_ents == {8, 9, 15, 42, 43, 46, 47, 61, 69, 71, 73, 91, 107, 143, 149, 151, 153, 155, 157} | set(subtitles_ps1.SUBTITLES), changed_ents
# Check script edits independently of the subtitle suffix, including entries with both.
scripts = {e: oents[e] for e in {8, 42, 46} | set(subtitles_ps1.SUBTITLES)}
for e, old, new in [(8, '01091e7800', '01091eee00'), (8, '03a0cf0100010000', '03a0cf01f0000000'),
                    (42, 'c0ffc0ff0937', 'a0ffc0ff0937'), (42, 'c0ffe0ff0938', 'a0ffc0ff0938'),
                    (42, 'a0ffe0ff093a', 'a0ffc0ff093a'), (46, '0315cb01a6009e00', '0315cb0196009e00')]:
    assert scripts[e].count(bytes.fromhex(old)) == 1
    scripts[e] = scripts[e].replace(bytes.fromhex(old), bytes.fromhex(new))
in_kanji = []       # entries whose cue block does not fit after the script: an empty marker, the block in KANJI.DAT
for e, prefix in scripts.items():
    suffix = ps1_subs.block(subtitles_ps1.SUBTITLES[e]) if e in subtitles_ps1.SUBTITLES else b''
    if len(prefix) + len(suffix) > ps1_subs.SCRIPT_BUF:
        in_kanji.append(e)
        suffix = b'\0\0' + ps1_subs.MARK
    assert nents[e] == prefix + suffix, e
assert in_kanji == [154], in_kanji
show_expected = {9: {30, 31}, 15: {10}, 43: {55, 56, 57, 58}, 47: {36}, 61: {24}, 69: {15, 16},
                 71: {14, 15, 16, 17}, 73: {33, 34}, 91: {49, 50}, 107: {52, 53}, 143: {25}}
for entry, want in show_expected.items():
    od, nd = oents[entry], nents[entry]
    _, orecs = ps1_screens.show_sprites(od)
    _, nrecs = ps1_screens.show_sprites(nd)
    assert set(orecs) == set(nrecs), entry
    changed = {k for k in orecs if ps1_screens.spr_get(od, orecs[k][1:]) != ps1_screens.spr_get(nd, nrecs[k][1:])}
    assert changed == want, (entry, changed)
    # Check VRAM bounds and non-overlap on every texture page of the updated sprite set
    nc = struct.unpack_from('<I', nd, 4)[0]
    p, end, pages = 8 + 2 * nc, len(nd), {}
    while p + 20 <= end:
        idx, _, w, h, uv, tp, off = struct.unpack_from('<I4HII', nd, p)
        if off < p + 20 or off + w * h // 2 > len(nd):
            break
        u, v = uv & 0xff, uv >> 8
        assert u >= 4 and u % 4 == 0 and u + w <= 256 and v + h <= 256, (entry, idx, u, v, w, h)
        boxes = pages.setdefault(tp, [])
        assert not any(u < bu + bw and u + w > bu and v < bv + bh and v + h > bv for bu, bv, bw, bh in boxes), (entry, idx, 'VRAM overlap')
        boxes.append((u, v, w, h))
        end, p = min(end, off), p + 20
ref_roll = [ps1_lz.entry(narc0, k) for k in range(f0, f0 + 10)]
for entry, first in ps1_credits.ENDINGS:
    oarc, narc = oents[entry], nents[entry]
    n_sub = struct.unpack_from('<I', oarc)[0]
    changed_sub = {k for k in range(n_sub) if ps1_lz.entry(oarc, k) != ps1_lz.entry(narc, k)}
    expected_sub = set(range(first, first + 10)) | ({12} if entry == 155 else set())
    assert changed_sub == expected_sub, (entry, changed_sub)
    assert [ps1_lz.entry(narc, k) for k in range(first, first + 10)] == ref_roll, entry
    if entry == 155:                                        # ED_TUU Nomi: y=0..31 replaced, arrow/flea y=32..47 kept
        od, nd = ps1_lz.entry(oarc, 12), ps1_lz.entry(narc, 12)
        _, _, _, off = ps1_screens.show_sprites(od)[1][3]
        assert nd[off:off + 32 * 48] != od[off:off + 32 * 48]
        assert nd[off + 32 * 48:off + 48 * 48] == od[off + 32 * 48:off + 48 * 48]
print('PASS SHOW/SHOW.FLD: all skit signs/captions/SFX and 5 staff rolls verified (zero VRAM overlap)')

# 6b. EF/EFFECT01.SPR: the 30分経過 banner redrawn in place (header and palette kept; ink 15 on 0 only)
with open(src, 'rb') as f:
    old = ps1_iso.read_file(f, ps1_screens.EFFECT01, entries)
new = repl[ps1_screens.EFFECT01]
assert len(new) == len(old) and new[:0x64] == old[:0x64] and new != old
assert set(new[0x64:]) <= {0x00, 0x0f, 0xf0, 0xff}
print('PASS EF/EFFECT01.SPR: THIRTY MINUTES / LATER banner')

# 7. Decode all 74 PS1 skits and four voiced endings.
assert lanes([(0, 3), (1, 4), (3, 5)]) == [[(0, 3), (3, 5)], [(1, 4)]]
try:
    lanes([(0, 3), (1, 4), (2, 5)])
except AssertionError as error:
    assert 'more than two' in str(error)
else:
    raise AssertionError('accepted three simultaneous subtitles')
worst = min((ps1_subs.SCRIPT_BUF - len(ps1_subs.append(oents[e], lines)[0]), e) for e, lines in SUBTITLES.items())
for e, lines in SUBTITLES.items():
    blk = ps1_subs.block(lines)
    assert blk.endswith(ps1_subs.MARK) and struct.unpack_from('<H', blk, len(blk) - 4)[0] == len(blk), e
    cues = []
    for p in (2, struct.unpack_from('<H', blk)[0]):
        while struct.unpack_from('<H', blk, p)[0] != 0xffff:
            first, last, x2, y = struct.unpack_from('<HHBB', blk, p)
            text, speaker, _ = blk[p + 6:].split(b'\0', 2)
            cues.append((first, last, x2 * 2, y, text.decode(), speaker.decode() or text.decode()))
            p += 8 + len(text) + len(speaker)
        assert p + 2 in (struct.unpack_from('<H', blk)[0], len(blk) - 4), e
    clamp = lambda x, t: min(max(x, ps1_subs.width(t) // 2 + 4), 316 - ps1_subs.width(t) // 2)
    want = [(a, b, clamp(x, (s or [t])[0]) // 2 * 2, y, t, (s or [t])[0]) for a, b, (x, y), t, *s in lines]
    assert sorted(cues) == sorted(want), e
assert subtitles_ps1.R == ps1_subs.RESET
for e, lines in SUBTITLES.items():          # in a stacked pair each speaker keeps one line (top or bottom)
    ls = lanes(sorted(lines)) + [[]]
    under = {c[2] for c in ls[0] if any(t[0] < c[1] and c[0] < t[1] for t in ls[1])}
    assert not under & {c[2] for c in ls[1]}, 'entry %d: a speaker is stacked both above and below' % e
tops = sorted((e, l[0]) for e, lines in SUBTITLES.items() for l in lines if l[2][1] < ps1_subs.TOP)
assert tops == [(154, 4133), (154, 4296)], tops      # drawn at their own y in SUBTITLES mode: no SPEAKER variant
assert all(len(l) == 4 for l in SUBTITLES[154] if l[2][1] < ps1_subs.TOP)
print('PASS subtitles: %d entries decode back and fit their script buffer (tightest: entry %d, %d B spare)'
      % (len(SUBTITLES), worst[1], worst[0]))

# 8. the hooks' font and lane image match Saturn's caption pixels (one-line texts, ink and ring)
import saturn_cutscenes
def _pixels(img):
    pts = {(x, y, v) for y, row in enumerate(img) for x, v in enumerate(row) if v}
    x0, y0 = min(p[0] for p in pts), min(p[1] for p in pts)
    return {(x - x0, y - y0, v) for x, y, v in pts}
one = sorted({t for lines in SUBTITLES.values() for line in lines for t in line[3:] if '\n' not in t})
for t in one:
    assert _pixels(ps1_subs.raster(t)) == _pixels(saturn_cutscenes._subtitle_img(t, 15, 1)), t
kanji = bytearray(repl[ps1_build.FONT_FILE])
kanji[ps1_subs.FONT_AT:] = bytes(len(kanji) - ps1_subs.FONT_AT)
ps1_subs.put_font(kanji)
tail = ps1_subs.block(subtitles_ps1.SUBTITLES[in_kanji[0]])
kanji[ps1_subs.SCRATCH_END:ps1_subs.SCRATCH_END + len(tail)] = tail
assert kanji == repl[ps1_build.FONT_FILE], 'KANJI.DAT: the subtitle font and the cue block of entry %d' % in_kanji[0]
print('PASS subtitle font: %d one-line captions match Saturn pixel for pixel' % len(one))

# 9. STORY DEMO: the picker indexes four 16-byte lists, each pointing at its padded value
R, new = ps1_build.RAM, repl[ps1_build.EXE]
word = lambda a: struct.unpack_from('<I', new, a - R)[0]
assert new[ps1_build.STORY_MAX - R] == 3
hi_, lo_ = word(ps1_build.STORY_SHOW + 4) & 0xffff, word(ps1_build.STORY_SHOW + 8) & 0xffff
lists = (hi_ << 16) + (lo_ ^ 0x8000) - 0x8000
for k, v in enumerate(STORY_VALUES):
    s = word(lists + 16 * k + 4) - R
    assert new[s:s + 11] == v.ljust(10) + b'\0', (k, new[s:s + 11])
print('PASS STORY DEMO: %s' % ' / '.join(v.decode() for v in STORY_VALUES))

# 9b. Credits: version line + 3 handles in both OPTION lists and 4 custom glyphs in SFONT.DAT
import menu_credits, versions
ver_tag = versions.VERSIONS['ps1'].upper().replace('.', 'h').encode('ascii').ljust(10)
want_tags = (ver_tag, *(b'efg'[k:k + 1] + h.ljust(9) for k, h in enumerate(menu_credits.HANDLES)))
for lst in ps1_build.OPTION_LISTS:
    got = {}
    for e in range(lst, new.index(b'\xff\xff\xff\xff', lst), 8):
        k = new[e + 3] - (ps1_build.CREDIT_ROW - 1)
        if 0 <= k < 4:
            src_s = struct.unpack_from('<I', new, e + 4)[0] - R
            got[k] = new[src_s:new.index(0, src_s)]
    assert len(got) == 4 and all(got[k].endswith(b'%0' + want_tags[k]) for k in range(4)), got
sf = repl[ps1_build.SFONT]
for k, icon in enumerate((*menu_credits.ICONS, menu_credits.DOT)):
    x0 = (0x94 + k & 0x1f) * 8
    rows = menu_credits.pixels(icon, ps1_build.CREDIT_RED if k == 2 else menu_credits.FILL)
    for y, row in enumerate(rows):
        o = 4 + (8 + y) * 120 + x0 // 2
        assert sf[o:o + 4] == bytes(row[x] | row[x + 1] << 4 for x in range(0, 8, 2)), (k, y)
print('PASS credits: version %s + 3 handles and SFONT.DAT glyphs' % versions.VERSIONS['ps1'])

# 10. Reassemble the movie payload exactly as the STR ring delivers it.
assert len(sectors) == 8 * SECTOR_RAW
assert movie_files['KANJI.DAT'][:0x1c3c] == kanji[:0x1c3c]
payload = bytearray()
with open(src, 'rb') as f:
    f.seek(movie_subs.FIRST_SECTOR * SECTOR_RAW)
    for i in range(0, len(sectors), SECTOR_RAW):
        raw = f.read(SECTOR_RAW)
        patched = sectors[i:i + SECTOR_RAW]
        assert patched[:56] == raw[:56]
        assert ps1_iso.encode_form1_sector(raw, patched[24:2072]) == patched
        payload += patched[56:2072]
blob, atlas = movie_subs.pack(os.path.join(HERE, '..', 'text', 'advanced_techniques.tsv'))
assert payload == blob.ljust(movie_subs.CAPACITY, b'\0')
assert blob[:4] == b'MOV1'
events = []
for off in range(4, atlas, 12):
    picture, shift, panel, first, second, stop = struct.unpack_from('<HhhHHH', blob, off)
    if picture == 65535:
        break
    assert not stop and (first or not second)
    assert not events or events[-1] < picture
    events.append(picture)
    for ptr in (first, second):
        while ptr:
            assert off < ptr < atlas and ptr % 4 == 0
            x, y, glyph = struct.unpack_from('<HBB', blob, ptr)
            if x == 65535:
                break
            assert x < 320 and y + 14 <= 240 and atlas + 32 * (glyph + 1) <= len(blob)
            ptr += 4
assert picture == 65535 and events[0] == 1 and events[-1] <= 3271
print('PASS movie subtitles: %d events, %d bytes' % (len(events), len(blob)))

# 11. PS1 SDK bindings + in-game bot hooks (verified with pure-stdlib MIPS-I R3000A simulator) + --bot ISO round-trip
assert gen_bindings.sync(check_only=True) == 0, 'tools/ps1_sdk generated bindings out of sync'
bot_blob, bot_meta = ps1_bot.load_bot_payload()
stub_ram = ps1_bot.EXE_RAM_OFF + ps1_bot.STUB_FILE_START
stubs, saddrs = ps1_bot.assemble_hooks(stub_ram, bot_meta)
assert ps1_bot.STUB_FILE_START + len(stubs) <= ps1_bot.STUB_FILE_END

# 11a. Simulate boot_hook: calls cd_init, file_load("PUYOBOT.BIN", load_addr), zeroes BSS, calls BIOS A(0x44) FlushCache
mem = {}
bss0, bss_sz = bot_meta['bss_start'], bot_meta['bss_size']
for off in range(0, bss_sz, 4):
    for k in range(4):
        mem[bss0 + off + k] = 0xAA
loaded_args = []
def _mock_file_load(m, r):
    s = bytearray()
    p = r[4]
    while m.get(p, 0):
        s.append(m[p]); p += 1
    loaded_args.append((s.decode('ascii'), r[5]))
    return 1
res_boot = mips_sim.run_mips(
    stubs, stub_ram, start_pc=saddrs['boot'], mem=mem,
    mocks={ps1_bot.HOOK_BOOT_CD[2]: lambda m, r: 0, ps1_bot.FN_FILE_LOAD: _mock_file_load},
)
assert res_boot['exit'] == 'jr'
assert loaded_args == [(ps1_bot.BOT_FILE_NAME, bot_meta['load_addr'])], loaded_args
assert all(mem[bss0 + k] == 0 for k in range(bss_sz)), 'boot_hook did not zero entire BSS'
assert ('BIOS', 0xA0, 0x44) in res_boot['calls'], f'boot_hook missed BIOS FlushCache A(0x44): {res_boot["calls"]}'

# 11b. Simulate attract_hook & mode_sel_hook: call bot_on_attract then tail-jump bgm_stop / clear_tasks
res_att = mips_sim.run_mips(stubs, stub_ram, start_pc=saddrs['attract'])
assert res_att['exit'] == 'j' and res_att['dest'] == ps1_bot.HOOK_ATTRACT[2]
assert res_att['calls'][0][0] == bot_meta['entries']['bot_on_attract']
res_ms = mips_sim.run_mips(stubs, stub_ram, start_pc=saddrs['mode_sel'])
assert res_ms['exit'] == 'j' and res_ms['dest'] == ps1_bot.HOOK_MODE_SEL[2]
assert res_ms['calls'][0][0] == bot_meta['entries']['bot_on_attract']

# 11c. Simulate pair_hook: human (is_cpu=0) calls bot_on_pair_input & returns 0; CPU (is_cpu=1) skips bot & returns 1
res_hum = mips_sim.run_mips(
    stubs, stub_ram, start_pc=saddrs['pair'], regs={'a0': 0x800B460C},
    mocks={ps1_bot.HOOK_PAIR_CPU[2]: lambda m, r: 0},
)
assert res_hum['exit'] == 'jr' and res_hum['regs'][2] == 0
assert any(c[0] == bot_meta['entries']['bot_on_pair_input'] and c[1] == 0x800B460C for c in res_hum['calls'])

res_cpu = mips_sim.run_mips(
    stubs, stub_ram, start_pc=saddrs['pair'], regs={'a0': 0x800B470C},
    mocks={ps1_bot.HOOK_PAIR_CPU[2]: lambda m, r: 1},
)
assert res_cpu['exit'] == 'jr' and res_cpu['regs'][2] == 1
assert not any(c[0] == bot_meta['entries']['bot_on_pair_input'] for c in res_cpu['calls'])

# 11d. Simulate idle_hook: calls bot_on_frame_idle, preserves a0, tail-jumps DrawSync
res_idle = mips_sim.run_mips(stubs, stub_ram, start_pc=saddrs['idle'], regs={'a0': 0})
assert res_idle['exit'] == 'j' and res_idle['dest'] == ps1_bot.HOOK_DRAW_SYNC[2]
assert res_idle['calls'][0][0] == bot_meta['entries']['bot_on_frame_idle']
assert res_idle['calls'][-1] == ('TAIL', ps1_bot.HOOK_DRAW_SYNC[2], 0, res_idle['calls'][-1][3])

# 11e. Build --bot disc into temp dir: verify PUYOBOT.BIN, all 6 patched jal words, & exact changed sectors
with tempfile.TemporaryDirectory() as tmp:
    std_out = os.path.join(tmp, 'std.bin')
    bot_out = os.path.join(tmp, 'bot.bin')
    builder.build_bin(src, std_out, bot=False)
    builder.build_bin(src, bot_out, bot=True)
    assert os.path.getsize(bot_out) == os.path.getsize(src)
    with open(bot_out, 'rb') as bf:
        bents = ps1_iso.parse_iso(bf)
        assert ps1_bot.BOT_FILE_NAME in bents and bents[ps1_bot.BOT_FILE_NAME]['lba'] == ps1_bot.BOT_LBA
        assert ps1_iso.read_file(bf, ps1_bot.BOT_FILE_NAME, bents) == bot_blob
        bexe = ps1_iso.read_file(bf, ps1_build.EXE, bents)
        for (ram_addr, _, _), tgt in (
            (ps1_bot.HOOK_BOOT_CD,   saddrs['boot']),
            (ps1_bot.HOOK_CARD_SFX,  saddrs['card']),
            (ps1_bot.HOOK_ATTRACT,   saddrs['attract']),
            (ps1_bot.HOOK_MODE_SEL,  saddrs['mode_sel']),
            (ps1_bot.HOOK_PAIR_CPU,  saddrs['pair']),
            (ps1_bot.HOOK_DRAW_SYNC, saddrs['idle']),
        ):
            got_w = struct.unpack_from('<I', bexe, ram_addr - ps1_bot.EXE_RAM_OFF)[0]
            assert got_w == ps1_hooks.enc_jal(tgt), f'hook {ram_addr:#x}: {got_w:#010x} != {ps1_hooks.enc_jal(tgt):#010x}'
        # Root dir (LBA 22) + SLPS_005.30 sectors + PUYOBOT.BIN sectors are the ONLY sectors differing from std build
        bot_allowed = (
            {22}
            | set(range(entries[ps1_build.EXE]['lba'], entries[ps1_build.EXE]['lba'] + entries[ps1_build.EXE]['sectors']))
            | set(range(ps1_bot.BOT_LBA, ps1_bot.BOT_LBA + bents[ps1_bot.BOT_FILE_NAME]['sectors']))
        )
        bot_diff = set()
        with open(std_out, 'rb') as sf:
            bf.seek(0)
            lba = 0
            while True:
                x, y = sf.read(SECTOR_RAW * 256), bf.read(SECTOR_RAW * 256)
                if not x:
                    break
                if x != y:
                    for i in range(0, len(x), SECTOR_RAW):
                        if x[i:i + SECTOR_RAW] != y[i:i + SECTOR_RAW]:
                            bot_diff.add(lba + i // SECTOR_RAW)
                lba += 256
        assert bot_diff and bot_diff <= bot_allowed, f'unexpected --bot sectors: {sorted(bot_diff - bot_allowed)[:8]}'
        assert 22 in bot_diff and ps1_bot.BOT_LBA in bot_diff
        # Verify ps1_iso._insert_root_entries rejects LBA < 23 and overlapping file ranges
        for bad_lba, msg in ((22, 'overlaps ISO system/root'), (entries[ps1_build.EXE]['lba'], 'overlaps')):
            try:
                with open(bot_out, 'r+b') as rf:
                    ps1_iso._insert_root_entries(rf, [('BAD.BIN', bad_lba, b'\x00' * 16)], entries)
                raise AssertionError(f'_insert_root_entries accepted bad LBA {bad_lba}')
            except ValueError as exc:
                assert msg in str(exc), exc

# 11f. PS1 SDK unit & negative checks (mips_sim delay-slot load flush, ELF/R3000A gate, hawk/redux config)
# mips_sim: lw in jal delay slot must commit before mock reads $a0; lw $s0 in jr $ra delay slot before callee check
a_ds = ps1_mips.Asm(0x801F4000)
a_ds.addiu('sp', 'sp', -16)
a_ds.sw('ra', 12, 'sp')
a_ds.sw('s0', 8, 'sp')
a_ds.ori('s0', 'zero', 0x42)
a_ds.jal(0x80090000); a_ds.lw('a0', 0, 'a1')  # load $a0 in jal delay slot
a_ds.lw('ra', 12, 'sp')
a_ds.addiu('sp', 'sp', 16)
a_ds.jr('ra'); a_ds.lw('s0', -8, 'sp')        # restore $s0 in jr delay slot (after sp adjust)
ds_mem = {}
struct.pack_into('<I', (buf := bytearray(4)), 0, 0x12345678)
for k, b_val in enumerate(buf):
    ds_mem[0x80100000 + k] = b_val
seen_a0 = []
res_ds = mips_sim.run_mips(
    ps1_hooks.asm_bytes(a_ds), 0x801F4000, mem=ds_mem, regs={'a1': 0x80100000},
    mocks={0x80090000: lambda m, r: (seen_a0.append(r[4]) or 0)},
)
assert res_ds['exit'] == 'jr' and seen_a0 == [0x12345678], seen_a0

# toolchain: ELF R3000A header & illegal opcode checks
def _mk_mips_elf(flags=0, mach=8, endian=1):
    h = bytearray(52)
    h[:6] = bytes([0x7F, ord('E'), ord('L'), ord('F'), 1, endian])
    struct.pack_into('<H', h, 18, mach)
    struct.pack_into('<I', h, 36, flags)
    return bytes(h)
assert ps1_tc.check_elf_is_r3000(_mk_mips_elf(0)) == 0
for bad_elf in (_mk_mips_elf(0x10000000), _mk_mips_elf(0x00000002), _mk_mips_elf(0, mach=42), _mk_mips_elf(0, endian=2)):
    try:
        ps1_tc.check_elf_is_r3000(bad_elf)
        raise AssertionError('check_elf_is_r3000 accepted invalid ELF')
    except ValueError:
        pass
assert ps1_tc.check_no_illegal_r3000_opcodes(' 801f4000: c0000000  ll v0,0(a0)\n 801f4004: 46000000  add.s $f0,$f0,$f0\n')
assert not ps1_tc.check_no_illegal_r3000_opcodes(' 801f4000: 8c820000  lw v0,0(a0)\n 801f4004: 00431021  addu v0,v0,v1\n')

# hawk: tag validation, Nymashock core pinning, and fail-fast BIZHAWK_DIR / PCSX_REDUX_DIR
for bad_tag in ("a'b", 'a*b', '../x', ''):
    try:
        ps1_hawk._validate_tag(bad_tag)
        raise AssertionError(f'_validate_tag accepted {bad_tag!r}')
    except ValueError:
        pass
old_bh, old_rx = os.environ.get('BIZHAWK_DIR'), os.environ.get('PCSX_REDUX_DIR')
try:
    with tempfile.TemporaryDirectory() as td:
        fake_bh = os.path.join(td, 'EmuHawk.exe')
        fake_rx = os.path.join(td, 'pcsx-redux.exe')
        open(fake_bh, 'wb').close()
        open(fake_rx, 'wb').close()
        os.environ['BIZHAWK_DIR'] = td
        os.environ['PCSX_REDUX_DIR'] = td
        assert ps1_hawk._resolve_hawk() == (os.path.abspath(td), os.path.abspath(fake_bh))
        assert ps1_hawk._resolve_redux() == (os.path.abspath(td), os.path.abspath(fake_rx))
        cfg = ps1_hawk._build_cfg(td, os.path.join(td, 'sram'))
        assert cfg['PreferredCores']['PSX'] == 'Nymashock'
        assert any(p['Type'] == 'Save RAM' and p['System'] == 'PSX' for p in cfg['PathEntries']['Paths'])
        os.environ['BIZHAWK_DIR'] = os.path.join(td, 'missing')
        os.environ['PCSX_REDUX_DIR'] = os.path.join(td, 'missing')
        for fn in (ps1_hawk._resolve_hawk, ps1_hawk._resolve_redux):
            try:
                fn()
                raise AssertionError(f'{fn.__name__} accepted missing env dir')
            except SystemExit:
                pass
        # resolve_bios must fail fast on missing JP BIOS rather than silently falling back to US BIOS
        orig_bios = dict(ps1_hawk.BIOS)
        try:
            us_bios = os.path.join(td, 'SCPH-5501.bin')
            open(us_bios, 'wb').close()
            ps1_hawk.BIOS['jp'] = os.path.join(td, 'missing-5500.bin')
            ps1_hawk.BIOS['en'] = us_bios
            assert ps1_hawk.resolve_bios('en') == os.path.abspath(us_bios)
            try:
                ps1_hawk.resolve_bios('jp')
                raise AssertionError('resolve_bios silently fell back from missing JP BIOS to US BIOS')
            except SystemExit as exc:
                assert 'missing-5500.bin' in str(exc), exc
        finally:
            ps1_hawk.BIOS.clear()
            ps1_hawk.BIOS.update(orig_bios)
finally:
    for k, v in (('BIZHAWK_DIR', old_bh), ('PCSX_REDUX_DIR', old_rx)):
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v

print('PASS PS1 bot SDK: bindings, MIPS-I sims, toolchain/hawk/ISO gates, and --bot ISO round-trip')
