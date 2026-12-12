"""tools/ps1_screens.py - English text in the PlayStation OPT/ screens (uncompressed PAT tile sheets + TBL maps).

PAT: u32 tile count, then a 240-px-wide 4 bpp sheet of 16x16 tiles (left pixel in the low nibble).
TBL: u16 map count, u16 size, u16 word offsets (from the offset list); a map is u16 CLUT row, u16 w, u16 h,
3 u16 filled at run time, then w*h u16 cells: v << 8 | u in pixels (u bit 0 = the sheet's second upload).
A cell may start at any even u, so text is drawn as strips of 8-px characters: a cell at u = 8k shows
characters k and k+1 of a strip. The strips cover every character pair the English lines need, which fits
far more text into the sheet than whole tiles would (same file sizes)."""
import struct
from collections import Counter, defaultdict
import saturn_ui

SLOTS = 30                  # 8-px characters per sheet row (240 px)
LEFT = 2                    # the text column of the Japanese messages
JP_CIRCLE = (10, 7, LEFT)   # map, row, column of the Japanese circle button glyph (a whole tile: '○ ' in a line)
YES_NO = ' ' * 6 + 'YES' + ' ' * 11 + 'NO'      # columns 5 and 12, where the Japanese YES / NO are

# Memory card messages, one per ERR map: (first row, lines from column 2, at most 32 characters)
ERR_EN = (
    (4, ('The MEMORY CARD in slot 1 is', 'not formatted. Format it?', '', '', YES_NO)),
    (4, ('Overwrite the previous data on', 'the MEMORY CARD in slot 1?', '', '', YES_NO)),
    (4, ('The save data on the MEMORY CARD', 'in slot 1 is damaged.', 'To go on without loading,',
         'press the ○  button.')),
    (5, ('Please change the MEMORY CARD.', 'To go on without a card,', 'press the ○  button.')),
    (5, ('Formatting failed.', 'Please change the MEMORY CARD.')),
    (3, ('Not enough free blocks.', 'This game uses 1 block.', 'Delete unused data on the',
         'MEMORY CARD screen or change', 'the MEMORY CARD.', 'To go on without a card,',
         'press the ○  button.')),
    (5, ('Saving failed.', 'Press the ○  button', 'to save again.')),
    (3, ('No MEMORY CARD is inserted.', 'Insert a MEMORY CARD in slot 1.', 'To go on without a card,',
         'press the ○  button.')),
    (5, ('Could not access the MEMORY CARD', 'in slot 1.', 'Press the ○  button.')),
    (4, ('Insert a MEMORY CARD in slot 1.', 'To go on without a card,', 'press the ○  button.')),
    (4, ('1 block of the MEMORY CARD in', 'slot 1 was used.', '', 'Press the ○  button.')),
)


def maps(tbl):
    """[(cell offset, w, h)] of every map"""
    n = struct.unpack_from('<H', tbl)[0]
    out = []
    for o in struct.unpack_from('<%dH' % n, tbl, 4):
        w, h = struct.unpack_from('<2H', tbl, 4 + 2 * o + 2)
        out.append((4 + 2 * o + 12, w, h))
    return out


def strips(pairs):
    """strings in which every pair occurs as neighbours (a greedy path cover of the pair graph)"""
    nxt = defaultdict(list)
    for p in sorted(pairs):
        nxt[p[0]].append(p[1])
    surplus = Counter()
    for p in pairs:
        surplus[p[0]] += 1
        surplus[p[1]] -= 1
    out = []
    for c in sorted(nxt, key=lambda c: -surplus[c]):    # path starts first
        while nxt[c]:
            s, d = c, c
            while nxt[d]:
                d = nxt[d].pop()
                s += d
            out.append(s)
    return out


def sheet_rows(texts):
    """the strips laid into rows of SLOTS characters; a strip that runs over repeats its last character"""
    rows, cur = [], ''
    for s in texts:
        while s:
            room = SLOTS - len(cur)
            if len(s) <= room:
                cur, s = cur + s, ''
            else:
                if room >= 2:
                    cur, s = cur + s[:room], s[room - 1:]
                rows.append(cur)
                cur = ''
    return rows + [cur] if cur else rows


def apply(pat, tbl, messages):
    """(new PAT, new TBL): every map's cells redrawn with its message lines, the sheet holding only the strips"""
    assert len(messages) == len(maps(tbl)), 'one message per map'
    pairs_of = lambda line: [line[i:i + 2].ljust(2) for i in range(0, len(line), 2)]
    need = {'  '} | {p for _, lines in messages for line in lines for p in pairs_of(line)}
    assert not any('○' in p and p != '○ ' for p in need), 'a circle must start a cell and be followed by a space'
    rows = sheet_rows(strips(need - {'○ '}))
    sheet_h = (struct.unpack_from('<I', pat)[0] + 14) // 15
    assert len(rows) <= sheet_h, 'screen text needs %d sheet rows, the sheet has %d' % (len(rows), sheet_h)
    cell = {}
    for r, row in enumerate(rows):
        for k in range(len(row) - 1):
            cell.setdefault(row[k:k + 2], r * 16 << 8 | k * 8)
    new_pat = bytearray(len(pat))
    new_pat[:4] = pat[:4]
    for r, row in enumerate(rows):
        img = saturn_ui._render_line_img(row, SLOTS)
        for y in range(16):
            o = 4 + (r * 16 + y) * 120
            new_pat[o:o + 120] = bytes(img[y][x] | img[y][x + 1] << 4 for x in range(0, 240, 2))
    if '○ ' in need:         # the Japanese circle tile, copied whole after the last strip
        k, row, col = JP_CIRCLE
        off, w, _ = maps(tbl)[k]
        src = struct.unpack_from('<H', tbl, off + 2 * (row * w + col))[0]
        r, s = len(rows) - 1, len(rows[-1]) + len(rows[-1]) % 2
        assert s + 2 <= SLOTS and not src & 1, 'no room for the circle tile'
        for y in range(16):
            a, b = 4 + ((src >> 8) + y) * 120 + (src & 0xff) // 2, 4 + (r * 16 + y) * 120 + s * 4
            new_pat[b:b + 8] = pat[a:a + 8]
        cell['○ '] = r * 16 << 8 | s * 8
    assert need <= set(cell), 'pairs missing from the strips'
    new_tbl = bytearray(tbl)
    for (off, w, h), (row0, lines) in zip(maps(tbl), messages):
        cells = [cell['  ']] * (w * h)
        for i, line in enumerate(lines):
            assert len(line) <= 2 * (w - LEFT - 2), 'line too long: %r' % line
            for j, p in enumerate(pairs_of(line)):
                cells[(row0 + i) * w + LEFT + j] = cell[p]
        struct.pack_into('<%dH' % (w * h), new_tbl, off, *cells)
    return bytes(new_pat), bytes(new_tbl)
