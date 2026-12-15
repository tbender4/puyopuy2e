"""English Spleen fonts: 8x16 and 6x12, one byte per row (MSB left).

From Spleen 8x16 (font/spleen-8x16.bdf, BSD 2-clause, by Frederic Cambus), plus the corner
brackets 『 』 the profiles put around a name, at the codes of '{' and '}'."""
import functools, os

HERE = os.path.dirname(os.path.abspath(__file__))

BRACKET_OPEN = [0x00, 0x00, 0x7e, 0x42, 0x5e, 0x50, 0x50, 0x50,
                0x50, 0x50, 0x50, 0x50, 0x70, 0x00, 0x00, 0x00]
BRACKET_CLOSE = [0x00, 0x00, 0x0e, 0x0a, 0x0a, 0x0a, 0x0a, 0x0a,
                 0x0a, 0x0a, 0x7a, 0x42, 0x7e, 0x00, 0x00, 0x00]


def load_bdf(path):
    glyphs, code, rows, in_bitmap = {}, None, [], False
    for line in open(path, encoding='latin-1'):
        line = line.strip()
        if line.startswith('ENCODING'):
            code = int(line.split()[1])
        elif line == 'BITMAP':
            in_bitmap, rows = True, []
        elif line == 'ENDCHAR':
            in_bitmap = False
            glyphs[code] = rows
        elif in_bitmap:
            rows.append(int(line, 16))
    return glyphs


@functools.lru_cache(None)
def font():
    """{code: 16 row bytes} for the codes 0x20-0x7e"""
    bdf = load_bdf(os.path.join(HERE, '..', 'font', 'spleen-8x16.bdf'))
    out = {c: bytes(bdf[c]) for c in range(0x20, 0x7f)}
    out[ord('{')] = bytes(BRACKET_OPEN)
    out[ord('}')] = bytes(BRACKET_CLOSE)
    return out


def line_img(text, colour=15):
    """text in Spleen 8x16: 16 rows of 8 px per character, colour on 0"""
    g = font()
    return [[colour * (g[ord(ch)][y] >> (7 - x) & 1) for ch in text for x in range(8)] for y in range(16)]


MACRONS = {'ā': 'a', 'ō': 'o', 'ū': 'u'}   # Spleen has ASCII only


def text_columns(s):
    """16-row bitmap of s in Spleen 8x16, each glyph trimmed to its ink + 1 px, spaces 4 px"""
    f = font()
    cols = []
    for ch in s:
        if ch == ' ':
            cols += [[0] * 16] * 4
            continue
        base = MACRONS.get(ch, ch)
        rows = bytearray(f[ord(base)])
        if base != ch:                          # a macron 2 rows above the x-height
            rows[3] |= rows[7] | rows[8] | rows[9]
        ink = [c for c in range(8) if any(r >> (7 - c) & 1 for r in rows)]
        for c in range(ink[0], ink[-1] + 1):
            cols.append([15 if rows[y] >> (7 - c) & 1 else 0 for y in range(16)])
        cols.append([0] * 16)
    return cols[:-1]


@functools.lru_cache(None)
def font6():
    return load_bdf(os.path.join(HERE, '..', 'font', 'spleen-6x12.bdf'))


def small_text(s, colour=1, tall=False, gap=1):
    """columns of s in Spleen 6x12 (12 rows; tall: row 5 doubled, 13 rows), glyphs trimmed to
    their ink + gap px, spaces 3 px"""
    cols = []
    for ch in s:
        if ch == ' ':
            cols += [[0] * (13 if tall else 12)] * 3
            continue
        rows = font6()[ord(ch)]
        rows = rows[:6] + rows[5:] if tall else rows
        ink = [c for c in range(8) if any(r >> (7 - c) & 1 for r in rows)]
        for c in range(ink[0], ink[-1] + 1):
            cols.append([colour if rows[y] >> (7 - c) & 1 else 0 for y in range(len(rows))])
        cols += [[0] * len(rows)] * gap
    return cols[:-gap] if gap else cols
