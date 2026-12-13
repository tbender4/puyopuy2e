"""Saturn Milestone D: Game Arts cutscene art (EFFECT.DAT, PUYOSHOW.FLD) in English."""
import functools, os, struct, sys
import game_arts as ga
import font, gfx, labels, md_credits, saturn_credits
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'text'))
from subtitles_en import SUBTITLES

EFFECT_CAPTION = 3      # EFFECT.DAT part: the 64x15 30分経過 caption map (palette bank 1, colour 15)


def _draw_scaled(img, mask, scale, x0, y0, colour):
    """draw mask into img blown up scale times at (x0, y0)"""
    for y, row in enumerate(mask):
        for x, v in enumerate(row):
            if v:
                for dy in range(scale):
                    img[y0 + y * scale + dy][x0 + x * scale:x0 + (x + 1) * scale] = [colour] * scale


def _sprite_get(pixels, addr, w, h):
    return [[pixels[addr * 8 + (y * w + x) // 2] >> (4 if x % 2 == 0 else 0) & 15 for x in range(w)] for y in range(h)]


def _sprite_put(pixels, addr, img):
    w = len(img[0])
    for y, row in enumerate(img):
        for x in range(0, w, 2):
            pixels[addr * 8 + (y * w + x) // 2] = row[x] << 4 | row[x + 1]


def _sprite_bytes(img):
    data = bytearray(len(img[0]) * len(img) // 2)
    _sprite_put(data, 0, img)
    return data


@functools.lru_cache(None)
def _font6():
    return font.load_bdf(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'font', 'spleen-6x12.bdf'))


def _small_text(s, colour=1, tall=False, gap=1):
    """columns of s in Spleen 6x12 (12 rows; tall: row 5 doubled, 13 rows), glyphs trimmed to
    their ink + gap px, spaces 3 px"""
    cols = []
    for ch in s:
        if ch == ' ':
            cols += [[0] * (13 if tall else 12)] * 3
            continue
        rows = _font6()[ord(ch)]
        rows = rows[:6] + rows[5:] if tall else rows
        ink = [c for c in range(8) if any(r >> (7 - c) & 1 for r in rows)]
        for c in range(ink[0], ink[-1] + 1):
            cols.append([colour if rows[y] >> (7 - c) & 1 else 0 for y in range(len(rows))])
        cols += [[0] * len(rows)] * gap
    return cols[:-gap]


def _text_mask(text, gap=1):
    masks = [labels.letter_mask(ch) for ch in text]
    out = [[] for _ in range(13)]
    for k, m in enumerate(masks):
        for y in range(13):
            out[y] += ([0] * gap if k else []) + m[y]
    return out


def _redraw_map(scene, part, img, colour_bits, grow=0):
    """redraw map `part` as img: unchanged cells keep their words (flips included), changed
    ones get tiles freed by the old art (tiles no kept cell and no other map uses)"""
    tiles = bytearray(ga.lzss_decompress(scene['parts'][1])[0])
    w, h, cells, _ = ga.map_decode(scene['parts'][part], 0)
    old = _map_pixels(tiles, w, h, cells)
    cut = lambda im, tx, ty: [row[tx * 8:tx * 8 + 8] for row in im[ty * 8:ty * 8 + 8]]
    keep = [cut(img, k % w, k // w) == cut(old, k % w, k // w) for k in range(w * h)]
    used = {c & 0x7fff for k, c in enumerate(cells) if keep[k]}
    for j, p in enumerate(scene['parts'][2:], 2):
        if j != part:
            used |= {c & 0x7fff for c in saturn_credits.map_cells(p)}
    tiles += bytes(32 * grow)
    blank = next(t for t in range(len(tiles) // 32) if not any(tiles[t * 32:t * 32 + 32]))
    used.add(blank)                             # blank cells must stay blank
    free = sorted(({c & 0x7fff for c in cells} | set(range(len(tiles) // 32 - grow, len(tiles) // 32))) - used)
    made, new = {bytes(32): blank}, []
    for k in range(w * h):
        if keep[k]:
            new.append(cells[k])
            continue
        data = bytearray(32)
        gfx.tile_put(data, 0, cut(img, k % w, k // w))
        if bytes(data) not in made:
            t = free.pop(0)                     # IndexError: the new art needs more tiles than the old
            tiles[t * 32:t * 32 + 32] = data
            made[bytes(data)] = t
        new.append(colour_bits | made[bytes(data)])
    for t in free:
        tiles[t * 32:t * 32 + 32] = bytes(32)
    while grow and len(tiles) // 32 > blank + 1 and not any(tiles[-32:]):     # unused added tiles
        del tiles[-32:]
        grow -= 1
    scene['parts'][1] = ga.lzss_compress(bytes(tiles))
    scene['parts'][part] = ga.map_encode(w, h, new)


def apply_effect(effect):
    """EFFECT.DAT: 30分経過 -> THIRTY MINUTES / LATER in the title font, 4x (8 px strokes like the kanji)"""
    scene = ga.scene_parse(effect)
    w, h, cells, _ = ga.map_decode(scene['parts'][EFFECT_CAPTION], 0)
    assert (w, h) == (64, 15)
    img = [[0] * (w * 8) for _ in range(h * 8)]
    for line, y0 in (('THIRTY MINUTES', 4), ('LATER', 64)):     # the title font has no digits
        m = _text_mask(line)
        x0 = (w * 8 - 4 * len(m[0])) // 2 // 4 * 4     # on the 4 px grid: few distinct tiles
        _draw_scaled(img, m, 4, x0, y0, 15)
    _redraw_map(scene, EFFECT_CAPTION, img, max(cells) & 0x007F0000)    # palette bank bits
    return ga.scene_pack(scene)


SLOT = 45056            # work RAM slot of a regular PUYOSHOW sprite set
# PUYOSHOW entry -> {sprite: lines}: Nomi's signs (ここにいる as I'M HERE, as on the tower; ってば as I SAID I'M HERE!)
SIGNS = {
    69: {15: ("I'M", 'HERE'), 16: ('I SAID', "I'M HERE!")},
    71: {14: ("I'M", 'HERE'), 15: ('SHOULD', 'BE HERE'), 16: ('FOUND', 'IT!'), 17: ('MAYBE', "I'M HERE")},
}


def _sign(px, lines, palette):
    """redraw a sign in the title font with a black outline, lit from the top: its brightest
    colour on the top rows of each line, then the middle, then the darkest"""
    h, w = len(px), len(px[0])
    used = {v for row in px for v in row if v > 1}
    by_light = sorted(used, key=lambda v: -sum(palette[v]))
    ramp = (by_light[0], by_light[1], by_light[len(by_light) // 2])   # the bright half, like the kana
    out = [[0] * w for _ in range(h)]
    pitch = (h - 2) // len(lines)
    for k, line in enumerate(lines):
        m = _text_mask(line, 1)
        x0 = max(1, (w - len(m[0])) // 2)       # FOUND fills 40 px: its right outline is clipped
        y0 = 1 + k * pitch + (pitch - 13) // 2
        for y in range(13):
            for x, v in enumerate(m[y]):
                if v and x0 + x < w:
                    out[y0 + y][x0 + x] = ramp[0 if y < 4 else 1 if y < 9 else 2]
    return labels.ring(out, 1, set(ramp))


def apply_signs(ents):
    for entry, signs in SIGNS.items():
        table, pixels = ga.sprites_parse(ents[entry])
        palette = ga.sprites_palette(ents[entry])
        for k, lines in signs.items():
            _, w, h, addr = table[k]
            _sprite_put(pixels, addr, _sign(_sprite_get(pixels, addr, w, h), lines, palette[table[k][0]:]))
        ents[entry] = ga.sprites_pack(ents[entry], pixels)
        assert len(ents[entry]) <= SLOT, 'PUYOSHOW %d: %d bytes' % (entry, len(ents[entry]))


# PUYOSHOW 9 (Cockadoodle): the two vertical caption strips, as wrapped horizontal lines
CAPTIONS = {9: {30: "Why would you say something like that?! It's terrible! Just terrible!",
                31: "Sorry, but it's the Puyo Under- world with you!"}}
# where the Japanese text sat in each strip: (centre x, centre y)
CAPTION_CENTRE = {30: (26, 95), 31: (26, 112)}
CAPTION_WIDTH = {}
# the script spawns caption 31 at x 0x100 (op 03: actor, frame, x, y, LE words), caption 30 at
# x 0xF0; captions are anchored top-left (no op 16), so give 31 the same x
CAPTION_X = (8, bytes.fromhex('03a0cc0100010000'), bytes.fromhex('03a0cc01f0000000'))
# script entry 8 shows caption 30 for 0x78 frames, then nothing for about 117 frames before
# caption 31: hold it the whole time (English takes longer to read)
CAPTION_HOLD = (8, bytes.fromhex('01091e7800'), bytes.fromhex('01091eee00'))


def _wrap(text, width):
    lines, cur = [], ''
    for word in text.split(' '):
        trial = (cur + ' ' + word).strip() if not cur.endswith('-') else cur + word
        if cur and len(md_credits.text_columns(trial)) > width:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + [cur]


def _caption(w, h, text, fill, edge, centre):
    out = [[0] * w for _ in range(h)]
    cx, cy = centre
    lines = _wrap(text, w - 2)
    y0 = cy - 8 * len(lines)
    for k, line in enumerate(lines):
        cols = md_credits.text_columns(line)
        x0 = min(max(1, cx - len(cols) // 2), w - 1 - len(cols))   # near cx, inside the strip
        for x, col in enumerate(cols):
            for y, v in enumerate(col):
                if v:
                    out[y0 + 16 * k + y][x0 + x] = fill
    return labels.ring(out, edge, {fill})


def apply_captions(ents):
    for entry, caps in CAPTIONS.items():
        table, pixels = ga.sprites_parse(ents[entry])
        b = ents[entry]
        for k, text in caps.items():
            _, w, h, addr = table[k]
            W = CAPTION_WIDTH.get(k, w)
            img = _caption(W, h, text, 7, 8, CAPTION_CENTRE[k])     # white, black edge
            if W == w:
                _sprite_put(pixels, addr, img)
            else:
                b = ga.sprites_resize(b, pixels, k, W, h, _sprite_bytes(img))
        ents[entry] = ga.sprites_pack(b, pixels)
        assert len(ents[entry]) <= SLOT, 'PUYOSHOW %d: %d bytes' % (entry, len(ents[entry]))
    for entry, old, new in (CAPTION_HOLD, CAPTION_X):
        assert ents[entry].count(old) == 1
        ents[entry] = ents[entry].replace(old, new)


AIDS = 157              # PUYOSHOW entry: the Act Against AIDS card (one 40x28 scene map)
AIDS_TEXT = ('COURAGE AND LOVE', ('Learn about AIDS', 'Prevent AIDS', 'Support people with AIDS'))


def _map_pixels(tiles, w, h, cells):
    img = [[0] * (w * 8) for _ in range(h * 8)]
    for k, c in enumerate(cells):
        px = gfx.tile_get(tiles, c & 0x7fff)
        for y in range(8):
            for x in range(8):
                img[k // w * 8 + (7 - y if c >> 31 & 1 else y)][k % w * 8 + (7 - x if c >> 30 & 1 else x)] = px[y][x]
    return img


def aids_card_img(img):
    """redraw rows 146.. of the 320x224 Act Against AIDS card with COURAGE AND LOVE and the three English bullets"""
    img = [row[:] for row in img]
    paper, ink = 15, 10                         # the card's white and black
    for y in range(146, len(img)):              # the Japanese text: rows 147-201
        img[y] = [paper] * len(img[0])
    # as the Japanese: the slogan (rows 147-165) centred on x 157, the three lines a size smaller
    # (Spleen 6x12 a row taller, capitals 9 rows) centred on 172/184/195, ending at x 230 as the
    # Japanese does, 10 px before the bar under the logo
    slogan = _text_mask(AIDS_TEXT[0], 1)
    x0 = 157 - len(slogan[0]) // 2
    for y, row in enumerate(slogan):
        for x, v in enumerate(row):
            if v:
                img[150 + y][x0 + x] = ink
    lines = [_small_text(t, tall=True) for t in AIDS_TEXT[1]]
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


def apply_aids(ents):
    """勇気と愛気 and the three エイズ… bullets -> the arcade's COURAGE AND LOVE and English bullets
    (no official English exists for エイズとつきあおう; 'Support people with AIDS')"""
    head, blocks, order = ga.container_parse(ents[AIDS])
    scene = ga.scene_parse(blocks[0])
    tiles = ga.lzss_decompress(scene['parts'][1])[0]
    w, h, cells, _ = ga.map_decode(scene['parts'][2], 0)
    img = aids_card_img(_map_pixels(tiles, w, h, cells))
    _redraw_map(scene, 2, img, max(cells) & 0x007F0000, grow=256)   # the card is alone on screen
    blocks[0] = ga.scene_pack(scene)
    ents[AIDS] = ga.container_pack(head, blocks, order)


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
    _draw_cols(img, md_credits.text_columns(text), x0, y0, fill, edge)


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
        cols = len(md_credits.text_columns(word))
        _spleen(img, word, W // 2 - cols // 2, oy - 13, 12, 1)        # the kana's yellow, black edge
    if with_note:
        for n, line in enumerate(SCHEZO_NOTE):
            cols = len(md_credits.text_columns(line))
            _spleen(img, line, W // 2 + NOTE_DX - cols - 1, H // 2 + NOTE_BOTTOM - 13 * (3 - n) - 2, 15, 1)
    return img


def apply_schezo(ents, style=None):
    style = style or SCHEZO_STYLE
    b = ents[SCHEZO]
    table, pixels = ga.sprites_parse(b)
    for k, word in SCHEZO_SIGNS.items():
        _, w, h, addr = table[k]
        img = schezo_img(_sprite_get(pixels, addr, w, h), word, style, with_note=style in 'ac' and k == 52)
        b = ga.sprites_resize(b, pixels, k, len(img[0]), len(img), _sprite_bytes(img))
    ents[SCHEZO] = ga.sprites_pack(b, pixels)
    assert len(ents[SCHEZO]) <= SLOT


# Other skit signs and sound effects: the kana stay, a small English word joins them (as PERVERT), in the sign's
# own colour with a black edge. PUYOSHOW sprite set -> {sprite: (word, fill colour, where, small, dx)}; where: 'above'
# (the sprite is anchored bottom-centre: the canvas grows up and both ways, the kana stay put), 'below' (anchored
# top-left: the canvas grows down) or (x, y), a free spot inside the sprite; small: the 6x12 font (capitals 8 px,
# not 10); dx: a shift from the centre of the kana. Words: Domino054's where he has one.
SIGN_WORDS = {
    15: {10: ('GULP!', 9, 'above', False, 0)},                          # Draco: ぎくっ
    61: {24: ('DONK!', 9, (16, 0), False, 0)},                          # Nasu Grave: どぎゃん (empty rows above it)
    73: {33: ('UNDEFEATED', 13, 'below', True, 0),                      # Lycanthrope: 全勝 (all wins)
         34: ('GUTS!', 9, 'below', True, -12)},                         # ガッツ: left, clear of the wolf's head
    91: {49: ('WAAAH!', 15, 'above', True, 0), 50: ('WAAAH!', 15, 'above', True, 0)},     # Rulue: うわーん
}
SIGN_GAP = 2            # px between the kana and the word's edge


def _word(img, word, x0, y0, fill, small):
    """draw word into img at (x0, y0) (its ink's top-left) with a black edge"""
    cols = _small_text(word) if small else md_credits.text_columns(word)
    top = min(y for c in cols for y, v in enumerate(c) if v)
    _draw_cols(img, cols, x0, y0 - top, fill, 1)


def _word_size(word, small):
    cols = _small_text(word) if small else md_credits.text_columns(word)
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


def apply_sign_words(ents):
    for entry, signs in SIGN_WORDS.items():
        b = ents[entry]
        table, pixels = ga.sprites_parse(b)
        for k, (word, fill, where, small, dx) in signs.items():
            _, w, h, addr = table[k]
            img = sign_word_img(_sprite_get(pixels, addr, w, h), word, fill, where, small, dx)
            b = ga.sprites_resize(b, pixels, k, len(img[0]), len(img), _sprite_bytes(img))
        ents[entry] = ga.sprites_pack(b, pixels)
        assert len(ents[entry]) <= SLOT, 'PUYOSHOW %d: %d bytes' % (entry, len(ents[entry]))
    _apply_masked(ents)
    _apply_rock(ents)
    _apply_zombie(ents)


# Mini Zombie (PUYOSHOW 47, sprite 36): the 石 tag on the rock is redrawn as a wider tag reading ROCK (black, 6x12
# font), its box grown ROCK_GROW px to the left, the pointer to the rock kept; the tag is anchored top-left (script 46
# spawns it at (166, 158)), so the spawn moves left as much and the pointer stays put
ROCK_GROW = 16
ROCK_SPAWN = bytes.fromhex('0315c801a6009e00')


def rock_img(old):
    img = [[0] * ROCK_GROW + row for row in old]
    left, right, top, bottom = ROCK_GROW - 13, ROCK_GROW + 15, 2, 15        # the old box: x 0-15, y 3-15; 1 row taller
    for y in range(top, bottom + 1):
        for x in range(left, right + 1):
            edge = min(x - left, right - x, y - top, bottom - y)
            img[y][x] = 1 if edge == 0 else 3 if edge == 1 else 15          # black outline, grey border, white
    for y in (14, 15):                                                      # where the pointer leaves the box
        img[y][ROCK_GROW + 8:ROCK_GROW + 16] = old[y][8:16]
    cols = _small_text('ROCK', 1)
    x0 = (left + right + 1) // 2 - len(cols) // 2
    for x, col in enumerate(cols):
        for y, v in enumerate(col):
            if v:
                img[top + 3 + y - 1][x0 + x] = 1                            # 1 px from the border, above and below
    return img


def _apply_rock(ents):
    b = ents[47]
    table, pixels = ga.sprites_parse(b)
    _, w, h, addr = table[36]
    img = rock_img(_sprite_get(pixels, addr, w, h))
    b = ga.sprites_resize(b, pixels, 36, len(img[0]), h, _sprite_bytes(img))
    ents[47] = ga.sprites_pack(b, pixels)
    assert len(ents[47]) <= SLOT
    assert ents[46].count(ROCK_SPAWN) == 1
    ents[46] = ents[46].replace(ROCK_SPAWN, ROCK_SPAWN[:4] + bytes([0xa6 - ROCK_GROW, 0]) + ROCK_SPAWN[6:])


# Masked Satan (PUYOSHOW 43) spells マスクド one kana at a time, a 2 x 2 block: sprite -> (its word, its place in the
# block). Each 32x32 kana sprite becomes the whole block (anchored top-left: script 42 moves them all to the block's
# corner), so its word sits under the block at one spot; each word starts as the one before, so it covers it.
MASKED_KANA = {55: ('MA', (32, 0)), 56: ('MAS', (32, 32)), 57: ('MASK', (0, 0)), 58: ('MASKED', (0, 32))}
MASKED_MOVES = (b'\x0c\xc0\xff\xc0\xff\x09\x37', b'\x0c\xc0\xff\xe0\xff\x09\x38', b'\x0c\xa0\xff\xe0\xff\x09\x3a')
MASKED_CORNER = b'\x0c\xa0\xff\xc0\xff'     # move (-96, -64): the block's top-left (where ク already goes)


def masked_imgs(kana):
    ink = [x + bx for k, (_, (bx, _)) in MASKED_KANA.items() for x in range(32) if any(r[x] for r in kana[k])]
    low = max(y + by for k, (_, (_, by)) in MASKED_KANA.items() for y in range(32) if any(kana[k][y]))
    x0 = (min(ink) + max(ink) + 1) // 2 - len(md_credits.text_columns('MASKED')) // 2    # MASKED centred on the kana
    W, H = 64, low + 14
    out = {}
    for k, (word, (bx, by)) in MASKED_KANA.items():
        img = [[0] * W for _ in range(H)]
        for y in range(32):
            img[by + y][bx:bx + 32] = kana[k][y]
        _spleen(img, word, x0, low, 11, 1)
        out[k] = img
    return out


def _apply_masked(ents):
    b = ents[43]
    table, pixels = ga.sprites_parse(b)
    kana = {k: _sprite_get(pixels, table[k][3], 32, 32) for k in MASKED_KANA}
    for k, img in masked_imgs(kana).items():
        b = ga.sprites_resize(b, pixels, k, len(img[0]), len(img), _sprite_bytes(img))
    ents[43] = ga.sprites_pack(b, pixels)
    assert len(ents[43]) <= SLOT, 'PUYOSHOW 43: %d bytes' % len(ents[43])
    for move in MASKED_MOVES:
        assert ents[42].count(move) == 1
        ents[42] = ents[42].replace(move, MASKED_CORNER + move[5:])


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


def _apply_zombie(ents):
    b = ents[143]
    table, pixels = ga.sprites_parse(b)
    _, w, h, addr = table[25]
    _sprite_put(pixels, addr, zombie_img(_sprite_get(pixels, addr, w, h)))
    ents[143] = ga.sprites_pack(b, pixels)
    assert len(ents[143]) <= SLOT


# Skit voice subtitles (text/subtitles_en.py). A skit has no text box, so each line is a sprite added
# to the skit's set and shown by an actor spliced into the script.
# Lines that don't overlap in time share one actor (a lane), which moves to each line and shows a
# blank sprite between them, so a skit needs only one or two actor slots. The STORY DEMO option
# picks the placement at run time (saturn_build.skit_hook): SUBTITLES at the bottom, SPEAKER at the
# speaker's (x, y), SIGNS ONLY none.
SUBTITLE_BOTTOM = (160, 221)                # bottom-centre of the SUBTITLES placement (lane 0; lane 1 above)
SUBTITLE_STACK = 15     # lane 1 sits on a one-line lane 0 caption (14 px); make_subs.py overlaps only one-line captions
SUBTITLE_IDS = (0x2F, 0x2E)                 # actor slots for the two lanes, free in every skit
SUBTITLE_MARK = b'SB'                       # tells saturn_build.skit_hook that a script has subtitles
SUBTITLE_GAP = 2        # px between letters: the black edges then leave a seam, so letters don't fuse
# each lane's code starts: anchor bottom-centre (16 0E); sprite priority register 7 (1E 07, no script uses
# it) set to priority 7 (1C 07 07): over the close-up layers (the endings leave every register at 4)
SUBTITLE_PREFIX = b'\x16\x0e\x1e\x07\x1c\x07\x07'
# the endings also blend every sprite (VDP2 colour calculation) at the ratio its CMDCOLR bits 9-11 pick;
# slot 7 is the one no script sets, so it stays 0: opaque (1D 07)
ENDING_PREFIX = SUBTITLE_PREFIX + b'\x1d\x07'
# until its first scene with a sprite set (lane frame 488), ED_TUU has no sprite colours in colour RAM (all 0),
# so no caption can show there; its first line waits for that scene
FIRST_SET = {154: 488}
# ED_TUU's last scene: from this lane frame on, the camera moves the sprites down 1 px a frame (measured)
PANS = {154: 3413}
FIRST_LENGTHS = {0x03: 8, 0x13: 3, 0x1B: 3, 0x3F: 2, 0x40: 6, 0x80: 2}    # the scripts' first instructions


def _subtitle_img(text, white, black):
    """text in Spleen 6x12, white with a black edge, its lines centred"""
    cols = [_small_text(line, white, gap=SUBTITLE_GAP) for line in text.split('\n')]
    w = max(map(len, cols)) + 2
    assert w <= 312, 'subtitle wider than the screen: %r' % text
    w += -w % 8                                 # VDP1 sprite widths are multiples of 8
    img = [[0] * w for _ in range(13 * len(cols) + 1)]
    for n, c in enumerate(cols):
        x0 = (w - len(c)) // 2
        for x, col in enumerate(c):
            for y, v in enumerate(col):
                if v:
                    img[13 * n + 1 + y][x0 + x] = v
    return labels.ring(img, black, {white})


def _splice(script, actors):
    """script with the subtitle actors spawned before its first instructions (the first ones that
    make 3 bytes, room for a jump; no script jumps into them). Offset 5 jumps to the end: `02 target`,
    its three targets (bottom spawns, speaker spawns, none) and SUBTITLE_MARK, for the hook to pick
    from; the two spawn blocks, both jumping on to the moved instructions and back; the actors' code.
    actors: [(actor id, bottom code, speaker code)]"""
    n = 0
    while n < 3:
        n += FIRST_LENGTHS[script[5 + n]]           # KeyError: a first instruction not seen in the scripts
    end = len(script)
    bottom = end + 3 + 6 + len(SUBTITLE_MARK)
    speaker = bottom + 8 * len(actors) + 3
    moved = speaker + 8 * len(actors) + 3
    code_at = moved + n + 3
    blocks, code = [bytearray(), bytearray()], bytearray()
    for actor, *bodies in actors:
        for block, body in zip(blocks, bodies):
            block += struct.pack('<BBHhh', 0x03, actor, code_at + len(code), 0, 0)
            code += body
    tramp = struct.pack('<BHHHH', 0x02, bottom, bottom, speaker, moved) + SUBTITLE_MARK
    on = struct.pack('<BH', 0x02, moved)
    out = (script[:5] + struct.pack('<BH', 0x02, end) + b'\x0d' * (n - 3) + script[5 + n:] + tramp + blocks[0] + on
           + blocks[1] + on + script[5:5 + n] + struct.pack('<BH', 0x02, 5 + n) + code)
    assert len(out) <= 0x1000, 'script slot is 4096 bytes'
    return out


def _is_sprite_set(b):
    if len(b) < 16:
        return False
    ncol, n, pal, table, data = struct.unpack_from('>HHIII', b, 0)
    return 0 < ncol and 0 < n and pal == 16 and table == pal + 2 * ncol and data == table + 12 * n


def _add_captions(b, texts, pad_to=0, own_bank=False, fit_slot=None):
    """(b with blank sprites up to pad_to entries, then the blank and one sprite per text appended,
    the blank's frame, [(frame, half width)]); colours: the whitest and darkest of the set's whitest bank,
    or (own_bank) black and white in a 16-colour bank appended to the palette"""
    if own_bank:        # the endings' sets have room; their picture palettes lack a true white
        ncol, n, pal, table, data = struct.unpack_from('>HHIII', b, 0)
        assert ncol % 16 == 0 and ncol + 16 <= 0x200 and table == pal + 2 * ncol    # sprite type 7: 9-bit colour
        b = (struct.pack('>HHIII', ncol + 16, n, pal, table + 32, data + 32) + b[16:table]
             + struct.pack('>16H', 0, 0, 0x7FFF, *[0] * 13) + b[table:])
        bank, black, white = ncol, 1, 2
    table, pixels = ga.sprites_parse(b)
    if not own_bank:
        palette = ga.sprites_palette(b)
        light = lambda v: sum(palette[v])
        # the 16-colour banks this set's palette holds; a full-screen picture (an 8 bpp sprite, mode bits in
        # its bank) has none, so its first 16 colours
        banks = {t[0] for t in table if t[0] + 16 <= len(palette)} or {0}
        # the whitest white among the banks that also hold a dark colour (Draco and Dragon have an all-white bank)
        bank = max(banks, key=lambda k: (min(light(k + v) for v in range(1, 16)) <= 20, max(light(k + v) for v in range(1, 16))))
        white = max(range(1, 16), key=lambda v: light(bank + v))
        black = min(range(1, 16), key=lambda v: light(bank + v))
    for _ in range(len(table), max(pad_to, len(table)) + 1):        # the padding, then the blank
        b, blank = ga.sprites_add(b, pixels, bank, 8, 1, bytes(4))
    frames = []
    for text in texts:
        img = _subtitle_img(text, white, black)
        b, frame = ga.sprites_add(b, pixels, bank, len(img[0]), len(img), _sprite_bytes(img))
        frames.append((frame, len(img[0]) // 2))
    packed = ga.sprites_pack(b, pixels)
    if fit_slot is not None and len(packed) > fit_slot:             # the slower parse, when it is smaller (entry 51)
        packed = min(packed, ga.sprites_pack(b, pixels, small=True), key=len)
    return packed, blank, frames


def apply_subtitles(ents):
    for entry, lines in SUBTITLES.items():
        lines = sorted(lines)
        texts = [line[3] for line in lines]
        # a line may have a 5th field: its SPEAKER text (broken to stay clear of the other character); those get
        # sprites of their own after the bottom ones
        extra = [line[4] for line in lines if len(line) > 4]
        texts += extra
        if entry + 1 in saturn_credits.ENDINGS:
            # an ending draws from the sprite set of its current scene; every set of its container gets
            # the captions at the same frames (the smaller ones padded), so any scene can show them
            head, blocks, order = ga.container_parse(ents[entry + 1])
            sets = [k for k, blk in enumerate(blocks) if _is_sprite_set(blk)]
            pad = max(struct.unpack_from('>H', blocks[k], 2)[0] for k in sets)
            for k in sets:
                blocks[k], blank, frames = _add_captions(blocks[k], texts, pad, own_bank=True)
            ents[entry + 1] = ga.container_pack(head, blocks, order)
            assert lines[0][0] >= FIRST_SET.get(entry, 0), 'PUYOSHOW %d: a caption before any sprite colours' % entry
        else:
            set_, blank, frames = _add_captions(ents[entry + 1], texts, fit_slot=SLOT)
            if len(set_) > SLOT and extra:          # too big: keep the first SPEAKER-only texts that fit, the rest share
                speaker = [i for i, line in enumerate(lines) if len(line) > 4]
                keep, best = 0, None
                while keep < len(speaker):
                    out = _add_captions(ents[entry + 1], texts[:len(lines) + keep + 1], fit_slot=SLOT)
                    if len(out[0]) > SLOT:
                        break
                    best = out
                    keep += 1
                lines = [line if len(line) < 5 or i in speaker[:keep] else line[:4] for i, line in enumerate(lines)]
                set_, blank, frames = best or _add_captions(ents[entry + 1], texts[:len(lines)], fit_slot=SLOT)
            ents[entry + 1] = set_
            assert len(ents[entry + 1]) <= SLOT, 'PUYOSHOW %d: %d bytes' % (entry + 1, len(ents[entry + 1]))
        own = iter(frames[len(lines):])
        lanes = []      # [[(first, last, speaker (x, y), {place: (frame, half width)})]]
        for line, bottom in zip(lines, frames):
            first, last, speaker = line[:3]
            look = {'bottom': bottom, 'speaker': next(own) if len(line) > 4 else bottom}
            lane = next((l for l in lanes if l[-1][1] <= first), None)    # touching lines share a lane
            if lane is None:
                lanes.append(lane := [])
            lane.append((first, last, speaker, look))
        assert len(lanes) <= 2, 'PUYOSHOW %d: more than two lines at once' % entry
        actors = []
        for actor, (k, lane) in zip(SUBTITLE_IDS, enumerate(lanes)):
            bodies = []
            for place in ('bottom', 'speaker'):
                code, at = bytearray(ENDING_PREFIX if entry + 1 in saturn_credits.ENDINGS else SUBTITLE_PREFIX), 0
                for first, last, speaker, look in lane:
                    frame, half = look[place]
                    x, y = speaker if place == 'speaker' else (SUBTITLE_BOTTOM[0], SUBTITLE_BOTTOM[1] - SUBTITLE_STACK * k)
                    x = min(max(x, half + 4), 316 - half)   # on screen
                    # 10 n waits n frames, 09 f n waits n + 1 (measured)
                    if at == 0:
                        code += struct.pack('<BH', 0x10, first)
                    elif first > at:
                        assert first > at + 1, 'PUYOSHOW %d: a 1-frame gap' % entry
                        code += struct.pack('<BBH', 0x09, blank, first - at - 1)
                    # during a pan the caption glides up against it
                    pan = PANS.get(entry, last)
                    split = min(max(first, pan), last)
                    assert 1 not in (split - first, last - split), 'PUYOSHOW %d: a 1-frame wait' % entry
                    code += struct.pack('<Bhh', 0x0A, x, y - max(0, first - pan))
                    if split > first:
                        code += struct.pack('<BBH', 0x09, frame, split - first - 1)
                    if last > split:
                        code += struct.pack('<BHhBBH', 0x27, last - split, y - (last - pan), 0x09, frame, last - split - 1)
                    at = last
                bodies.append(bytes(code + b'\x01'))
            actors.append((actor, *bodies))
        ents[entry] = _splice(ents[entry], actors)
