"""tools/ps1_screens.py - English text in the PlayStation OPT/ screens (uncompressed PAT tile sheets + TBL maps).

PAT: u32 tile count, then a 240-px-wide 4 bpp sheet of 16x16 tiles (left pixel in the low nibble).
TBL: u16 map count, u16 size, u16 word offsets (from the offset list); a map is u16 CLUT row, u16 w, u16 h,
3 u16 filled at run time, then w*h u16 cells: v << 8 | u in pixels (u bit 0 = the sheet's second upload).
A cell may start at any even u, so text is drawn as strips of 8-px characters: a cell at u = 8k shows
characters k and k+1 of a strip. The strips cover every character pair the English lines need, which fits
far more text into the sheet than whole tiles would (same file sizes)."""
import math, os, struct
from collections import Counter, defaultdict
import font, gfx, labels, levels, logo, md_screens, png, skit_art, saturn_ui, titles

SLOTS = 30                  # 8-px characters per sheet row (240 px)
HALF = 240                  # sheet rows from here on are the second upload (cell u bit 0)
JP_CIRCLE = (10, 7, 2)      # ERR map, row, column of the Japanese circle button glyph (a whole tile: '○ ' in a line)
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
# a screen is a list of lines (x, y, text, w) in pixels: cells under [x, x + max(w, text)) x [y, y + 16) are
# cleared, then the text drawn from x; all else on the map is kept. ERR: the whole map is text.
# text may also be an image (rows of pixel values, on the 16-px grid): drawn as new tiles.
ERR = [[(0, y, '', 320) for y in range(0, 224, 16)] + [(32, 16 * (row0 + i), line, 0) for i, line in enumerate(lines)]
       for row0, lines in ERR_EN]

# Rule editor (OPT/EDIT), Saturn's terms; the rule number and the values are drawn by the game, not the map
_ITEMS = ('PUYO TO POP', 'NUISANCE RATE', 'NUISANCE PTS', 'NUISANCE TYPE', 'CHAIN RATE', 'ALL CLEAR')
_UNITS = ('PY', 'PT', 'PT', '', '', 'PY')
_JP_W = (176, 192, 176, 160, 176, 160)


def _editor(y0):
    out = []
    for k, (item, unit, w) in enumerate(zip(_ITEMS, _UNITS, _JP_W)):
        out += [(32, y0 + 24 * k, item, w), (280, y0 + 24 * k, unit, 16)]
    return out + [(224, y0 + 96, 'TYPE', 48)]


EDIT = [[], [], [], [], [],                                                     # waves, icons: art
        [(112, 0, 'RULE NUMBER', 112)],
        [(96, 8, '', 48), (112, 8, 'RULE', 32), (176, 8, 'EDITOR', 48), (32, 32, 'BACK', 48), (32, 56, 'COPY RULE', 112)] + _editor(80),
        [(32, 0, ' BACK ', 48), (48, 24, 'Save the rule to the card.', 232), (48, 48, 'Are you sure?', 128)],
        [(112, 16, '', 48), (128, 16, 'RULE', 32), (32, 48, 'BACK', 48), (32, 72, 'COPY FROM ANOTHER RULE', 176)],
        [(32, 0, ' SAVE ', 48), (48, 24, 'Save the rule.', 168), (48, 48, 'Are you sure?', 128)],
        [(32, 8, ' COPY FROM ANOTHER RULE', 176), (48, 32, 'Erase current rule & copy Rule', 208),
         (40, 56, '#', 0), (56, 56, '.', 192), (48, 80, 'Are you sure?', 128)],
        [(112, 16, 'RULE EDIT MENU', 112), (40, 40, 'BACK', 48), (40, 64, 'EDIT RULE', 112), (40, 88, 'START GAME', 128)],
        [(112, 16, 'RULE EDITOR', 96), (32, 40, 'BACK', 48)] + _editor(64)]


def title_img(text, width, height, x0, y0, fill):
    """width x height: text in the capitals of font/title_font.py at twice their size, from (x0, y0)"""
    img = [[0] * width for _ in range(height)]
    for ch in text:
        mask = labels.letter_mask(ch) if ch != ' ' else [[0] * 4] * 13     # the font's space is too narrow at 2x
        for y, row in enumerate(mask):
            for x, b in enumerate(row):
                for dy in range(2):
                    img[y0 + 2 * y + dy][x0 + 2 * x:x0 + 2 * x + 2] = [fill * b] * 2
        x0 += 2 * len(mask[0]) + 2
    assert x0 <= width, 'title too wide: %r' % text
    return img


# Act Against AIDS message page (OPT/AAA): no official English exists; the slogan order is the page's (愛と勇気)
AAA = [[(16, 0, title_img('A MESSAGE FROM AAA', 288, 48, 1, 12, 6), 288)] + [
    (16, y, text, 296) for y, text in (
        (104, 'AIDS is an illness like any other.'), (136, "You can't catch it just by touching."),
        (168, 'Science has proven that.'), (200, "So don't be afraid."),
        (232, 'If someone near you is infected,'), (264, 'be kind to them.'),
        (296, 'Love and courage: the best vaccine!'), (328, 'Save the Earth with love and courage.'),
        (392, 'Questions about AIDS:'), (424, 'Japan Foundation for AIDS Prevention'),
        (456, 'PHONE: 0120-177-812'), (488, 'Monday to Friday,'), (520, '10 AM to 5 PM'),
        (584, 'Compile supports AAA.'))]]


def covered(x, y, text, w):
    """(row, column) of the cells a line clears"""
    height = 16 if isinstance(text, str) else len(text)
    width = max(w, 8 * len(text) if isinstance(text, str) else len(text[0]))
    return {(r, c) for r in range(y // 16, (y + height - 1) // 16 + 1) for c in range(x // 16, (x + width - 1) // 16 + 1)}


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


def text_img(text, outline):
    """text in Spleen 8x16 (pixel 15); when outlined, shifts 1 px right (when room on the right) and outlines
    the whole line so every letter keeps both its left and right outlines"""
    img = font.line_img(text)
    if outline:
        if img[0] and not any(row[-1] for row in img):
            img = [[0] + row[:-1] for row in img]
        img = labels.ring(img, outline, {15})
    return img


def _cell(x, y):
    """the cell for the 16x16 window at sheet pixel (x, y)"""
    assert x % 2 == 0 and x + 16 <= 240 and (y + 16 <= HALF or y >= HALF), (x, y)
    return (y - HALF) << 8 | x | 1 if y >= HALF else y << 8 | x


def _strip_img(text, outline):
    """per-character outlined strip (used only when a sheet has too many lines for whole-line tiles, e.g. staff roll)"""
    img = font.line_img(text)
    if outline:
        for k in range(len(text)):
            ring = labels.ring([row[8 * k:8 * k + 8] for row in img], outline, {15})
            for row, r in zip(img, ring):
                row[8 * k:8 * k + 8] = r
    return img


def _line_text(x, text, lw, w, o, whole):
    """pad an outlined whole-line string with a trailing space when room, so the last letter keeps its right outline"""
    if o and whole and text.strip() and ((len(text) + (x % 16 > 0)) % 2 or 8 * (len(text) + 1) <= lw) and x + 8 * len(text) < 16 * w:
        return text + ' '
    return text


def apply(pat, tbl, screens, outline, whole_outline=True):
    """(new PAT, new TBL): the screens' lines drawn from strips; the tiles still used elsewhere kept.
    outline: the text_img outline of every map, or a list of one per map"""
    ms = maps(tbl)
    assert len(screens) == len(ms), 'one screen per map'
    outlines = outline if isinstance(outline, list) else [outline] * len(ms)
    whole = whole_outline and not any(o and isinstance(t, str) and y % 16 for lines, o in zip(screens, outlines)
                                      for _, y, t, _ in lines)
    old = lambda c: (c & 0xfe, (c >> 8) + (HALF if c & 1 else 0))     # sheet pixel of a cell
    grids = []
    for (off, w, h), lines, o in zip(ms, screens, outlines):
        g = [('empty', c) if c & 0xff == 0xff else ('old', old(c))     # u 0xff: an empty cell, kept as it is
             for c in struct.unpack_from('<%dH' % (w * h), tbl, off)]
        for line in lines:
            for r, c in covered(*line):
                g[r * w + c] = ('pair', ('  ', o), 0)
        for x, y, text, lw in lines:
            if not isinstance(text, str):
                assert x % 16 == 0 and y % 16 == 0 and len(text) % 16 == 0 == len(text[0]) % 16, 'images fill cells'
                for r, c in covered(x, y, text, 0):
                    tile = tuple(v for row in text[16 * r - y:16 * r - y + 16] for v in row[16 * c - x:16 * c - x + 16])
                    g[r * w + c] = ('new', tile)
                continue
            assert x % 8 == 0 and y % 8 == 0, 'lines sit on the 8-px grid: %r' % text
            text = _line_text(x, text, lw, w, o, whole)
            if x % 16:
                x, text = x - 8, ' ' + text
            assert x + 8 * len(text) <= 16 * w, 'line too long: %r' % text
            limg = text_img(text.ljust((len(text) + 1) & ~1), o) if o and whole else None
            for j in range(0, len(text), 2):
                p = text[j:j + 2].ljust(2)
                assert '○' not in p or p == '○ ' and y % 16 == 0 and screens is ERR, 'a circle (ERR only) starts a cell, then a space'
                for dy in ((0,) if y % 16 == 0 else (-8, 8)):
                    if p == '○ ':
                        k, r, c = JP_CIRCLE
                        e = ('old', old(struct.unpack_from('<H', tbl, ms[k][0] + 2 * (r * ms[k][1] + c))[0]))
                    elif limg:                              # outlined whole-line tile: exact left + right outlines
                        e = ('new', tuple(v for r in limg for v in r[8 * j:8 * j + 16]))
                    else:
                        e = ('pair', (p, o), dy)
                    g[(y // 16 + (dy > 0)) * w + x // 16 + j // 2] = e
        grids.append(g)
    need = {e[1] for g in grids for e in g if e[0] == 'pair'}
    margin = 8 if any(e[2] for g in grids for e in g if e[0] == 'pair') else 0     # lines half a cell down
    rows = [(row, o) for o in sorted({o for _, o in need}, key=str)
            for row in sheet_rows(strips({p for p, oo in need if oo == o}))]
    height = 16 * ((struct.unpack_from('<I', pat)[0] + 14) // 15)
    tops, y = [], margin
    while len(tops) < len(rows):
        if y - margin < HALF < y + 16 + margin:
            y = HALF + margin
            continue
        assert y + 16 + margin <= height, 'screen text needs more sheet rows than the %d px of the sheet' % height
        tops.append(y)
        y += 16 + margin
    src = [[pat[4 + y * 120 + x // 2] >> 4 * (x & 1) & 15 for x in range(240)] for y in range(height)]
    sheet = [[0] * 240 for _ in range(height)]
    cell = {}
    for (row, o), t in zip(rows, tops):
        for y, line in enumerate(_strip_img(row, o)):
            sheet[t + y][:len(line)] = line
        for k in range(len(row) - 1):
            cell.setdefault((row[k:k + 2], o), (8 * k, t))
    used = [(0, t - margin, 8 * len(row), t + 16 + margin) for (row, _), t in zip(rows, tops)]
    free = [(x, y) for y in range(0, height, 16) for x in range(0, 240, 16)
            if not any(x < x1 and x + 16 > x0 and y < y1 and y + 16 > y0 for x0, y0, x1, y1 in used)]
    art = list(dict.fromkeys(e for g in grids for e in g if e[0] in ('old', 'new')))     # kept and new tiles
    assert len(art) <= len(free), 'no room for %d kept tiles (%d free)' % (len(art), len(free))
    moved = dict(zip(art, free))
    for e, (x, y) in moved.items():
        for k in range(16):
            sheet[y + k][x:x + 16] = src[e[1][1] + k][e[1][0]:e[1][0] + 16] if e[0] == 'old' else e[1][16 * k:16 * k + 16]
    new_pat = bytearray(pat[:4])
    for line in sheet:
        new_pat += bytes(line[x] | line[x + 1] << 4 for x in range(0, 240, 2))
    new_tbl = bytearray(tbl)
    for (off, w, h), g in zip(ms, grids):
        cells = [e[1] if e[0] == 'empty' else _cell(cell[e[1]][0], cell[e[1]][1] + e[2]) if e[0] == 'pair'
                 else _cell(*moved[e]) for e in g]
        struct.pack_into('<%dH' % (w * h), new_tbl, off, *cells)
    assert len(new_pat) == len(pat), 'the sheet changed size'
    return bytes(new_pat), bytes(new_tbl)


# GM/MENU.DAT entries 24 (PAT) and 25 (TBL): the level select and the save data screens
def _level(title, text):
    """a level description box (256x48, centred like the Japanese): its top border (rows 0-1, colour 1) and the
    title at y 8 drawn as one image, the text at y 32 (16-px aligned so shared phrases deduplicate)"""
    centre = lambda t: (256 - 8 * len(t)) // 32 * 16
    top = [[1] * 256, [1] * 256] + [[0] * 256 for _ in range(30)]
    for y, row in enumerate(text_img(title + ' ', 1)):
        top[8 + y][centre(title):centre(title) + len(row)] = row
    return [(0, 0, top, 256), (0, 32, '', 256), (centre(text), 32, text, 0)]


_DATA = [(32, 48, 'BACK', 64), (32, 80, 'DATA 1', 64), (32, 112, 'DATA 2', 64), (32, 144, 'DATA 3', 64)]
LEVEL = [
    [],                                                         # map 0: no text
    [(64, 16, '', 192), (88, 16, 'Select Difficulty.', 0)],     # terms as on Saturn
    _level('PRACTICE MODE', 'Practice battling.'),
    _level('NORMAL MODE', 'Climb the tower of rivals.'),
    _level('TSUU MODE', 'Battle all 36 rivals.'),
    _level('BEGINNER', 'Battle just 3 rivals.'),                # the practice levels
    _level('SKILLED', 'Battle just 5 rivals.'),
    _level('GRADUATE', 'Battle 7 rivals.'),
    [(32, 16, 'Select a file to continue.', 256)] + _DATA + [(32, 176, 'DELETE DATA', 96)],
    [(64, 16, 'Delete which save file?', 192)] + _DATA,
    [(0, 0, 'CLEARED!', 64)],                                   # save slot labels
    [(0, 0, 'NEW GAME', 96)],
]
LEVEL_OUTLINE = [None, 1, 1, 1, 1, 1, 1, 1, None, None, 1, 1]  # the save data screens are plain

def map_img(pat, tbl, k):
    """the pixels of map k (an empty cell, low byte 0xff, is 0)"""
    off, w, h = maps(tbl)[k]
    cells = struct.unpack_from('<%dH' % (w * h), tbl, off)
    px = lambda c, x, y: 0 if c & 0xff == 0xff else \
        pat[4 + ((c >> 8) + HALF * (c & 1) + y) * 120 + ((c & 0xfe) + x) // 2] >> 4 * (x & 1) & 15
    return [[px(cells[y // 16 * w + x // 16], x % 16, y % 16) for x in range(16 * w)] for y in range(16 * h)]


def changed_cells(old, new):
    """image lines for the 16x16 cells of new that differ from old"""
    tile = lambda img, x, y: [row[x:x + 16] for row in img[y:y + 16]]
    return [(x, y, tile(new, x, y), 0) for y in range(0, len(new), 16) for x in range(0, len(new[0]), 16)
            if tile(new, x, y) != tile(old, x, y)]


# apply_wallpaper's tiles at their (column, row) in one 168-px logo unit of the wallpaper
_WALL_TILES = {**{7 + i: (6 + i, 1) for i in range(6)}, **{13 + i: (6 + i, 2) for i in range(6)},
               **{23 + c: (c, 3) for c in range(1, 15)}, **{42 + c: (c, 4) for c in range(1, 15)},
               **{61 + c: (c, 5) for c in range(1, 12)}, 73: (13, 5), 74: (14, 5)}


def wallpaper(pat, tbl):
    """GM/MENU.DAT entries 2 and 24 (PAT), map 0: the tower's tiled ぷよぷよ通 wallpaper (the arcade's tiles, a logo
    unit at 0,0) -> Puyo Puyo 2 通 by the shared logo.apply_wallpaper; every 8x8 block of an old logo tile is
    swapped (logos are on 8-px columns; one strip of entry 2 sits 1 px high, so every row is tried)"""
    img = map_img(pat, tbl, 0)
    buf = bytearray(32 * 75)
    for t, (c, r) in _WALL_TILES.items():
        gfx.tile_put(buf, t, [row[8 * c:8 * c + 8] for row in img[8 * r:8 * r + 8]])
    old = {tuple(map(tuple, gfx.tile_get(buf, t))): t for t in _WALL_TILES if t >= 24}
    logo.apply_wallpaper(buf, 0)
    new = [row[:] for row in img]
    for y in range(len(img) - 7):
        for x in range(0, len(img[0]) - 7, 8):
            t = old.get(tuple(tuple(row[x:x + 8]) for row in img[y:y + 8]))
            if t:
                for k, row in enumerate(gfx.tile_get(buf, t)):
                    new[y + k][x:x + 8] = row
    assert new[24:48] != img[24:48], 'no wallpaper logo at 0,0'
    return [changed_cells(img, new)] + [[]] * (len(maps(tbl)) - 1)


def pick_rival(pat, tbl):
    """GM/MENU.DAT entries 0 (PAT) and 1 (TBL): map 5 is the tower's 相手を / えらんでね, the arcade art (48 px at
    x 24 over 80 px at x 8, same palette): PICK / YOUR RIVAL as on the arcade and Mega Drive"""
    old = map_img(pat, tbl, 5)
    new = [row[:] for row in old]
    for (x, y, w), word in zip(((24, 0, 48), (8, 16, 80)), labels.PICK):
        for k, row in enumerate(labels.render(word, w, 16, 8, 7, shine=0xd)):
            new[y + k][x:x + w] = row
    return [[]] * 5 + [changed_cells(old, new)]


def here(spr, k, fill, colour):
    """the Nomi portrait ここにいる (record k, 24x24) as on the arcade: I'M / HERE; its arrow starts on row 18"""
    d = bytearray(spr)
    rec = spr_records(d)[k]
    img = spr_get(d, rec)
    labels.here_draw(img, fill, colour, {(x, 18) for x in range(24)})
    spr_put(d, rec, img)
    return bytes(d)


# The practice level cards (records 3-5): (word, letter width, shades top to bottom, the kana's colours, a pixel
# of each kana and the part of its group to keep: the puyo or the hair the kana touch, the art to move below the
# word (a pixel, its colours, a pixel of another colour inside it, rows down) and the art the kana covered, drawn
# by hand (x, y, colours rightwards in hex))
PRACTICE_CARDS = (
    ('BEGINNER', 6, (15, 15, 11, 11, 11, 6, 6), {3, 6, 11, 15},
     [((46, 5), None), ((37, 6), None), ((23, 8), None), ((31, 9), None), ((27, 10), None)],
     ((5, 8), {2, 4, 5, 8, 9, 10, 13, 14, 15}, (12, 13), 15), ()),     # the red puyo, the frame's corner to the word's
    ('SKILLED', 7, (9, 9, 5, 5, 5, 4, 4), {2, 4, 5, 9},
     [((26, 4), lambda x, y: (x - 25.5) ** 2 + (y - 31.5) ** 2 <= 72), ((43, 4), None),
      ((59, 17), lambda x, y: x - y < 39)], None, ((24, 23, '1111'),)),     # the red puyo's top outline as its side's
    ('GRADUATE', 6, (15, 15, 12, 12, 12, 10, 9), {2, 7, 9, 10, 12, 15},
     [((6, 5), None), ((40, 5), lambda x, y: y >= 21 or (y >= 17 and x >= 37)), ((45, 5), None), ((48, 5), None),
      ((17, 7), None), ((52, 8), None), ((16, 24), None), ((17, 29), None)], None,
     ((24, 37, '3'), (24, 38, '33'), (18, 39, '1effe1333'), (18, 40, 'effffe133'), (18, 41, '811111133'),
      (18, 42, '1efffe133'), (18, 43, '11ffe8333'), (23, 44, '33'))),     # the blue puyo's right eye (its left, 7 px on) and rim
)


def _erase(img, seed, colours, keep):
    """the 8-connected group of colours at seed cleared to the card's background (0), but for the pixels keep
    accepts"""
    todo, seen = [seed], {seed}
    while todo:
        x, y = todo.pop()
        if not (keep and keep(x, y)):
            img[y][x] = 0
        for nx in (x - 1, x, x + 1):
            for ny in (y - 1, y, y + 1):
                if (nx, ny) not in seen and 0 <= nx < 64 and 0 <= ny < 64 and img[ny][nx] in colours:
                    seen.add((nx, ny))
                    todo.append((nx, ny))


def _near(x, y, r, test):
    """test holds for a pixel inside the card frame within r of (x, y)"""
    return any(test(xx, yy) for yy in range(max(3, y - r), min(61, y + r + 1))
               for xx in range(max(3, x - r), min(61, x + r + 1)))


def _outline(img, jp):
    """the art's 2-px black outline (as drawn in jp) redone wherever the card changed: black within a round 2 px of
    art, else background"""
    changed = {(x, y) for y in range(64) for x in range(64) if img[y][x] != jp[y][x]}
    for y in range(3, 61):
        for x in range(3, 61):
            if img[y][x] in (0, 1) and _near(x, y, 2, lambda a, b: (a, b) in changed):
                img[y][x] = int(_near(x, y, 2, lambda a, b: img[b][a] > 1 and (a - x) ** 2 + (b - y) ** 2 <= 5))


def level_cards(spr):
    """GM/MENU.DAT entry 26 (SPR, 64x64 cards): records 0-2 are Saturn's Practice, Normal and Tsuu cards; the
    practice levels 3-5 lose their kana and get the level's word in the kana's shades, lettered as on Saturn,
    behind the art"""
    d = bytearray(spr)
    recs = spr_records(d)
    for rec, img in zip(recs, saturn_ui.difficulty_cards(*(spr_get(d, r) for r in recs[:3]))):
        spr_put(d, rec, img)
    for rec, (word, w, shades, colours, kana, move, pixels) in zip(recs[3:6], PRACTICE_CARDS):
        img = spr_get(d, rec)
        jp = [row[:] for row in img]
        for seed, keep in kana:
            assert img[seed[1]][seed[0]] in colours, (word, seed)
            _erase(img, seed, colours, keep)
        moved = []
        if move:
            (sx, sy), cols, (ix, iy), dy = move
            assert img[sy][sx] in cols and img[iy][ix] not in cols, word
            before = [row[:] for row in img]
            _erase(img, (sx, sy), cols, None)
            img[iy][ix] = 0
            moved = [(x, y + dy, before[y][x]) for y in range(64) for x in range(64)
                     if img[y][x] != before[y][x] and 3 <= y + dy < 61]
        for y in range(3, 16):          # the word's band, above the hair: the rest of the kana
            img[y][3:61] = [0] * 58
        for x, y, c in moved:
            img[y][x] = c
        for x, y, run in pixels:
            img[y][x:x + len(run)] = [int(c, 16) for c in run]
        _outline(img, jp)
        art = [row[:] for row in img]
        saturn_ui.stamp_card(img, saturn_ui.render_card_word(word, w, 13, 1, shades), 3)
        for y in range(3, 61):          # the art and its black ring in front of the word
            for x in range(3, 61):
                if art[y][x] and _near(x, y, 1, lambda a, b: art[b][a] > 1):
                    img[y][x] = art[y][x]
        spr_put(d, rec, img)
    return bytes(d)


def continue_prompt(pat, tbl):
    """GM/OVER.DAT entries 0 (PAT) and 1 (TBL): map 4 is the arcade's コンティニューするかい？ (192x16, white 15
    outlined 1): CONTINUE? as there"""
    old = map_img(pat, tbl, 4)
    return [[]] * 4 + [changed_cells(old, labels.render(labels.CONTINUE, 192, 16, 15, 1))]


RECORD_MODES = ('1 PLAYER PUYO', 'ENDLESS PUYO')      # BEST RECORDS: ひとりでぷよぷよ, とことんぷよぷよ (Mode Select's)


def record_modes(pat, tbl):
    """GM/OVER.DAT entries 5 (PAT) and 6 (TBL): maps 1 and 2 are the BEST RECORDS mode labels, carved in a 32-px
    stone texture (128x32, the text on rows 8-23): those rows get the screen's stone (map 0, a clean 32x32 block
    at 96, 32), the English is carved in the Japanese colours. Both end at x 124, so their PUYO tiles are
    the same ones, like the Japanese ぷよぷよ (the sheet has no tile to spare)"""
    screen = map_img(pat, tbl, 0)
    stone = [row[96:128] * 4 for row in screen[32:64]]
    out = [[]]
    for k, word in zip((1, 2), RECORD_MODES):
        old = map_img(pat, tbl, k)
        new = old[:8] + stone[8:24] + old[24:]          # rows 24-31 keep the frame's cracks
        img = labels.render(word, 128, 16, 0xc, 8, shine=0xf)
        shift = 123 - max(x for row in img for x, v in enumerate(row) if v)     # the last ink column on 123
        assert shift >= 0, word
        for y, row in enumerate(img):
            row = ([0] * shift + row)[:128]
            new[8 + y] = [v or new[8 + y][x] for x, v in enumerate(row)]
        out.append(changed_cells(old, new))
    return out


def tutorial_titles(pat, tbl):
    """OP/DEMO.DAT entries 20 (PAT) and 21 (TBL): maps 1-8 are the attract tutorial's …のひみつ titles, drawn like
    the arcade's (titles.TITLES, in the same order)"""
    return [[]] + [changed_cells(map_img(pat, tbl, k), titles.title_img(t)) for k, t in enumerate(titles.TITLES, 1)]


def tutorial_here(pat, tbl, m, spots):
    """OP/DEMO.DAT tutorial diagrams: replace 16x8 ここ labels at spots with HERE (3x5 capitals, colour 1)"""
    old = map_img(pat, tbl, m)
    new = [row[:] for row in old]
    strip = labels.tiny_strip('HERE', 16, 1)
    for x0, y0 in spots:
        for y, row in enumerate(strip):
            new[y0 + y][x0:x0 + 16] = row
    out = [[] for _ in maps(tbl)]
    out[m] = changed_cells(old, new)
    return out


def tutorial_allclear(pat, tbl):
    """OP/DEMO.DAT entries 28 (PAT) and 29 (TBL): map 1 is the ALL CLEAR tutorial box (全消し -> ALL CLEAR)"""
    old = map_img(pat, tbl, 1)
    new = [row[:] for row in old]
    for y in range(40, 62):
        new[y][8:104] = [0] * 96
    for y, row in enumerate(labels.allclear_img()[8:]):
        new[44 + y][8:104] = row
    return [[], changed_cells(old, new), []]


def aids_card(pat, tbl):
    """OP/LOGO1.PAT/TBL: the attract Act Against AIDS card, identical to Saturn's PUYOSHOW 157"""
    old = map_img(pat, tbl, 0)
    return [changed_cells(old, skit_art.aids_card_img(old))]


# GM/GAME.DAT: the match texts are the arcade's art (pixel for pixel, the same sprite layouts): its English
RULE_LABELS = ((range(3, 6), 'NORMAL RULES'), (range(6, 8), 'POINT PUYO'), (range(8, 11), 'HARD PUYO 1'),
               (range(11, 14), 'HARD PUYO 2'))                # 2: in the match's black boxes (PS1 only)


def rule_label(old, word):
    """a rule label box (black 1, rounded) with word in the Japanese text's colour, condensed letters (5 px)"""
    colour = max(set(v for row in old for v in row) - {0, 1})
    img = [[1 if v == colour else v for v in row] for row in old]
    m = labels.scaled_mask(word, 5, 13, 1)
    assert len(m[0]) + 4 <= len(img[0]), word
    for y, row in enumerate(m):
        for x, v in enumerate(row):
            if v:
                img[2 + y][2 + x] = colour
    return img


def heat_label(lines):
    """the level's heat (levels.LABELS: 激甘 .. 激辛), 32x16, the arcade's 4x7 letters centred, one or two lines"""
    img = [[0] * 32 for _ in range(16)]
    for row, word in enumerate(lines):
        piece = levels.piece_pixels(word, 32)
        x0, y0 = (32 - levels.PITCH * len(word) + 1) // 2, 8 - 4 * len(lines) + 8 * row
        for y, r in enumerate(piece):
            img[y0 + y][x0:] = r[:32 - x0]
    return img


def game_texts(spr, k):
    """GM/GAME.DAT sprite entry k (2, 5, 6 or 14) in English"""
    d = bytearray(spr)
    if k == 2:
        sprite_put(d, range(3), labels.allclear_play_img())             # 全消し!
        for idx, word in RULE_LABELS:
            sprite_put(d, idx, rule_label(sprite_get(d, idx), word))
        sprite_put(d, [14], labels.offset_img(sprite_get(d, [14])))      # 相殺
    elif k == 5:
        sprite_put(d, range(7), labels.yay_img())                       # やった (the winner's side)
        sprite_put(d, range(7, 14), labels.knockout_img())              # ばたんきゅ～
    elif k == 6:                    # the heat labels: two 16x16 kanji 4 px apart become one 32x16 label
        for i, lines in zip(range(10, 20, 2), levels.LABELS):
            spr_move(d, i, -16, -8)
            spr_move(d, i + 1, 0, -8)
            sprite_put(d, [i, i + 1], heat_label(lines))
    else:                           # Nomi's center panel, as the arcade's
        sprite_put(d, [9, 10], labels.tiny_strip("I'M HERE", 40, 0xa))
        for i, (text, colour) in zip((18, 20, 22), labels.NOMI_STRIPS):
            sprite_put(d, [i, i + 1], labels.tiny_strip(text, 48, colour))
        for i, (fill, outline) in zip((24, 26), labels.NOMI_YAY):
            sprite_put(d, [i, i + 1], labels.render("YAY!", 48, 16, fill, outline))
    return bytes(d)


PAUSE = lambda pat, tbl: [changed_cells(m, md_screens.pause_img() + m[24:])
                          for m in (map_img(pat, tbl, k) for k in range(2))]   # GM/GAME.DAT 0: きゅうけい, MD's


def start(spr):
    """GM/MENU.DAT entry 9 (SPR): the Tsuu Character Select すたぁと！, Saturn's START! (the same 96x40 art)"""
    d = bytearray(spr)
    spr_put(d, spr_records(d)[0], saturn_ui.start_img())
    return bytes(d)


# GM/MENU.DAT entries 10 (PAT) and 11 (TBL): Mode Select, the Mega Drive / Saturn header and mouths. The art is
# the Mega Drive's with the same palette indices: the header 8 px right, each 80x48 mouth 8 px right and down.
MODES = md_screens.MOUTH_LABELS + (('ENDLESS', 'PUYO'),)       # as on Saturn
MOUTH_MAPS = ((2, 3, 4), (5, 6, 7), (8, 9, 10), (12, 13, 14))   # frames 0-2 of each mode; map 11: mouth shut


def mode_select(pat, tbl):
    """the Mode Select screens (image lines) for the original PAT and TBL"""
    old = [map_img(pat, tbl, k) for k in range(len(maps(tbl)))]
    new = [[row[:] for row in img] for img in old]
    for y, row in enumerate(md_screens.mode_select_header()):
        new[0][y][8:8 + len(row)] = row
    template = [[row[8:88] for row in old[k][8:56]] for k in MOUTH_MAPS[2]]     # OPTIONS, as on Mega Drive
    for ks, mouths in zip(MOUTH_MAPS, md_screens.mode_select_mouths(template, MODES)):
        for f, (k, img) in enumerate(zip(ks, mouths)):
            for r0, c0, cw, ch in md_screens.MOUTH_AREAS[f]:
                for y in range(8 * r0, 8 * (r0 + ch)):
                    new[k][8 + y][8 + 8 * c0:8 + 8 * (c0 + cw)] = img[y][8 * c0:8 * (c0 + cw)]
    return [changed_cells(o, n) for o, n in zip(old, new)]


# Sprites (.SPR): u32 group count (1 in OPT/), each group a sprite made of 16-byte records u8 w, h, u, v, u32
# flags, s16 x, y (from the sprite's centre), u32 offset of the w*h 4 bpp pixels, ended by a zero record (its last
# word ffffffff).
def _spr_heads(d):
    p = 4
    for _ in range(struct.unpack_from('<I', d)[0]):
        while d[p]:
            yield p
            p += 16
        p += 16


def spr_records(d):
    """[(w, h, offset)] of a sprite file, all groups in order"""
    return [(d[p], d[p + 1], struct.unpack_from('<I', d, p + 12)[0]) for p in _spr_heads(d)]


def spr_xy(d):
    """[(x, y)] of the records (from their sprite's centre); spr_move sets one"""
    return [struct.unpack_from('<hh', d, p + 8) for p in _spr_heads(d)]


def spr_move(d, i, x, y):
    struct.pack_into('<hh', d, list(_spr_heads(d))[i] + 8, x, y)


def _layout(d, idx):
    recs, xy = spr_records(d), spr_xy(d)
    x0, y0 = min(xy[i][0] for i in idx), min(xy[i][1] for i in idx)
    return [(recs[i], xy[i][0] - x0, xy[i][1] - y0) for i in idx]


def sprite_get(d, idx):
    """the records idx put together at their places, as one image (from their top left)"""
    parts = _layout(d, idx)
    img = [[0] * max(x + r[0] for r, x, _ in parts) for _ in range(max(y + r[1] for r, _, y in parts))]
    for r, x, y in parts:
        for k, row in enumerate(spr_get(d, r)):
            img[y + k][x:x + r[0]] = row
    return img


def sprite_put(d, idx, img):
    """img cut into the records idx at their places (img's top left on theirs); every pixel of it must land in one"""
    parts = _layout(d, idx)
    w, h = max(x + r[0] for r, x, _ in parts), max(y + r[1] for r, _, y in parts)
    assert len(img) <= h and len(img[0]) <= w, 'image larger than the sprite'
    full = [row + [0] * (w - len(row)) for row in img] + [[0] * w for _ in range(h - len(img))]
    covered = set()
    for r, x, y in parts:
        spr_put(d, r, [row[x:x + r[0]] for row in full[y:y + r[1]]])
        covered |= {(x + i, y + j) for i in range(r[0]) for j in range(r[1])}
    assert all((x, y) in covered for y, row in enumerate(full) for x, v in enumerate(row) if v), 'ink outside'


def spr_get(d, rec):
    w, h, off = rec
    return [[d[off + (y * w + x) // 2] >> 4 * (x & 1) & 15 for x in range(w)] for y in range(h)]


def spr_put(d, rec, img):
    w, h, off = rec
    assert len(img) == h and all(len(r) == w for r in img), 'sprite image must be %dx%d' % (w, h)
    d[off:off + w * h // 2] = bytes(r[x] | r[x + 1] << 4 for r in img for x in range(0, w, 2))


def _placed_img(text, outline, max_w):
    """text_img for a sprite of width max_w: adds 1 px on the right when room so the last letter keeps its outline"""
    if outline and 8 * len(text) < max_w:
        return [r[:8 * len(text) + 1] for r in text_img(text + ' ', outline)]
    return text_img(text, outline)


def place(img, text, x, y, outline, right=False):
    """text drawn into img at (x, y) (right: its right edge at x)"""
    t = _placed_img(text, outline, len(img[0]))
    if right:
        x -= len(t[0])
    assert 0 <= x and x + len(t[0]) <= len(img[0]) and y + 16 <= len(img), 'no room for %r' % text
    for k, row in enumerate(t):
        img[y + k][x:x + len(row)] = row


HARDNESS = ('NORMAL', 'HARD', 'HARD CAP')       # OPT/HUTUU.SPR 0-2, as on Mega Drive (right-aligned values)
VIDEOS = ('PUYO PUYO TSUU TV AD', 'HIGH-TECH STRATEGY')     # OPT/OP_PUYO.SPR 3, lines at y 0 and 24
AAA_ITEM = 'A MESSAGE FROM AAA'                 # OPT/OP_PUYO.SPR 4, between the hearts (x 0-15 and 192-207)


def apply_opt_sprites(hutuu, op_puyo):
    """(HUTUU.SPR, OP_PUYO.SPR) in English: the rule editor's nuisance values, the OPTION 1/2 items"""
    h, o = bytearray(hutuu), bytearray(op_puyo)
    for rec, word in zip(spr_records(h), HARDNESS):
        img = [[0] * rec[0] for _ in range(rec[1])]
        place(img, word, rec[0], 0, 1, right=True)
        spr_put(h, rec, img)
    recs = spr_records(o)
    img = [[0] * recs[3][0] for _ in range(recs[3][1])]
    for y, title in zip((0, 24), VIDEOS):
        place(img, title, 0, y, 1)
    spr_put(o, recs[3], img)
    old = spr_get(o, recs[4])
    end = 16 + 8 * len(AAA_ITEM) + 1    # +1 px for the last letter's right outline; right heart moves up against it
    img = [row[:16] + [0] * (end - 16) + row[192:] + [0] * (192 - end) for row in old]
    place(img, AAA_ITEM, 16, 0, 1)
    spr_put(o, recs[4], img)
    return bytes(h), bytes(o)


def rule_select(spr):
    """GM/MENU.DAT entry 22 (SPR) in English: the Mega Drive header (264x24: records 0 and 1, 240 + 24 px wide) and
    the six rule lines (records 2-7, 144x16: the Mega Drive's 18x2 tiles), same palette"""
    d = bytearray(spr)
    recs = spr_records(d)
    hdr = md_screens.rule_select_header()
    spr_put(d, recs[0], [row[:240] for row in hdr])
    spr_put(d, recs[1], [row[240:] for row in hdr])
    for rec, (_, text) in zip(recs[2:8], md_screens.SPECIAL_RULES):
        spr_put(d, rec, md_screens.render_rule_line_md(text, 18))
    return bytes(d)


def face_records(d):
    """GM/FACE.DAT entry: u32 frame count, then 12-byte rects (x, y, w, h, off), 0xffffffff at +8 ends each frame"""
    out, p = [], 4
    for _ in range(struct.unpack_from('<I', d)[0]):
        while struct.unpack_from('<I', d, p + 8)[0] != 0xffffffff:
            _, _, w, h, off = struct.unpack_from('<4HI', d, p)
            out.append((w, h, off))
            p += 12
        p += 12
    return out


def _nomi_panel(d, rec):
    """replace ここにいる (colour 0xa) with I'M HERE in Nomi's 80x56 portrait record"""
    img = spr_get(d, rec)
    for y in range(24, 32):
        img[y] = [0 if v == 0xa else v for v in img[y]]
    for y, row in enumerate(labels.tiny_strip("I'M HERE", 40, 0xa)):
        for x, v in enumerate(row):
            if v:
                img[24 + y][24 + x] = v
    spr_put(d, rec, img)


def nomi_face(face):
    """GM/FACE.DAT entry 3: frame 3 is Nomi's 80x56 portrait (ここにいる -> I'M HERE)"""
    d = bytearray(face)
    _nomi_panel(d, face_records(d)[3])
    return bytes(d)


def nomi_allface(allface):
    """GM/ALLFACE.DAT: 38 raw 80x56 4bpp rival portraits; slot 3 is Nomi (same pixels as FACE.DAT 3 frame 3)"""
    d = bytearray(allface)
    _nomi_panel(d, (80, 56, 3 * 80 * 56 // 2))
    return bytes(d)


def nomi_chr(spr):
    """GM/CHR.DAT entry 3: Nomi's blown-up battle sprites (4: やった -> YAY!, 5: ばたんきゅ~ -> OH NO!)"""
    d = bytearray(spr)
    recs = spr_records(d)
    yay = labels.render('YAY!', 48, 24, 0xa, 1, shine=0xd)
    for x in range(48):
        for y in range(23, -1, -1):
            if yay[y][x] == 0xa:
                yay[y][x] = 8
                break
    spr_put(d, recs[4], [[0] * 48 for _ in range(4)] + yay + [[0] * 48 for _ in range(4)])
    spr_put(d, recs[5], labels.nomi_oh_no_img())
    return bytes(d)


# SHOW/SHOW.FLD: LE (offset, size) table (same 158 entries as Saturn PUYOSHOW.FLD); skit sprite sets are
# uncompressed: u32 1, u32 colour count, BGR555 palette, 20-byte records (idx, pal, w, h, uv, tpage, off), 4bpp pixels
SHOW_ENTRIES = 158
SHOW_CAPTION_X = (8, bytes.fromhex('03a0cf0100010000'), bytes.fromhex('03a0cf01f0000000'))
SHOW_ROCK_SPAWN = bytes.fromhex('0315cb01a6009e00')


def show_unpack(fld):
    return [fld[o:o + s] for o, s in (struct.unpack_from('<2I', fld, i * 8) for i in range(SHOW_ENTRIES))]


def show_pack(ents, total_size):
    """pack 158 SHOW.FLD entries on 0x800 sector boundaries within total_size"""
    assert len(ents) == SHOW_ENTRIES
    hdr = bytearray(0x800)
    out = bytearray(0x800)
    for i, e in enumerate(ents):
        struct.pack_into('<2I', hdr, i * 8, len(out), len(e))
        out += e + bytes(-len(e) % 0x800)
    assert len(out) <= total_size, 'SHOW.FLD grows by %d bytes' % (len(out) - total_size)
    out[:0x800] = hdr
    return bytes(out + bytes(total_size - len(out)))


def show_sprites(d):
    """(palette, {idx: (pal_base, w, h, off)}) of an uncompressed SHOW.FLD skit sprite set"""
    n_col = struct.unpack_from('<I', d, 4)[0]
    pal = [(c & 31, c >> 5 & 31, c >> 10 & 31) for c in struct.unpack_from('<%dH' % n_col, d, 8)]
    return pal, {idx: (pb, w, h, off) for idx, pb, w, h, _, _, _, off in _show_records(d, n_col)}


def _show_records(d, n_col):
    p, end = 8 + 2 * n_col, len(d)
    while p + 20 <= end:
        idx, pb, w, h, uv, tp, off = struct.unpack_from('<I4HII', d, p)
        if off < p + 20 or off + w * h // 2 > len(d):
            break
        yield [idx, pb, w, h, uv & 0xff, uv >> 8, tp, off]
        end, p = min(end, off), p + 20


def show_sprites_update(d, edits):
    """update sprite images {idx: img} in a SHOW.FLD sprite set; resized sprites move to free VRAM on their tpage"""
    n_col = struct.unpack_from('<I', d, 4)[0]
    recs = list(_show_records(d, n_col))
    used = {}                                               # tpage -> [(u, v, w, h)]
    for idx, _, w, h, u, v, tp, _ in recs:
        if idx not in edits or (len(edits[idx][0]), len(edits[idx])) == (w, h):
            used.setdefault(tp, []).append((u, v, w, h))
    for r in recs:
        idx, _, w, h, u, v, tp, _ = r
        if idx in edits and (len(edits[idx][0]), len(edits[idx])) != (w, h):
            W, H = len(edits[idx][0]), len(edits[idx])
            assert W % 2 == 0 and W <= 252 and H <= 255
            boxes = used.setdefault(tp, [])
            spot = next(((cu, cv) for cv in range(1, 257 - H, 2) for cu in range(4, 257 - W, 4)
                         if not any(cu < bu + bw and cu + W > bu and cv < bv + bh and cv + H > bv
                                    for bu, bv, bw, bh in boxes)), None)
            assert spot is not None, 'no free VRAM on tpage %d for sprite %d (%dx%d)' % (tp, idx, W, H)
            r[2], r[3], r[4], r[5] = W, H, spot[0], spot[1]
            boxes.append((spot[0], spot[1], W, H))
    pix_at = 8 + 2 * n_col + 20 * len(recs)
    hdr, pix = bytearray(d[:8 + 2 * n_col]), bytearray()
    for idx, pb, w, h, u, v, tp, old_off in recs:
        off = pix_at + len(pix)
        hdr += struct.pack('<I4HII', idx, pb, w, h, (v << 8) | u, tp, off)
        if idx in edits:
            img = edits[idx]
            pix += bytes(img[y][x] | img[y][x + 1] << 4 for y in range(h) for x in range(0, w, 2))
        else:
            pix += d[old_off:old_off + w * h // 2]
    return bytes(hdr + pix)


def show_skit_art(ents):
    """apply all English SHOW.FLD skit signs, captions, and SFX in-place on unpacked ents list"""
    for entry, signs in skit_art.SIGNS.items():
        pal, recs = show_sprites(ents[entry])
        ents[entry] = show_sprites_update(ents[entry], {
            k: skit_art.sign(spr_get(ents[entry], recs[k][1:]), lines, pal[recs[k][0]:recs[k][0] + 16])
            for k, lines in signs.items()})
    for entry, caps in skit_art.CAPTIONS.items():
        _, recs = show_sprites(ents[entry])
        ents[entry] = show_sprites_update(ents[entry], {
            k: skit_art.caption(recs[k][1], recs[k][2], text, 7, 8, skit_art.CAPTION_CENTRE[k])
            for k, text in caps.items()})
    for entry, old, new in (skit_art.CAPTION_HOLD, SHOW_CAPTION_X):
        assert ents[entry].count(old) == 1, (entry, old.hex())
        ents[entry] = ents[entry].replace(old, new)
    # Schezo (107): PERVERT / TERRIBLE above the kept kana
    _, recs = show_sprites(ents[skit_art.SCHEZO])
    ents[skit_art.SCHEZO] = show_sprites_update(ents[skit_art.SCHEZO], {
        k: skit_art.schezo_img(spr_get(ents[skit_art.SCHEZO], recs[k][1:]), word)
        for k, word in skit_art.SCHEZO_SIGNS.items()})
    # Draco (15), Nasu Grave (61), Lycanthrope (73), Rulue (91)
    for entry, signs in skit_art.SIGN_WORDS.items():
        _, recs = show_sprites(ents[entry])
        ents[entry] = show_sprites_update(ents[entry], {
            k: skit_art.sign_word_img(spr_get(ents[entry], recs[k][1:]), *args)
            for k, args in signs.items()})
    # Masked Satan (42/43)
    _, recs = show_sprites(ents[43])
    kana = {k: spr_get(ents[43], recs[k][1:]) for k in skit_art.MASKED_KANA}
    ents[43] = show_sprites_update(ents[43], skit_art.masked_imgs(kana))
    for move in skit_art.MASKED_MOVES:
        assert ents[42].count(move) == 1
        ents[42] = ents[42].replace(move, skit_art.MASKED_CORNER + move[5:])
    # Mini Zombie (46/47)
    _, recs = show_sprites(ents[47])
    ents[47] = show_sprites_update(ents[47], {36: skit_art.rock_img(spr_get(ents[47], recs[36][1:]))})
    assert ents[46].count(SHOW_ROCK_SPAWN) == 1
    ents[46] = ents[46].replace(
        SHOW_ROCK_SPAWN, SHOW_ROCK_SPAWN[:4] + bytes([0xa6 - skit_art.ROCK_GROW, 0]) + SHOW_ROCK_SPAWN[6:])
    # Zombie (143)
    _, recs = show_sprites(ents[143])
    ents[143] = show_sprites_update(ents[143], {25: skit_art.zombie_img(spr_get(ents[143], recs[25][1:]))})


EFFECT01 = 'EF/EFFECT01.SPR'    # the 30分経過 banner that scrolls across Skylla's hot spring skit (Tsuu)
EFFECT01_PARTS = ((0, 240, 0x2c, 0x64), (240, 16, 0x40, 0x1e64))     # x in the banner, w, record, pixels (h 64)


def thirty_minutes(spr):
    """EF/EFFECT01.SPR: 30分経過 -> THIRTY MINUTES / LATER (Saturn's EFFECT.DAT wording and title font) at 2x, the
    largest that fits the 256x64 banner; ink 15 on 0 like the kanji"""
    d = bytearray(spr)
    img = [[0] * 256 for _ in range(64)]
    for line, y0 in (('THIRTY MINUTES', 4), ('LATER', 34)):
        m = skit_art.text_mask(line)
        x0 = (256 - 2 * len(m[0])) // 2
        skit_art.draw_scaled(img, m, 2, x0, y0, 15)
    for bx, w, rec, off in EFFECT01_PARTS:
        assert struct.unpack_from('<2H', d, rec + 2) == (w, 64) and struct.unpack_from('<I', d, rec + 12)[0] == off
        d[off:off + w * 32] = bytes(img[y][bx + x] | img[y][bx + x + 1] << 4 for y in range(64) for x in range(0, w, 2))
    return bytes(d)


# OP/DEMO.DAT entry 19 (title logo): replace groups 0-1 (ぷ, よ) with arcade logo_puyo.png (Pu, yo) and blank
# groups 2-4 (the 3 red puyo frames); groups 5-8 (通 + green puyos, from offset 0x0df4) stay untouched.
# Each tuple: (record offset in header, w, h, u, v, x, y, group_idx, sx, sy)
_LOGO_RECS = (
    (0x004, 32, 24,   0,  0,  2, -13, 0,  0,  0),
    (0x014, 32, 24,  32,  0,  2,  11, 0,  0, 24),
    (0x024, 32,  8,  64,  0,  2,  35, 0,  0, 48),
    (0x034, 24, 32,   0, 24, 34,  11, 0, 32, 24),
    (0x054, 24, 32,  24, 24, -4,  11, 1, 50, 24),
    (0x064, 24, 24,  96,  0, 20,  11, 1, 74, 24),
    (0x074, 24,  8, 120,  0, 20,  35, 1, 74, 48),
    (0x084, 16,  8, 144,  0, -4,  43, 1, 50, 56),
)


def title_logo(spr):
    """OP/DEMO.DAT entry 19 (SPR): English 'Puyo Puyo 通' logo (no-red-puyos), reusing assets/gfx/logo_puyo.png"""
    d = bytearray(spr)
    gimgs = logo._split_groups(png.read(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'gfx', 'logo_puyo.png')))
    at = 0x01f4
    d[at:0x0df4] = bytes(0x0df4 - at)
    for p, w, h, u, v, x, y, gi, sx, sy in _LOGO_RECS:
        d[p:p + 4] = bytes((w, h, u, v))
        struct.pack_into('<2hI', d, p + 8, x, y, at)
        spr_put(d, (w, h, at), [(row[sx:sx + w] + [0] * w)[:w] for row in gimgs[gi][sy:sy + h]])
        at += w * h // 2
    for p in (0x0a4, 0x0c4, 0x0e4):             # blank the 3 red puyo frames at unused VRAM (216, 0)
        d[p:p + 4] = bytes((8, 8, 216, 0))
        struct.pack_into('<I', d, p + 12, at)
        at += 32
    assert at <= 0x0df4, 'title_logo overflow: 0x%x' % at
    return bytes(d)


# Custom rounded vector-stroke glyphs for OP/END.DAT (Normal bad end) in normalized [0..1] x [0..1]
_END_BRUSH = {
    'A': (((0.10, 0.96), (0.50, 0.04)), ((0.50, 0.04), (0.90, 0.96)), ((0.28, 0.62), (0.72, 0.62))),
    'a': (((0.08, 0.96), (0.50, 0.04)), ((0.50, 0.04), (0.92, 0.96)), ((0.24, 0.66), (0.76, 0.66))),
    'I': (((0.50, 0.05), (0.50, 0.95)),),
    'M': (((0.10, 0.96), (0.12, 0.06)), ((0.12, 0.06), (0.50, 0.56)),
          ((0.50, 0.56), (0.88, 0.06)), ((0.88, 0.06), (0.90, 0.96))),
    'F': (((0.18, 0.96), (0.18, 0.06)), ((0.18, 0.06), (0.86, 0.06)), ((0.18, 0.48), (0.72, 0.48))),
    'O': (((0.50, 0.04), (0.04, 0.04), (0.04, 0.96), (0.50, 0.96)),
          ((0.50, 0.96), (0.96, 0.96), (0.96, 0.04), (0.50, 0.04))),
    'R': (((0.16, 0.96), (0.16, 0.06)),
          ((0.16, 0.06), (0.92, 0.04), (0.92, 0.52), (0.16, 0.52)), ((0.48, 0.52), (0.88, 0.96))),
    'T': (((0.08, 0.06), (0.92, 0.06)), ((0.50, 0.06), (0.50, 0.96))),
    'H': (((0.16, 0.05), (0.16, 0.95)), ((0.84, 0.05), (0.84, 0.95)), ((0.16, 0.50), (0.84, 0.50))),
    'E': (((0.18, 0.06), (0.18, 0.94)), ((0.18, 0.06), (0.86, 0.06)),
          ((0.18, 0.49), (0.74, 0.49)), ((0.18, 0.94), (0.86, 0.94))),
    'P': (((0.18, 0.96), (0.18, 0.06)), ((0.18, 0.06), (0.94, 0.04), (0.94, 0.56), (0.18, 0.55))),
    'L': (((0.18, 0.05), (0.18, 0.94)), ((0.18, 0.94), (0.86, 0.94))),
    'D': (((0.16, 0.06), (0.16, 0.94)), ((0.16, 0.06), (0.96, 0.06), (0.96, 0.94), (0.16, 0.94))),
    'S': (((0.84, 0.16), (0.64, -0.02), (0.12, 0.04), (0.14, 0.28)),
          ((0.14, 0.28), (0.16, 0.50), (0.86, 0.48), (0.86, 0.74)),
          ((0.86, 0.74), (0.86, 0.98), (0.34, 1.00), (0.12, 0.84))),
    'N': (((0.16, 0.96), (0.16, 0.06)), ((0.16, 0.06), (0.84, 0.94)), ((0.84, 0.94), (0.84, 0.05))),
    '!': (((0.50, 0.05), (0.50, 0.65)), ((0.50, 0.90), (0.50, 0.91))),
}
_END_STRAIGHT = {
    'T': (((0.06, 0.06), (0.94, 0.06)), ((0.50, 0.06), (0.50, 0.94))),
    'H': (((0.14, 0.06), (0.14, 0.94)), ((0.86, 0.06), (0.86, 0.94)), ((0.14, 0.50), (0.86, 0.50))),
    'E': (((0.18, 0.06), (0.18, 0.94)), ((0.18, 0.06), (0.86, 0.06)),
          ((0.18, 0.50), (0.76, 0.50)), ((0.18, 0.94), (0.86, 0.94))),
    'N': (((0.14, 0.94), (0.14, 0.06)), ((0.14, 0.06), (0.86, 0.94)), ((0.86, 0.94), (0.86, 0.06))),
    'D': (((0.16, 0.06), (0.16, 0.94)), ((0.16, 0.06), (0.94, 0.06), (0.94, 0.94), (0.16, 0.94))),
}


def _end_stroke(mask, pts, r):
    """Exact continuous signed-distance rasterization to smooth rounded capsules (zero discrete stamp lips)."""
    h, w, n, r2 = len(mask), len(mask[0]), len(pts), r * r
    if n == 2:
        poly = pts
    else:
        poly = []
        for s in range(17):
            t, u = s / 16.0, 1.0 - s / 16.0
            if n == 3:
                poly.append((u * u * pts[0][0] + 2 * u * t * pts[1][0] + t * t * pts[2][0],
                             u * u * pts[0][1] + 2 * u * t * pts[1][1] + t * t * pts[2][1]))
            else:
                poly.append((u ** 3 * pts[0][0] + 3 * u * u * t * pts[1][0] + 3 * u * t * t * pts[2][0] + t ** 3 * pts[3][0],
                             u ** 3 * pts[0][1] + 3 * u * u * t * pts[1][1] + 3 * u * t * t * pts[2][1] + t ** 3 * pts[3][1]))
    segs = [(poly[i][0], poly[i][1], poly[i + 1][0], poly[i + 1][1]) for i in range(len(poly) - 1)]
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    for py in range(max(0, int(math.floor(min(ys) - r - 1))), min(h, int(math.ceil(max(ys) + r + 1)) + 1)):
        fy = py + 0.5
        for px in range(max(0, int(math.floor(min(xs) - r - 1))), min(w, int(math.ceil(max(xs) + r + 1)) + 1)):
            fx = px + 0.5
            for ax, ay, bx, by in segs:
                vx, vy = bx - ax, by - ay
                l2 = vx * vx + vy * vy
                t = 0.0 if l2 == 0.0 else max(0.0, min(1.0, ((fx - ax) * vx + (fy - ay) * vy) / l2))
                if (fx - ax - t * vx) ** 2 + (fy - ay - t * vy) ** 2 <= r2:
                    mask[py][px] = 1
                    break


def _clean_nubs(mask):
    """Remove any isolated 1px nub (fill pixel with <= 1 cardinal neighbor)."""
    h, w = len(mask), len(mask[0])
    drop = [(x, y) for y in range(h) for x in range(w) if mask[y][x]
            and sum(1 for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))
                    if 0 <= x + dx < w and 0 <= y + dy < h and mask[y + dy][x + dx]) <= 1]
    for x, y in drop:
        mask[y][x] = 0


def _end_glyph(mask, ch, x, y, w, h, r, tilt=0.0, table=_END_BRUSH):
    ca, sa = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    cx, cy = x + w * 0.5, y + h * 0.5
    for stroke in table[ch]:
        _end_stroke(mask, [((x + u * w - cx) * ca - (y + v * h - cy) * sa + cx,
                            (x + u * w - cx) * sa + (y + v * h - cy) * ca + cy) for u, v in stroke], r)


def end_bad_top(pat, tbl):
    """OP/END.DAT 0/1 (Normal bad end): remove てっぺん furigana, replace ぺっ -> glossy PTOO! behind Arle
    (zero Arle pixels touched) and おしまい -> rounded THE END with subtle corner anti-aliasing."""
    old = map_img(pat, tbl, 0)
    new = [r[:] for r in old]
    for y in range(12, 40):                                             # てっぺん (furigana above Arle's hair)
        new[y][148:224] = [0] * 76
    for y in range(184, 218):                                           # おしまい
        new[y][106:215] = [0] * 109
    pe = {(x, y) for y in range(112, 184) for x in range(190, 290) if new[y][x] in (10, 11, 12, 15)}
    for x, y in pe:
        new[y][x] = 0
    pe_edge = {(x + dx, y + dy) for x, y in pe for dy in (-1, 0, 1) for dx in (-1, 0, 1)
               if 0 <= x + dx < 320 and 0 <= y + dy < 224 and new[y + dy][x + dx] == 1
               and not any(0 <= x + dx + ddx < 320 and 0 <= y + dy + ddy < 224
                           and new[y + dy + ddy][x + dx + ddx] not in (0, 1)
                           for ddy in (-1, 0, 1) for ddx in (-1, 0, 1))}
    for x, y in pe_edge:
        new[y][x] = 0
    H, W = 224, 320
    pmask = [[0] * W for _ in range(H)]
    for args in (('P', 196, 138, 17, 35, 3.6, -7), ('T', 215, 134, 16, 33, 3.4, -3),
                 ('O', 233, 137, 17, 33, 3.6, 4), ('O', 252, 134, 17, 33, 3.6, -5),
                 ('!', 273, 129, 9, 36, 3.3, 8)):
        _end_glyph(pmask, *args)
    _clean_nubs(pmask)
    player = [[0] * W for _ in range(H)]
    for y in range(H):
        for x in range(W):
            if pmask[y][x]:
                be = (y + 2 >= H or not pmask[y + 2][x]) or (x + 2 >= W or not pmask[y][x + 2])
                bd = (y + 1 >= H or not pmask[y + 1][x]) and (x + 1 >= W or not pmask[y][x + 1])
                player[y][x] = 12 if bd else 11 if be else 10
    player = labels.ring(player, 1, {10, 11, 12})
    gmask = [[0] * W for _ in range(H)]
    for pts in (((199, 145), (199, 152)), ((205, 140), (210, 141)), ((218, 136), (224, 135)),
                ((236, 143), (239, 139), (244, 139)), ((255, 141), (258, 137), (263, 136)), ((278, 134), (277, 142))):
        _end_stroke(gmask, pts, 0.7)
    for y in range(H):
        for x in range(W):
            if gmask[y][x] and player[y][x] == 10:
                player[y][x] = 15
            if player[y][x] and not new[y][x]:                          # strictly behind Arle
                new[y][x] = player[y][x]
    emask = [[0] * W for _ in range(H)]
    for ch, x in (('T', 108), ('H', 124), ('E', 140), ('E', 162), ('N', 177), ('D', 193)):
        _end_glyph(emask, ch, x, 190, 12 if ch == 'E' else 13, 22, 2.3, 0, _END_STRAIGHT)
    _clean_nubs(emask)
    elayer = [[0] * W for _ in range(H)]
    for y in range(H):
        for x in range(W):
            if emask[y][x]:
                co = sum(1 for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))
                         if not (0 <= x + dx < W and 0 <= y + dy < H and emask[y + dy][x + dx]))
                elayer[y][x] = 8 if co >= 2 else 4
    elayer = labels.ring(elayer, 1, {4, 8})
    for y in range(H):
        for x in range(W):
            if elayer[y][x]:
                new[y][x] = elayer[y][x]
    return [changed_cells(old, new)]


def end_bad_tower(pat, tbl):
    """OP/END.DAT 2/3 (Normal bad end): めざせ頂上サタン様 -> custom rounded AIM FOR THE TOP! / TO LORD SATAN!"""
    old = map_img(pat, tbl, 0)
    new = [r[:] for r in old]
    for y in range(134):
        for x in range(320):
            if new[y][x] in (13, 14) or (
                new[y][x] == 1 and not any(0 <= y + dy < 224 and 0 <= x + dx < 320 and old[y + dy][x + dx] in (2, 3, 4, 5, 6)
                                           for dy in range(-2, 3) for dx in range(-2, 3))):
                new[y][x] = 7
    H, W = 224, 320
    mask = [[0] * W for _ in range(H)]
    for args in (
        ('A', 9, 25, 22, 68, 2.5, -5), ('I', 35, 21, 10, 61, 2.5, -3), ('M', 49, 16, 27, 54, 2.5, -3),
        ('F', 83, 10, 16, 42, 2.3, -2), ('O', 102, 8, 17, 38, 2.3, 0), ('R', 123, 7, 16, 36, 2.3, -1),
        ('T', 149, 7, 16, 36, 2.3, 0), ('H', 168, 7, 16, 37, 2.3, 0), ('E', 188, 8, 15, 37, 2.3, 1),
        ('T', 213, 9, 18, 39, 2.3, 0), ('O', 234, 10, 19, 39, 2.3, 2), ('P', 257, 11, 18, 40, 2.3, 3),
        ('!', 282, 10, 10, 41, 2.4, 5),
        ('T', 194, 54, 12, 25, 2.2, 0), ('O', 210, 54, 13, 25, 2.2, 1),
        ('L', 234, 54, 12, 26, 2.2, 0), ('O', 250, 55, 14, 26, 2.2, 2),
        ('R', 268, 56, 14, 27, 2.2, 3), ('D', 286, 58, 14, 27, 2.2, 4),
        ('S', 229, 85, 12, 26, 2.1, 0), ('a', 243, 86, 15, 27, 2.0, 1),
        ('T', 259, 87, 11, 26, 2.1, 2), ('a', 271, 88, 15, 27, 2.0, 3),
        ('N', 288, 90, 13, 27, 2.1, 4), ('!', 305, 91, 7, 27, 2.1, 6),
    ):
        _end_glyph(mask, *args)
    _clean_nubs(mask)
    edge = [[0] * W for _ in range(H)]
    for y in range(H):
        for x in range(W):
            if mask[y][x]:
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    if 0 <= y + dy < H and 0 <= x + dx < W and not mask[y + dy][x + dx]:
                        edge[y + dy][x + dx] = 1
    for y in range(H):
        for x in range(W):
            if (mask[y][x] or edge[y][x]) and y + 3 < H and x + 3 < W and new[y + 3][x + 3] == 7:
                new[y + 3][x + 3] = 14
    for y in range(H):
        for x in range(W):
            if new[y][x] in (7, 14):
                if edge[y][x]:
                    new[y][x] = 1
                elif mask[y][x]:
                    co = sum(1 for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))
                             if not (0 <= x + dx < W and 0 <= y + dy < H and mask[y + dy][x + dx]))
                    new[y][x] = 14 if co >= 2 else 13
    return [changed_cells(old, new)]


def title_stamp(spr):
    """OP/DEMO.DAT entry 31 (SPR, 128x64): 決定盤 tilted anti-aliased stamp -> DEFINITIVE EDITION"""
    d = bytearray(spr)
    img = png.read(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'gfx', 'ps1_stamp.png'))
    spr_put(d, spr_records(d)[0], img)
    return bytes(d)
