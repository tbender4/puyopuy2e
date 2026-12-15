"""The game's text and its English replacement.

Original (uncompressed, in the script at 0x1bf94-0x1d608): 16-bit codes, one per 16x16
glyph of a 1 bpp font (glyph of code c at 0x92c65 + c * 32; the font holds only the glyphs
the text uses). Control codes:
  0xff04 n      typing speed (frames per character)
  0xff08 pos    new line at pos (VRAM offset from the first character)
  0xff1c hi lo  jump to the long address hi:lo if the TURN DIRECTION switch is set
  0xffff        end of the page
The script opcodes that open a page (op 03 the tutorial window, op 0b the profile box)
take a long resume address, then the page's text.

English: 8x16 glyphs (patch/text8.s, the text engine at 0x17538), code = the ASCII code,
font at FONT. Each original page starts with 0xfffe + the long address of its English text
(patch/hooks.s), which goes at TEXT_AT on."""
import struct

FONT_BANK_ENTRY = 0x9000e       # bank 0x90000's table: the text font's 16-bit offset
FONT = 0x98300                  # glyph of code c at FONT + c * 16
HOOKS = 0x98b00
TEXT_AT = 0x98c00
TEXT_END = 0x9fff0

PROFILE_ROWS = (0x180, 0x300)   # the profile box's second and third lines
TUT_FIRST, TUT_STEP = 0x1a4, 0x180


def encode_line(s):
    s = s.replace('『', '{').replace('』', '}')
    for ch in s:
        if not 0x20 <= ord(ch) < 0x7f:
            raise ValueError('character %r not in the font' % ch)
    return [ord(ch) for ch in s]


def page_words(kind, lines, address):
    """the words of one English page; address = where it will be (for IFTURN)"""
    out, row = [], 0
    if kind == 'name':
        out += encode_line('{' + lines[0] + '}')
        out += [0xff04, 0x1e, 0x0000, 0xff04, 0x01]
        lines = lines[1:]
        row = 1
    pending_jump = None
    for line in lines:
        if line == 'PAUSE':
            out += [0xff04, 0x1e, 0x0000, 0xff04, 0x01]
            continue
        if line == 'IFTURN':
            pending_jump = len(out)
            out += [0xff1c, 0, 0]
            continue
        if kind == 'tut':
            out += [0xff08, TUT_FIRST + TUT_STEP * row]
        elif row:
            out += [0xff08, PROFILE_ROWS[row - 1]]
        out += encode_line(line)
        row += 1
    out.append(0xffff)
    if pending_jump is not None:
        end = address + 2 * (len(out) - 1)          # the 0xffff
        out[pending_jump + 1], out[pending_jump + 2] = end >> 16, end & 0xffff
    return out


def apply(prog, text, at=TEXT_AT, end=TEXT_END):
    """write the English pages from at (below end), point the original pages at them; returns the bytes written"""
    start = at
    for orig, kind, lines in text:
        words = page_words(kind, lines, at)
        data = struct.pack('>%dH' % len(words), *words)
        if at + len(data) > end:
            raise SystemExit('the English text does not fit')
        prog[at:at + len(data)] = data
        prog[orig:orig + 6] = struct.pack('>HI', 0xfffe, at)
        at += len(data)
    return at - start


def tut_page(lines, endian='>'):
    """one English tutorial page in Saturn/PS1 script words (0xff02 newline, 0xffff end; no TURN switch)"""
    out = []
    used = set()
    for row, line in enumerate(l for l in lines if l != 'IFTURN'):
        assert len(line) <= 18, f'tutorial line > 18 chars: {line!r}'
        out += [0xFF02, TUT_FIRST + TUT_STEP * row]
        codes = encode_line(line)
        used.update(codes)
        out += codes
    assert len(used) <= 64, f'tutorial page uses {len(used)} unique glyphs (max 64)'
    out.append(0xFFFF)
    return struct.pack(f'{endian}{len(out)}H', *out)


def rebuild_tut_script(prog, orig_start, pages, dst_off, ram_base, endian='>'):
    """Rebuild one Saturn/PS1 tutorial script sequence at `dst_off` with English pages, keeping every
    other opcode (op 0d takes 4 bytes, op 03 opens a page: 2 + resume address + text, op 0a ends).
    endian '<' (PS1): the words are little-endian, so the opcode is the second byte."""
    out = bytearray()
    p = orig_start
    page_idx = 0
    while True:
        op = prog[p] if endian == '>' else prog[p + 1]
        if op == 0x0D:
            out += prog[p:p + 4]
            p += 4
        elif op == 0x03:
            resume = struct.unpack_from(endian + 'I', prog, p + 2)[0]
            en_bytes = tut_page(pages[page_idx], endian)
            page_idx += 1
            new_resume = ram_base + dst_off + len(out) + 6 + len(en_bytes)
            out += prog[p:p + 2] + struct.pack(endian + 'I', new_resume) + en_bytes
            p = resume - ram_base
        elif op == 0x0A:
            out += prog[p:p + 2]
            break
        else:
            out += prog[p:p + 2]
            p += 2
    assert page_idx == len(pages), f'expected {len(pages)} tutorial pages, rebuilt {page_idx}'
    return bytes(out)
