"""Advanced Techniques runtime subtitles. Coordinates use the original 320x240 picture."""
import csv
import struct
from functools import cache
from pathlib import Path

from font import small_text
from ps1_mips import Asm
import ps1_iso

DATA = 0x8014021c
CODE = 0x800e2f44
STATE = 0x8002c34c
RAM = 0x8001f800
CAPACITY = 8 * 2016
# Counts of words before each break. Keep wording in the cue sheet.
BREAKS = {23: (2,), 46: (3, 2, 2), 66: (3, 1, 1), 68: (2, 2, 2), 72: (3, 2, 1)}


def width(text):
    return len(small_text(text)) + 2


def lines(n, text, match):
    words = text.split()
    if n in BREAKS:
        result = []
        for count in BREAKS[n]:
            result.append(' '.join(words[:count]))
            words = words[count:]
        return result + [' '.join(words)]
    if not match:
        return [text]

    @cache
    def best(i):
        if i == len(words):
            return 0, []
        return min((5000 + (80 - width(s)) ** 2 + cost, [s] + rest)
                   for j in range(i + 1, len(words) + 1)
                   if width(s := ' '.join(words[i:j])) <= 80
                   for cost, rest in [best(j)])
    return best(0)[1]


def glyph(ch, color):
    # One 32-bit word per column. Transparent, outline, white, accent.
    if ch == '>':
        ink = {(x, y) for x in range(5) for y in range(12) if abs(y - 6) <= 2 - x // 2}
    elif ch == '•':
        ink = {(x, y) for x in range(1, 4) for y in range(4, 7)}
    else:
        ink = {(x, y) for x, col in enumerate(small_text(ch)) for y, v in enumerate(col) if v}
    assert ink and max(x for x, y in ink) < 6
    outline = {(x + i, y + j) for x, y in ink for i in (-1, 0, 1) for j in (-1, 0, 1)}
    return struct.pack('<8I', *(sum((color if (x, y) in ink else int((x, y) in outline))
                                    << (2 * (y + 1)) for y in range(-1, 13)) for x in range(-1, 7)))


def pack(source):
    with Path(source).open(encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f, delimiter='\t'))
    assert len({r['id'] for r in rows}) == len(rows) == 92
    atlas = {}
    groups = {}
    for row in rows:
        n = int(row['id'][2:])
        start, end = int(row['first']), int(row['end'])
        assert 0 <= start < end <= 3273
        block = groups.setdefault((start, end), bytearray())
        x, y = int(row['x']), int(row['y'])
        text = row['en'].replace('’', "'").replace('…', '...')

        def line(left, cy, s, color):
            for ch in s:
                if ch != ' ':
                    idx = atlas.setdefault((ch, color), len(atlas))
                    assert 1 <= left <= 314 and 7 <= cy <= 233
                    block.extend(struct.pack('<HBB', left - 1, cy - 7, idx))
                left += 3 if ch == ' ' else width('*' if ch == '•' else ch) - 1

        if row['role'] == 'Profile':
            label, value = text.split(' | ')
            panel = {1: 165, 49: 10}[start]
            left = panel + {'Occupation': 42, 'Per day': 52}.get(label, 2)
            line(left, y, label, 2)
            line(left + width(label), y, '>', 3)
            line(left + 1, y + 14, value, 2)
            assert left + 1 + width(value) <= panel + 147
        else:
            talk = row['role'] == 'Talk'
            match = talk and 355 <= start < 2678
            parts = lines(n, text, match)
            assert ' '.join(parts) == text and len(parts) <= 4
            if 81 <= n <= 84:
                y = 185
            for i, s in enumerate(parts):
                w = width(s.replace('•', '*'))
                assert w <= (80 if match or n == 23 else 306), (n, s, w)
                line(x - w // 2 + 1, y + 13 * i - 13 * (len(parts) - 1) // 2, s, 2 if talk else 3)

    # Fixed-size events with two independently timed groups. Reuse both moving cards.
    starts = sorted({0, 2, 3, 35, 36, 50, 51, 83, 84} | {t for pair in groups for t in pair})
    events = bytearray()
    blob = bytearray(b'MOV1' + bytes(12 * (len(starts) + 1)))
    offsets = {}
    for key, block in groups.items():
        offsets[key] = len(blob)
        blob += block + b'\xff\xff\0\0'
    for f in starts:
        active = [offsets[k] for k in groups if k[0] <= f < k[1]]
        assert len(active) <= 2
        shift = panel = 0
        for a, left in [(1, 165), (49, 10)]:
            if a <= f < a + 36:
                shift = {0: -178, 1: -36, 34: 37, 35: 112}.get(f - a, 0) * (1 if a == 1 else -1)
                panel = left + shift
        events += struct.pack('<HhhHHH', f + 1, shift, panel, *(active + [0] * (2 - len(active))), 0)
    events += struct.pack('<H', 65535) + bytes(10)
    blob[4:4 + len(events)] = events
    font = len(blob)
    for key in atlas:
        blob += glyph(*key)
    assert len(blob) <= CAPACITY
    return bytes(blob), font


def machine(a):
    return b''.join(struct.pack('<I', w) for w in a.words())


def hooks(blob, font):
    # EXE dispatch stays resident even during startup movies before KANJI is loaded.
    picture = STATE - 0x80030000
    cursor, current = picture + 4, picture + 8
    a = Asm(STATE + 12)
    patches = []

    def hook(pc, old):
        patches.append((pc - RAM, old, 0x0c000000 | ((a.here() >> 2) & 0x3ffffff)))
        a.lui('t0', 0x8003)

    hook(0x8007a424, 0x0c01ec8f)
    a.sw('zero', current, 't0')
    a.j(0x8007b23c); a.sw('zero', cursor, 't0')

    hook(0x8007a9dc, 0x8c630008)
    a.lw('v1', 8, 'v1')
    a.jr('ra'); a.sw('v1', picture, 't0')

    hook(0x8007a964, 0x0c01f93b)
    a.lw('t1', picture, 't0'); a.lw('t2', 0x754, 'gp')
    a.li('t3', 1); a.bne('t1', 't3', 'expand'); a.li('t3', 2)
    a.bne('t2', 't3', 'expand'); a.la('t4', 0x8011061c)
    a.bne('a0', 't4', 'expand'); a.addiu('t4', 'a0', 4032)
    a.la('t5', DATA); a.addiu('t6', 't5', len(blob))
    a.move('t7', 'zero')
    a.label('copy')
    a.sll('t9', 't7', 5); a.addu('t7', 't7', 't9')
    a.lw('t8', 0, 't4'); a.addiu('t4', 't4', 4)
    a.sw('t8', 0, 't5'); a.addiu('t5', 't5', 4)
    a.bne('t5', 't6', 'copy'); a.addu('t7', 't7', 't8')
    checksum = 0
    for word, in struct.iter_unpack('<I', blob):
        checksum = (checksum * 33 + word) & 0xffffffff
    a.li('t8', checksum)
    a.bne('t7', 't8', 'expand'); a.la('t5', DATA + 4)
    a.sw('t5', cursor, 't0')
    a.label('expand')
    a.j(0x8007e4ec); a.nop()

    # Latch before DecDCTin. Fetching the next header can overlap strip uploads.
    hook(0x8007a560, 0x0c01f94f)
    a.lw('t1', cursor, 't0'); a.lw('t2', picture, 't0')
    a.beq('t1', 'zero', 'decode'); a.nop()
    a.label('seek')
    a.lhu('t3', 12, 't1'); a.nop()
    a.sltu('t3', 't2', 't3')
    a.beq('t3', 'zero', 'seek'); a.addiu('t1', 't1', 12)
    a.addiu('t1', 't1', -12)
    a.sw('t1', cursor, 't0'); a.sw('t1', current, 't0')
    a.label('decode')
    a.j(0x8007e53c); a.nop()

    hook(0x8007a8ec, 0x0c01fec7)
    a.lw('t1', current, 't0'); a.lhu('t2', 0, 'a0')
    a.beq('t1', 'zero', 'plain'); a.nop()
    a.j(CODE); a.nop()
    a.label('plain')
    a.j(0x8007fb1c); a.nop()
    stub = bytes(12) + machine(a)
    assert len(stub) <= 280, len(stub)
    return stub, patches, renderer(font)


def renderer(font):
    # t1 event, t2 RECT.x in halfwords. Preserve a0 RECT, a1 RGB buffer and ra for LoadImage.
    a = Asm(CODE)
    # RECT.x is 24*k halfwords. floor(11*24*k/256) == k for k in 0..19.
    a.sll('t6', 't2', 3); a.sll('t7', 't2', 1)
    a.addu('t2', 't2', 't6'); a.addu('t2', 't2', 't7')
    a.srl('t2', 't2', 8); a.sll('t2', 't2', 4)
    a.lh('t3', 2, 't1'); a.lh('t4', 4, 't1')
    a.la('t0', DATA)
    a.li('a3', 0x76dfff)
    a.beq('t4', 'zero', 'groups'); a.nop()
    # Black out just the moving profile panel, clipped to this strip.
    a.subu('t4', 't2', 't4')
    a.addiu('t5', 'a1', 78 * 48)
    a.addiu('t6', 't5', 48)
    # Clear full strips a word at a time to finish before the next MDEC interrupt.
    a.sltiu('t7', 't4', 147 - 16 + 1)
    a.beq('t7', 'zero', 'mask'); a.addiu('t9', 't5', 95 * 48)
    a.label('solid')
    for offset in range(0, 48, 4):
        a.sw('zero', offset, 't5')
    a.addiu('t5', 't5', 48)
    a.bne('t5', 't9', 'solid'); a.nop()
    a.j('purple'); a.nop()
    a.label('mask')
    a.sltiu('t7', 't4', 147)
    a.beq('t7', 'zero', 'nextmask'); a.move('t8', 't5')
    a.addiu('t9', 't5', 95 * 48)
    a.label('clear')
    for offset in range(3):
        a.sb('zero', offset, 't8')
    a.addiu('t8', 't8', 48)
    a.bne('t8', 't9', 'clear'); a.nop()
    a.label('nextmask')
    a.addiu('t5', 't5', 3)
    a.bne('t5', 't6', 'mask'); a.addiu('t4', 't4', 1)
    a.label('purple')
    a.li('a3', 0xed35d4)
    a.label('groups')
    a.addiu('t4', 't1', 6)
    a.label('group')
    a.lhu('t5', 0, 't4'); a.addiu('t4', 't4', 2)
    a.beq('t5', 'zero', 'upload'); a.addu('t5', 't5', 't0')
    a.label('glyph')
    a.lhu('t6', 0, 't5'); a.li('v0', 65535)
    a.beq('t6', 'v0', 'group'); a.addu('t6', 't6', 't3')
    a.subu('t6', 't6', 't2')
    a.addiu('v0', 't6', 7); a.sltiu('v0', 'v0', 23)
    a.beq('v0', 'zero', 'glyph'); a.addiu('t5', 't5', 4)
    a.lbu('t7', -1, 't5'); a.lbu('v0', -2, 't5')
    a.sll('t7', 't7', 5); a.addu('t7', 't7', 't0')
    a.sll('v0', 'v0', 4); a.addu('v0', 'v0', 't6')
    a.sll('v1', 'v0', 1); a.addu('v0', 'v0', 'v1')
    a.addu('a2', 'v0', 'a1')
    a.label('column')
    a.sltiu('v0', 't6', 16)
    a.beq('v0', 'zero', 'advance'); a.lw('t9', font, 't7')
    a.move('t8', 'a2')
    a.beq('t9', 'zero', 'advance'); a.nop()
    a.label('pixel')
    a.andi('v0', 't9', 3)
    a.beq('v0', 'zero', 'skip'); a.addiu('v0', 'v0', -1)
    a.beq('v0', 'zero', 'paint'); a.move('v1', 'zero')
    a.addiu('v0', 'v0', -1)
    a.beq('v0', 'zero', 'paint'); a.li('v1', -1)
    a.move('v1', 'a3')
    a.label('paint')
    for i in range(3):
        a.sb('v1', i, 't8')
        if i < 2:
            a.srl('v1', 'v1', 8)
    a.label('skip')
    a.srl('t9', 't9', 2)
    a.bne('t9', 'zero', 'pixel'); a.addiu('t8', 't8', 48)
    a.label('advance')
    a.addiu('t6', 't6', 1); a.addiu('t7', 't7', 4)
    a.subu('v0', 't7', 't0'); a.andi('v0', 'v0', 31)
    a.bne('v0', 'zero', 'column'); a.addiu('a2', 'a2', 3)
    a.j('glyph'); a.nop()
    a.label('upload')
    a.j(0x8007fb1c); a.nop()
    code = machine(a)
    assert len(code) <= 996
    return code

FIRST_SECTOR = 180865


def prepare(src, files):
    """Install the hooks in the English files and return eight complete Form 1 sectors."""
    blob, font = pack(Path(__file__).resolve().parents[1] / 'text/advanced_techniques.tsv')
    stub, patches, code = hooks(blob, font)
    exe = bytearray(files['SLPS_005.30'])
    kanji = bytearray(files['KANJI.DAT'])
    with open(src, 'rb') as f:
        entries = ps1_iso.parse_iso(f)
        original = ps1_iso.read_file(f, 'SLPS_005.30', entries)
        assert entries['VIDEO/PSTECH_M.STR']['lba'] + 2 == FIRST_SECTOR, 'Advanced Techniques movie moved'
        start = STATE - RAM
        assert exe[start:0xcc64] == original[start:0xcc64], 'movie hooks overlap English text'
        assert len(kanji) == 0x2020 and not any(kanji[0x1c3c:]), 'movie renderer overlaps story cues'
        for off, old, new in patches:
            assert struct.unpack_from('<I', exe, off)[0] == old, hex(off)
            struct.pack_into('<I', exe, off, new)
        exe[start:start + len(stub)] = stub
        kanji[0x1c3c:0x1c3c + len(code)] = code
        f.seek(FIRST_SECTOR * ps1_iso.SECTOR_RAW)
        sectors = []
        for i in range(8):
            raw = f.read(ps1_iso.SECTOR_RAW)
            assert struct.unpack_from('<IHHII', raw, 24) == (0x80010160, i + 2, 10, 1, 2712)
            assert not any(raw[56:2072]), 'movie carrier already in use'
            part = blob[i*2016:(i+1)*2016].ljust(2016, b'\0')
            sectors.append(ps1_iso.encode_form1_sector(raw, raw[24:56] + part))
    files.update({'SLPS_005.30': bytes(exe), 'KANJI.DAT': bytes(kanji)})
    return b''.join(sectors)
