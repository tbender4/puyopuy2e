"""Saturn Milestone D: Game Arts cutscene art (EFFECT.DAT, PUYOSHOW.FLD) in English."""
import os, struct, sys
import game_arts as ga
import gfx, labels, saturn_credits, skit_art
from skit_art import SIGN_WORDS, caption as _caption
from font import small_text as _small_text
from subtitles import SUBTITLE_BOTTOM, SUBTITLE_GAP, SUBTITLE_STACK, lanes
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'text'))
from subtitles_en import SUBTITLES

EFFECT_CAPTION = 3      # EFFECT.DAT part: the 64x15 30分経過 caption map (palette bank 1, colour 15)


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
        m = skit_art.text_mask(line)
        x0 = (w * 8 - 4 * len(m[0])) // 2 // 4 * 4     # on the 4 px grid: few distinct tiles
        skit_art.draw_scaled(img, m, 4, x0, y0, 15)
    _redraw_map(scene, EFFECT_CAPTION, img, max(cells) & 0x007F0000)    # palette bank bits
    return ga.scene_pack(scene)


SLOT = 45056            # work RAM slot of a regular PUYOSHOW sprite set


def apply_signs(ents):
    for entry, signs in skit_art.SIGNS.items():
        table, pixels = ga.sprites_parse(ents[entry])
        palette = ga.sprites_palette(ents[entry])
        for k, lines in signs.items():
            _, w, h, addr = table[k]
            _sprite_put(pixels, addr, skit_art.sign(_sprite_get(pixels, addr, w, h), lines, palette[table[k][0]:]))
        ents[entry] = ga.sprites_pack(ents[entry], pixels)
        assert len(ents[entry]) <= SLOT, 'PUYOSHOW %d: %d bytes' % (entry, len(ents[entry]))


# the script spawns caption 31 at x 0x100 (op 03: actor, frame, x, y, LE words), caption 30 at
# x 0xF0; captions are anchored top-left (no op 16), so give 31 the same x
CAPTION_X = (8, bytes.fromhex('03a0cc0100010000'), bytes.fromhex('03a0cc01f0000000'))


def apply_captions(ents):
    for entry, caps in skit_art.CAPTIONS.items():
        table, pixels = ga.sprites_parse(ents[entry])
        for k, text in caps.items():
            _, w, h, addr = table[k]
            _sprite_put(pixels, addr, _caption(w, h, text, 7, 8, skit_art.CAPTION_CENTRE[k]))     # white, black edge
        ents[entry] = ga.sprites_pack(ents[entry], pixels)
        assert len(ents[entry]) <= SLOT, 'PUYOSHOW %d: %d bytes' % (entry, len(ents[entry]))
    for entry, old, new in (skit_art.CAPTION_HOLD, CAPTION_X):
        assert ents[entry].count(old) == 1
        ents[entry] = ents[entry].replace(old, new)


AIDS = 157              # PUYOSHOW entry: the Act Against AIDS card (one 40x28 scene map)


def _map_pixels(tiles, w, h, cells):
    img = [[0] * (w * 8) for _ in range(h * 8)]
    for k, c in enumerate(cells):
        px = gfx.tile_get(tiles, c & 0x7fff)
        for y in range(8):
            for x in range(8):
                img[k // w * 8 + (7 - y if c >> 31 & 1 else y)][k % w * 8 + (7 - x if c >> 30 & 1 else x)] = px[y][x]
    return img


def apply_aids(ents):
    """勇気と愛気 and the three エイズ… bullets -> the arcade's COURAGE AND LOVE and English bullets
    (no official English exists for エイズとつきあおう; 'Support people with AIDS')"""
    head, blocks, order = ga.container_parse(ents[AIDS])
    scene = ga.scene_parse(blocks[0])
    tiles = ga.lzss_decompress(scene['parts'][1])[0]
    w, h, cells, _ = ga.map_decode(scene['parts'][2], 0)
    img = skit_art.aids_card_img(_map_pixels(tiles, w, h, cells))
    _redraw_map(scene, 2, img, max(cells) & 0x007F0000, grow=256)   # the card is alone on screen
    blocks[0] = ga.scene_pack(scene)
    ents[AIDS] = ga.container_pack(head, blocks, order)


def apply_schezo(ents):
    b = ents[skit_art.SCHEZO]
    table, pixels = ga.sprites_parse(b)
    for k, word in skit_art.SCHEZO_SIGNS.items():
        _, w, h, addr = table[k]
        img = skit_art.schezo_img(_sprite_get(pixels, addr, w, h), word)
        b = ga.sprites_resize(b, pixels, k, len(img[0]), len(img), _sprite_bytes(img))
    ents[skit_art.SCHEZO] = ga.sprites_pack(b, pixels)
    assert len(ents[skit_art.SCHEZO]) <= SLOT


def apply_sign_words(ents):
    for entry, signs in SIGN_WORDS.items():
        b = ents[entry]
        table, pixels = ga.sprites_parse(b)
        for k, (word, fill, where, small, dx) in signs.items():
            _, w, h, addr = table[k]
            img = skit_art.sign_word_img(_sprite_get(pixels, addr, w, h), word, fill, where, small, dx)
            b = ga.sprites_resize(b, pixels, k, len(img[0]), len(img), _sprite_bytes(img))
        ents[entry] = ga.sprites_pack(b, pixels)
        assert len(ents[entry]) <= SLOT, 'PUYOSHOW %d: %d bytes' % (entry, len(ents[entry]))
    _apply_masked(ents)
    _apply_rock(ents)
    _apply_zombie(ents)
    _apply_ed_tuu_nomi(ents)


def _apply_ed_tuu_nomi(ents):
    """ED_TUU (PUYOSHOW 155, block 2, sprite 27, 48x48 8bpp): replace ここにいる (y=0..31) with
    glossy gold I'M / HERE!, keeping the red arrow (y=33..38) and flea dot (y=43..45) intact."""
    head, blocks, order = ga.container_parse(ents[155])
    blk = blocks[2]
    table, pixels = ga.sprites_parse(blk)
    _, w, h, addr = table[27]
    assert (w, h) == (48, 48)
    off = addr * 8
    img = labels.nomi_here_img(fill=44, outline=1, shine=31, shade=20)
    for y in range(32):
        pixels[off + y * 48:off + (y + 1) * 48] = bytes(img[y])
    blocks[2] = ga.sprites_pack(blk, pixels)
    ents[155] = ga.container_pack(head, blocks, order)


ROCK_SPAWN = bytes.fromhex('0315c801a6009e00')


def _apply_rock(ents):
    b = ents[47]
    table, pixels = ga.sprites_parse(b)
    _, w, h, addr = table[36]
    img = skit_art.rock_img(_sprite_get(pixels, addr, w, h))
    b = ga.sprites_resize(b, pixels, 36, len(img[0]), h, _sprite_bytes(img))
    ents[47] = ga.sprites_pack(b, pixels)
    assert len(ents[47]) <= SLOT
    assert ents[46].count(ROCK_SPAWN) == 1
    ents[46] = ents[46].replace(ROCK_SPAWN, ROCK_SPAWN[:4] + bytes([0xa6 - skit_art.ROCK_GROW, 0]) + ROCK_SPAWN[6:])


def _apply_masked(ents):
    b = ents[43]
    table, pixels = ga.sprites_parse(b)
    kana = {k: _sprite_get(pixels, table[k][3], 32, 32) for k in skit_art.MASKED_KANA}
    for k, img in skit_art.masked_imgs(kana).items():
        b = ga.sprites_resize(b, pixels, k, len(img[0]), len(img), _sprite_bytes(img))
    ents[43] = ga.sprites_pack(b, pixels)
    assert len(ents[43]) <= SLOT, 'PUYOSHOW 43: %d bytes' % len(ents[43])
    for move in skit_art.MASKED_MOVES:
        assert ents[42].count(move) == 1
        ents[42] = ents[42].replace(move, skit_art.MASKED_CORNER + move[5:])


def _apply_zombie(ents):
    b = ents[143]
    table, pixels = ga.sprites_parse(b)
    _, w, h, addr = table[25]
    _sprite_put(pixels, addr, skit_art.zombie_img(_sprite_get(pixels, addr, w, h)))
    ents[143] = ga.sprites_pack(b, pixels)
    assert len(ents[143]) <= SLOT


# Skit voice subtitles (text/subtitles_en.py). A skit has no text box, so each line is a sprite added
# to the skit's set and shown by an actor spliced into the script.
# Lines that don't overlap in time share one actor (a lane), which moves to each line and shows a
# blank sprite between them, so a skit needs only one or two actor slots. The STORY DEMO option
# picks the placement at run time (saturn_build.skit_hook): SUBTITLES at the bottom, SPEAKER at the
# speaker's (x, y), SIGNS ONLY none.
SUBTITLE_IDS = (0x2F, 0x2E)                 # actor slots for the two lanes, free in every skit
# ED_NORM (150) spawns fireworks across 0x14..0x2F; slot 0x04 is unused across the entire ending
SUBTITLE_IDS_BY_ENTRY = {150: (0x04, 0x2E)}
SUBTITLE_MARK = b'SB'                       # tells saturn_build.skit_hook that a script has subtitles
# each lane's code starts: anchor bottom-centre (16 0E); sprite priority register 7 (1E 07, no script uses
# it) set to priority 7 (1C 07 07): over the close-up layers (the endings leave every register at 4)
SUBTITLE_PREFIX = b'\x16\x0e\x1e\x07\x1c\x07\x07'
# the endings also blend every sprite (VDP2 colour calculation) at the ratio its CMDCOLR bits 9-11 pick;
# slot 7 is the one no script sets, so it stays 0: opaque (1D 07)
ENDING_PREFIX = SUBTITLE_PREFIX + b'\x1d\x07'
# until its first scene with a sprite set (lane frame 488), ED_TUU has no sprite colours in colour RAM (all 0),
# so no caption can show there; its first line waits for that scene
FIRST_SET = {154: 488}
# cues that keep tracking camera X via subtitle_sprite_hook (scale_x = 2.0): ED_MASK "I knew it was Satan all
# this time..." glides right with Arle to stay clear of Satan's boot when he falls
TRACK_CAM_X = {(152, 1082)}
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
        cues = []
        for line, bottom in zip(lines, frames):
            first, last, speaker = line[:3]
            look = {'bottom': bottom, 'speaker': next(own) if len(line) > 4 else bottom}
            cues.append((first, last, speaker, look))
        tracks = lanes(cues, 'PUYOSHOW %d' % entry)
        actors = []
        ids = SUBTITLE_IDS_BY_ENTRY.get(entry, SUBTITLE_IDS)
        for actor, (k, lane) in zip(ids, enumerate(tracks)):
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
                    if (entry, first) in TRACK_CAM_X:
                        code += struct.pack('<BII', 0x22, 0x00020000, 0x00010000)
                    code += struct.pack('<BhhBBH', 0x0A, x, y, 0x09, frame, last - first - 1)
                    if (entry, first) in TRACK_CAM_X:
                        code += struct.pack('<BII', 0x22, 0x00010000, 0x00010000)
                    at = last
                bodies.append(bytes(code + b'\x01'))
            actors.append((actor, *bodies))
        ents[entry] = _splice(ents[entry], actors)
