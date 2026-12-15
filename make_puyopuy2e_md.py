#!/usr/bin/env python3
"""make_puyopuy2e_md.py [--logo MODE] [ROM | FOLDER] [OUT_ROM]

Builds the English Mega Drive ROM from Puyo Puyo 2 (Japan) (v1.1).md (raw 2 MB dump,
CRC32 25b7b2aa), or from the 4P link ROM built from it by puyo2mdlink.
Only Python 3 standard library is needed."""
import argparse, hashlib, os, struct, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'tools'))
import logo, md_build

ORIG_NAME = 'Puyo Puyo 2 (Japan) (v1.1).md'
ORIG_SIZE = 0x200000
ORIG_CRC = 0x25b7b2aa
OUT_DEFAULT = 'Puyo Puyo 2 (English) (v1.1).md'
LINK_OUT_DEFAULT = 'Puyo Puyo 2 (English) (v1.1) [4P Link].md'

# puyo2mdlink (github.com/tbender4/puyo2mdlink): its boot hook, and its GAME OPTION credit (a copy
# of the first page's text list with a TBENDER95 line, a hook drawing its icon), which the English
# credits replace
LINK_BOOT = (0x308, bytes.fromhex('4eb900120000'))      # jsr $120000
OPTION_LIST, OPTION_LIST_ORIG = 0x2882, 0x28a6
OPTION_DRAW, OPTION_DRAW_ORIG = 0x2862, bytes.fromhex('24416100ec10')


def is_link(data):
    return len(data) == ORIG_SIZE and data[LINK_BOOT[0]:LINK_BOOT[0] + 6] == LINK_BOOT[1]


def drop_link_credit(data):
    """the 4P link ROM with its GAME OPTION credit undone (the list copy erased, both hooks restored)"""
    data = bytearray(data)
    copy = struct.unpack_from('>I', data, OPTION_LIST)[0]
    if not (0x120000 <= copy < len(data) and data[OPTION_DRAW:OPTION_DRAW + 2] == b'\x4e\xb9'):
        raise SystemExit('4P link ROM without the expected GAME OPTION credit (already translated?)')
    end = data.find(0xff, copy)
    if end < 0:
        raise SystemExit('4P link ROM GAME OPTION credit list is not terminated')
    end += 1
    data[copy:end] = b'\xff' * (end - copy)
    struct.pack_into('>I', data, OPTION_LIST, OPTION_LIST_ORIG)
    data[OPTION_DRAW:OPTION_DRAW + 6] = OPTION_DRAW_ORIG
    return bytes(data)


def read_rom(src, *, allow_link=False):
    """the input ROM's bytes, after checking it is the expected dump"""
    data = open(src, 'rb').read()
    if allow_link and is_link(data):
        return data
    crc = zlib.crc32(data)
    if len(data) != ORIG_SIZE or crc != ORIG_CRC:
        raise SystemExit('unexpected input ROM (%d bytes, CRC32 %08x): need raw 2 MB '
                         'Puyo Puyo 2 (Japan) (v1.1).md (CRC32 %08x, not .smd)' %
                         (len(data), crc, ORIG_CRC))
    return data


def main():
    p = argparse.ArgumentParser(usage='make_puyopuy2e_md.py [--logo MODE] [ROM | FOLDER] [OUT_ROM]')
    p.add_argument('--logo', choices=logo.MODES, default=logo.DEFAULT_MODE,
                   help='title logo variant (default: %(default)s)')
    p.add_argument('src', nargs='?')
    p.add_argument('out', nargs='?')
    args = p.parse_intermixed_args()

    src = args.src or HERE
    if os.path.isdir(src):
        src = os.path.join(src, ORIG_NAME)
    if not os.path.exists(src):
        raise SystemExit('%s not found: supply Puyo Puyo 2 (Japan) (v1.1).md' % src)

    rom = read_rom(src, allow_link=True)
    link = is_link(rom)
    if link:
        rom = drop_link_credit(rom)
    name = LINK_OUT_DEFAULT if link else OUT_DEFAULT
    out = args.out or os.path.join(os.path.dirname(os.path.abspath(src)), name)
    if os.path.isdir(out):
        out = os.path.join(out, name)
    if os.path.exists(out) and os.path.samefile(src, out):
        raise SystemExit('refusing to overwrite the input ROM: %s' % src)

    new = bytes(md_build.build(rom, args.logo))
    with open(out, 'wb') as f:
        f.write(new)
    out_crc = zlib.crc32(new)
    print('written %s (%d bytes, CRC32 %08x, SHA1 %s, logo=%s)' %
          (out, len(new), out_crc, hashlib.sha1(new).hexdigest(), args.logo))


if __name__ == '__main__':
    main()
