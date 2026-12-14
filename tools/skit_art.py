"""Shared Saturn and PlayStation skit artwork in palette-indexed pixels."""
import font, labels


def draw_scaled(img, mask, scale, x0, y0, colour):
    """draw mask into img blown up scale times at (x0, y0)"""
    for y, row in enumerate(mask):
        for x, v in enumerate(row):
            if v:
                for dy in range(scale):
                    img[y0 + y * scale + dy][x0 + x * scale:x0 + (x + 1) * scale] = [colour] * scale


def text_mask(text, gap=1):
    masks = [labels.letter_mask(ch) for ch in text]
    out = [[] for _ in range(13)]
    for k, m in enumerate(masks):
        for y in range(13):
            out[y] += ([0] * gap if k else []) + m[y]
    return out


# PUYOSHOW entry -> {sprite: lines}: Nomi's signs (ここにいる as I'M HERE, as on the tower; ってば as I SAID I'M HERE!)
SIGNS = {
    69: {15: ("I'M", 'HERE'), 16: ('I SAID', "I'M HERE!")},
    71: {14: ("I'M", 'HERE'), 15: ('SHOULD', 'BE HERE'), 16: ('FOUND', 'IT!'), 17: ('MAYBE', "I'M HERE")},
}


def sign(px, lines, palette):
    """redraw a sign in the title font with a black outline, lit from the top: its brightest
    colour on the top rows of each line, then the middle, then the darkest"""
    h, w = len(px), len(px[0])
    used = {v for row in px for v in row if v > 1}
    by_light = sorted(used, key=lambda v: -sum(palette[v]))
    ramp = (by_light[0], by_light[1], by_light[len(by_light) // 2])   # the bright half, like the kana
    out = [[0] * w for _ in range(h)]
    pitch = (h - 2) // len(lines)
    for k, line in enumerate(lines):
        m = text_mask(line, 1)
        x0 = max(1, (w - len(m[0])) // 2)       # FOUND fills 40 px: its right outline is clipped
        y0 = 1 + k * pitch + (pitch - 13) // 2
        for y in range(13):
            for x, v in enumerate(m[y]):
                if v and x0 + x < w:
                    out[y0 + y][x0 + x] = ramp[0 if y < 4 else 1 if y < 9 else 2]
    return labels.ring(out, 1, set(ramp))


# PUYOSHOW 9 (Cockadoodle): the two vertical caption strips, as wrapped horizontal lines
CAPTIONS = {9: {30: "Why would you say something like that?! It's terrible! Just terrible!",
                31: "Sorry, but it's the Puyo Under- world with you!"}}
# where the Japanese text sat in each strip: (centre x, centre y)
CAPTION_CENTRE = {30: (26, 95), 31: (26, 112)}
# script entry 8 shows caption 30 for 0x78 frames, then nothing for about 117 frames before
# caption 31: hold it the whole time (English takes longer to read)
CAPTION_HOLD = (8, bytes.fromhex('01091e7800'), bytes.fromhex('01091eee00'))


def _wrap(text, width):
    lines, cur = [], ''
    for word in text.split(' '):
        trial = (cur + ' ' + word).strip() if not cur.endswith('-') else cur + word
        if cur and len(font.text_columns(trial)) > width:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + [cur]


def caption(w, h, text, fill, edge, centre):
    out = [[0] * w for _ in range(h)]
    cx, cy = centre
    lines = _wrap(text, w - 2)
    y0 = cy - 8 * len(lines)
    for k, line in enumerate(lines):
        cols = font.text_columns(line)
        x0 = min(max(1, cx - len(cols) // 2), w - 1 - len(cols))   # near cx, inside the strip
        for x, col in enumerate(cols):
            for y, v in enumerate(col):
                if v:
                    out[y0 + 16 * k + y][x0 + x] = fill
    return labels.ring(out, edge, {fill})


AIDS_TEXT = ('COURAGE AND LOVE', ('Learn about AIDS', 'Prevent AIDS', 'Support people with AIDS'))


def aids_card_img(img):
    """redraw rows 146.. of the 320x224 Act Against AIDS card with COURAGE AND LOVE and the three English bullets"""
    img = [row[:] for row in img]
    paper, ink = 15, 10                         # the card's white and black
    for y in range(146, len(img)):              # the Japanese text: rows 147-201
        img[y] = [paper] * len(img[0])
    # as the Japanese: the slogan (rows 147-165) centred on x 157, the three lines a size smaller
    # (Spleen 6x12 a row taller, capitals 9 rows) centred on 172/184/195, ending at x 230 as the
    # Japanese does, 10 px before the bar under the logo
    slogan = text_mask(AIDS_TEXT[0], 1)
    x0 = 157 - len(slogan[0]) // 2
    for y, row in enumerate(slogan):
        for x, v in enumerate(row):
            if v:
                img[150 + y][x0 + x] = ink
    lines = [font.small_text(t, tall=True) for t in AIDS_TEXT[1]]
    left = 230 - (9 + max(map(len, lines)))     # bullet 5 px + 4 px gap; ends at x 230 like the Japanese
    for cols, centre in zip(lines, (172, 184, 195)):
        for y in range(5):                      # the bullet, a 5x5 disc
            for x in range(5):
                if (x - 2) ** 2 + (y - 2) ** 2 <= 5:
                    img[centre - 2 + y][left + x] = ink
        for x, col in enumerate(cols):
            for y, v in enumerate(col):
                if v:
                    img[centre - 6 + y][left + 9 + x] = ink    # capitals on glyph rows 1-9
    return img


SCHEZO = 107            # PUYOSHOW entry: Arle calls Schezo ヘンタイ, the sign flips to タイヘン
SCHEZO_SIGNS = {52: 'PERVERT', 53: 'TERRIBLE'}
SCHEZO_NOTE = ('TL: HENTAI (PERVERT)', 'FLIPS INTO', 'TAIHEN (TERRIBLE)')
SCHEZO_STYLE = 'b'      # a: kana + TL note, b: small English above the kana, c: both
# the sign is drawn centred on its actor (measured in game: a taller sprite grows both ways),
# whose centre is about (220, 93) on screen; the note goes to the bottom right of the screen
NOTE_DX, NOTE_BOTTOM = 64, 112          # note right edge / bottom from the sign's centre: on the floor between Arle and Schezo


def _draw_cols(img, cols, x0, y0, fill, edge):
    """draw text columns into img at (x0, y0) in fill, with an edge ring"""
    layer = [[0] * len(img[0]) for _ in img]
    for x, col in enumerate(cols):
        for y, v in enumerate(col):
            if v:
                layer[y0 + y][x0 + x] = fill
    layer = labels.ring(layer, edge, {fill})
    for y, row in enumerate(layer):
        for x, v in enumerate(row):
            if v:
                img[y][x] = v


def _spleen(img, text, x0, y0, fill, edge):
    """draw text in Spleen 8x16 (capital rows 2-11) at (x0, y0), with an edge ring"""
    _draw_cols(img, font.text_columns(text), x0, y0, fill, edge)


def schezo_img(old, word, style=None, with_note=False):
    """keep the kana (the swap is the joke); b: PERVERT / TERRIBLE small above them, a: a TL
    note at the bottom right instead, c: both. The canvas grows symmetrically so the kana stay put."""
    style = style or SCHEZO_STYLE
    h, w = len(old), len(old[0])
    top = 12 if style in 'bc' else 0            # room for one Spleen capital line + edge
    half_h, half_w = h // 2 + top, 40
    if with_note:
        half_h, half_w = NOTE_BOTTOM + 2, NOTE_DX + 2
    W, H = 2 * half_w, 2 * half_h
    W += -W % 8
    img = [[0] * W for _ in range(H)]
    ox, oy = W // 2 - w // 2, H // 2 - h // 2
    for y in range(h):
        img[oy + y][ox:ox + w] = old[y]
    if style in 'bc':
        cols = len(font.text_columns(word))
        _spleen(img, word, W // 2 - cols // 2, oy - 13, 12, 1)        # the kana's yellow, black edge
    if with_note:
        for n, line in enumerate(SCHEZO_NOTE):
            cols = len(font.text_columns(line))
            _spleen(img, line, W // 2 + NOTE_DX - cols - 1, H // 2 + NOTE_BOTTOM - 13 * (3 - n) - 2, 15, 1)
    return img


# Other skit signs and sound effects: the kana stay, a small English word joins them (as PERVERT), in the sign's
# own colour with a black edge. PUYOSHOW sprite set -> {sprite: (word, fill colour, where, small, dx)}; where: 'above'
# (the sprite is anchored bottom-centre: the canvas grows up and both ways, the kana stay put), 'below' (anchored
# top-left: the canvas grows down) or (x, y), a free spot inside the sprite; small: the 6x12 font (capitals 8 px,
# not 10); dx: a shift from the centre of the kana. Words: Domino054's where he has one.
SIGN_WORDS = {
    15: {10: ('GULP!', 9, 'above', False, 0)},                          # Draco: ぎくっ
    61: {24: ('DONK!', 9, (16, 0), False, 0)},                          # Nasu Grave: どぎゃん (empty rows above it)
    73: {33: ('NOT AT ALL', 13, 'below', True, 0),                      # Lycanthrope: 全然 (Arle: "Not at all.")
         34: ('ACK!', 9, 'below', True, -12)},                          # グサッ: left, clear of the wolf's head
    91: {49: ('WAAAH!', 15, 'above', True, 0), 50: ('WAAAH!', 15, 'above', True, 0)},     # Rulue: うわーん
}
SIGN_GAP = 2            # px between the kana and the word's edge


def _word(img, word, x0, y0, fill, small):
    """draw word into img at (x0, y0) (its ink's top-left) with a black edge"""
    cols = font.small_text(word) if small else font.text_columns(word)
    top = min(y for c in cols for y, v in enumerate(c) if v)
    _draw_cols(img, cols, x0, y0 - top, fill, 1)


def _word_size(word, small):
    cols = font.small_text(word) if small else font.text_columns(word)
    ink = [y for c in cols for y, v in enumerate(c) if v]
    return len(cols), max(ink) - min(ink) + 1


def sign_word_img(old, word, fill, where, small, dx):
    h, w = len(old), len(old[0])
    rows = [y for y in range(h) if any(old[y])]
    ink = [x for x in range(w) if any(old[y][x] for y in range(h))]
    cols, tall = _word_size(word, small)
    if where == 'above':
        grow_w = -(-max(0, cols + 4 - w) // 8) * 8               # both sides by a multiple of 4: the centre stays
        grow_h = max(0, tall + 2 + SIGN_GAP - rows[0])
        W, H, ox, oy = w + grow_w, h + grow_h, grow_w // 2, grow_h
        x0, y0 = W // 2 - cols // 2 + dx, rows[0] + grow_h - SIGN_GAP - tall - 1
    elif where == 'below':
        x0 = (ink[0] + ink[-1] + 1) // 2 - cols // 2 + dx
        W = w + -(-max(0, x0 + cols + 1 - w) // 8) * 8           # wider to the right only
        x0 = max(1, x0)
        H, ox, oy = max(h, rows[-1] + SIGN_GAP + tall + 3), 0, 0
        y0 = rows[-1] + SIGN_GAP + 2
    else:
        W, H, ox, oy = w, h, 0, 0
        x0, y0 = where
        y0 += 2                                                 # (x, y): the top of an 8x16 cell
    img = [[0] * W for _ in range(H)]
    for y in range(h):
        img[oy + y][ox:ox + w] = old[y]
    _word(img, word, x0, y0, fill, small)
    return img


# Mini Zombie (PUYOSHOW 47, sprite 36): the 石 tag on the rock is redrawn as a wider tag reading ROCK (black, 6x12
# font), its box grown ROCK_GROW px to the left, the pointer to the rock kept; the tag is anchored top-left (script 46
# spawns it at (166, 158)), so the spawn moves left as much and the pointer stays put
ROCK_GROW = 16


def rock_img(old):
    img = [[0] * ROCK_GROW + row for row in old]
    left, right, top, bottom = ROCK_GROW - 13, ROCK_GROW + 15, 2, 15        # the old box: x 0-15, y 3-15; 1 row taller
    for y in range(top, bottom + 1):
        for x in range(left, right + 1):
            edge = min(x - left, right - x, y - top, bottom - y)
            img[y][x] = 1 if edge == 0 else 3 if edge == 1 else 15          # black outline, grey border, white
    for y in (14, 15):                                                      # where the pointer leaves the box
        img[y][ROCK_GROW + 8:ROCK_GROW + 16] = old[y][8:16]
    cols = font.small_text('ROCK', 1)
    x0 = (left + right + 1) // 2 - len(cols) // 2
    for x, col in enumerate(cols):
        for y, v in enumerate(col):
            if v:
                img[top + 3 + y - 1][x0 + x] = 1                            # 1 px from the border, above and below
    return img


# Masked Satan (PUYOSHOW 43) spells マスクド one kana at a time, a 2 x 2 block: sprite -> (its word, its place in the
# block). Each 32x32 kana sprite becomes the whole block (anchored top-left: script 42 moves them all to the block's
# corner), so its word sits under the block at one spot; each word starts as the one before, so it covers it.
MASKED_KANA = {55: ('MA', (32, 0)), 56: ('MAS', (32, 32)), 57: ('MASK', (0, 0)), 58: ('MASKED', (0, 32))}
MASKED_MOVES = (b'\x0c\xc0\xff\xc0\xff\x09\x37', b'\x0c\xc0\xff\xe0\xff\x09\x38', b'\x0c\xa0\xff\xe0\xff\x09\x3a')
MASKED_CORNER = b'\x0c\xa0\xff\xc0\xff'     # move (-96, -64): the block's top-left (where ク already goes)


def masked_imgs(kana):
    ink = [x + bx for k, (_, (bx, _)) in MASKED_KANA.items() for x in range(32) if any(r[x] for r in kana[k])]
    low = max(y + by for k, (_, (_, by)) in MASKED_KANA.items() for y in range(32) if any(kana[k][y]))
    x0 = (min(ink) + max(ink) + 1) // 2 - len(font.text_columns('MASKED')) // 2    # MASKED centred on the kana
    W, H = 64, low + 14
    out = {}
    for k, (word, (bx, by)) in MASKED_KANA.items():
        img = [[0] * W for _ in range(H)]
        for y in range(32):
            img[by + y][bx:bx + 32] = kana[k][y]
        _spleen(img, word, x0, low, 11, 1)
        out[k] = img
    return out


# Zombie (PUYOSHOW 143, sprite 25): the vertical ここにも。 beside the red arrow becomes plain text, as Cockadoodle's
# captions: HERE / TOO. in white with a black edge, in the 6x12 font, where the kana were (right of x ZOMBIE_X above
# the arrow's top row ZOMBIE_Y, right of the arrow's tip ZOMBIE_TIP below it)
ZOMBIE_X, ZOMBIE_Y, ZOMBIE_TIP = 92, 40, 102


def zombie_img(img):
    h, w = len(img), len(img[0])
    img = [row[:] for row in img]
    box = [(x, y) for y in range(h) for x in range(ZOMBIE_X if y < ZOMBIE_Y else ZOMBIE_TIP, w) if img[y][x]]
    x_lo, x_hi = min(x for x, _ in box), max(x for x, _ in box)
    y_lo, y_hi = min(y for _, y in box), max(y for _, y in box)
    for x, y in box:
        img[y][x] = 0
    lines = ('HERE', 'TOO.')
    y0 = (y_lo + y_hi + 1) // 2 - 11                       # two 8 px lines, 6 px apart, centred on the kana
    for n, line in enumerate(lines):
        cols, _ = _word_size(line, True)
        x0 = min((x_lo + x_hi + 1) // 2 - cols // 2, w - cols - 1)
        _word(img, line, x0, y0 + 14 * n, 15, True)
    return img
