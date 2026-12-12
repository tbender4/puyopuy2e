"""Credits in the arcade TEST SYSTEM menu, the Mega Drive GAME OPTION page and the Saturn and
PlayStation OPTION pages: three lines of an 8x8 icon and a handle, bottom right, drawn by the menu's own
text routine (no new code). Saturn and PlayStation use ICONS, HANDLES and pixels() from here
(saturn_build._apply_credits, ps1_build.apply_credits).

That routine (arcade 0x13e0, MD 0x14c2) draws bytes 0x80-0xbf as tiles 0x500 + (n & 0x3f) and bytes
0xc0-0xfd as tiles 0x0c0-0x0fd; `^d` switches to palette line d. Each build loads tiles() where its
bytes point; apply() copies the page's text list with the three lines added and repoints it."""
import struct
import gfx

# 6x7 or 7x7 like the font's glyphs ('#' = fill), drawn from x 1 with the font's outline
ICONS = (
    ['.#..#.',      # GitHub
     '.####.',
     '######',
     '######',
     '.####.',
     '#.##..',
     '.###..'],
    ['###..#',      # X
     '.##.#.',
     '..##..',
     '..##..',
     '.#.##.',
     '#..###',
     '......'],
    ['.#####.',     # YouTube
     '##.####',
     '##..###',
     '##...##',
     '##..###',
     '##.####',
     '.#####.'],
)
HANDLES = (b'ZANAC', b'TBENDER95', b'DOMINO054')
ROW, COL = 20, 29           # first line (arcade; MD 24, beside its help lines); the icon's column, its handle follows
FILL, OUTLINE = 15, 1       # the font's pixel values
WHITE = b'3'                # palette line of the menu items on the arcade, white on both


def pixels(icon, fill=FILL):
    """8x8 pixel values: the icon from x 1 in colour fill, outlined like the font (8-neighbour)"""
    g = [[0] * 8 for _ in range(8)]
    for y, line in enumerate(icon):
        for x, ch in enumerate(line):
            if ch == '#':
                g[y][x + 1] = fill
    for y in range(8):
        for x in range(8):
            if not g[y][x] and any(g[y + dy][x + dx] == fill for dy in (-1, 0, 1) for dx in (-1, 0, 1)
                                   if 0 <= y + dy < 8 and 0 <= x + dx < 8):
                g[y][x] = OUTLINE
    return g


def tiles():
    """the icons as 4 bpp tiles"""
    data = bytearray(len(ICONS) * gfx.TILE)
    for k, icon in enumerate(ICONS):
        gfx.tile_put(data, k, pixels(icon))
    return bytes(data)


def apply(prog, list_ptr, code, red, at, end, row=ROW):
    """the list the long at list_ptr points to, copied to at with the lines added (icon bytes code..,
    red: the palette line digit of the YouTube icon; row: the first line's row) and repointed.
    Returns the end of the copy."""
    at += at & 1
    src = struct.unpack_from('>I', prog, list_ptr)[0]
    lst = bytearray(prog[src:prog.index(0xff, src)])
    for k, handle in enumerate(HANDLES):
        lst.append(0xfe)
        if (at + len(lst)) & 1:     # entries start on a word
            lst.append(0)
        colour = red if k == 2 else WHITE
        lst += struct.pack('>H', 0x80 * (row + k) + 2 * COL) + b'^' + colour + bytes([code + k]) + b'^' + WHITE + handle
    lst.append(0xff)
    assert at + len(lst) <= end, 'menu credits: no room'
    prog[at:at + len(lst)] = lst
    struct.pack_into('>I', prog, list_ptr, at)
    return at + len(lst)
