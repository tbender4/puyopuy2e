#!/usr/bin/env python3
"""make_puyopuy2e_ps1.py [--region {us,jp}] [--allow-modified] [BIN | FOLDER] [OUT_DIR]

Builds the English PlayStation disc image from Puyo Puyo Tsuu - Ketteiban (Japan) (Rev 1).bin
(SLPS-00530, Redump, one MODE2/2352 track). Only the Python 3 standard library is needed."""
import argparse, os, sys, tempfile, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'tools'))
import movie_subs, ps1_build, ps1_iso

ORIG_NAME = 'Puyo Puyo Tsuu - Ketteiban (Japan) (Rev 1).bin'
ORIG_CRC = 0x45cdf1fa
ORIG_SIZE = 502810560


def out_name(region):
    return 'Puyo Puyo Tsuu - Definitive Edition (%s) (English) (Rev 1)' % ('Japan' if region == 'jp' else 'USA')


def verify_disc(src, allow_modified=False):
    if not os.path.isfile(src):
        raise SystemExit('%s not found: supply %s' % (src, ORIG_NAME))
    size = os.path.getsize(src)
    if size % ps1_iso.SECTOR_RAW or size < 17 * ps1_iso.SECTOR_RAW:
        raise SystemExit(f'{src}: expected a raw MODE2/2352 BIN with complete sectors')
    if size != ORIG_SIZE and not allow_modified:
        raise SystemExit(f'{src}: expected {ORIG_SIZE} bytes for Rev 1, got {size}')
    crc = 0
    with open(src, 'rb') as f:
        while chunk := f.read(1 << 20):
            crc = zlib.crc32(chunk, crc)
    if (size, crc) != (ORIG_SIZE, ORIG_CRC):
        if not allow_modified:
            raise SystemExit(f'{src}: expected Rev 1 CRC32 {ORIG_CRC:08x}, got {crc:08x}')
        if not __debug__:
            raise SystemExit('Modified builds require Python assertions enabled')
        print(f'Warning: modified disc ({size} bytes, CRC32 {crc:08x}). Compatibility is unverified.', file=sys.stderr)


def build_bin(src, out_bin, region='us', *, allow_modified=False, bot=False):
    verify_disc(src, allow_modified)
    if os.path.exists(out_bin) and os.path.samefile(src, out_bin):
        raise SystemExit(f'refusing to overwrite the input disc: {src}')
    files, extra_files = ps1_build.build_with_extras(src, bot=bot)
    sectors = movie_subs.prepare(src, files)
    folder = os.path.dirname(os.path.abspath(out_bin))
    os.makedirs(folder, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        staged = os.path.join(tmp, 'disc.bin')
        ps1_iso.patch_iso(src, staged, files, region, extra_files=extra_files or None)
        with open(staged, 'r+b') as f:
            f.seek(movie_subs.FIRST_SECTOR * ps1_iso.SECTOR_RAW)
            f.write(sectors)
        os.replace(staged, out_bin)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--allow-modified', action='store_true',
                   help='accept compatible modified Rev 1 BINs with a different checksum or sector count')
    p.add_argument('--region', choices=('us', 'jp'), default='us',
                   help='PlayStation disc region (default: us, jp keeps the original license)')
    p.add_argument('--bot', action='store_true',
                   help='opt-in: install on-hardware PS1 P1 bot (hold Up+Start on 1P difficulty select)')

    p.add_argument('src', nargs='?')
    p.add_argument('out', nargs='?')
    args = p.parse_args()

    src = args.src or os.path.join(HERE, 'ps1')
    if os.path.isdir(src):
        src = os.path.join(src, ORIG_NAME)
    out_dir = args.out or os.path.join(HERE, 'dist', 'ps1')
    name = out_name(args.region)
    out_bin = os.path.join(out_dir, name + '.bin')
    cue = os.path.join(out_dir, name + '.cue')
    if os.path.exists(cue) and os.path.isfile(src) and os.path.samefile(src, cue):
        p.error('refusing to overwrite the input disc with a cue sheet')
    try:
        build_bin(src, out_bin, args.region, allow_modified=args.allow_modified, bot=args.bot)
    except (ValueError, KeyError, AssertionError) as exc:
        p.error(f'incompatible PlayStation disc: {exc}')
    with open(cue, 'w', newline='\r\n') as f:
        f.write('FILE "%s" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n' % (name + '.bin'))
    print('written', out_bin)


if __name__ == '__main__':
    main()
