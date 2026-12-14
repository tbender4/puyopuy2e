#!/usr/bin/env python3
"""make_puyopuy2e_ps1.py [--region {us,jp}] [BIN | FOLDER] [OUT_DIR]

Builds the English PlayStation disc image from Puyo Puyo Tsuu - Ketteiban (Japan) (Rev 1).bin
(SLPS-00530, Redump, one MODE2/2352 track). Only the Python 3 standard library is needed."""
import argparse, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'tools'))
import ps1_build, ps1_iso

ORIG_NAME = 'Puyo Puyo Tsuu - Ketteiban (Japan) (Rev 1).bin'
ORIG_CRC = 0x45cdf1fa
ORIG_SIZE = 502810560
def out_name(region):
    return 'Puyo Puyo Tsuu - Definitive Edition (%s) (English) (Rev 1)' % ('Japan' if region == 'jp' else 'USA')


def build_bin(src, out_bin, region='us', movie_subtitles=False):
    if not os.path.isfile(src):
        raise SystemExit('%s not found: supply %s' % (src, ORIG_NAME))
    if os.path.getsize(src) != ORIG_SIZE:       # Rev 0 is one sector shorter
        raise SystemExit('%s: not %s (%d bytes)' % (src, ORIG_NAME, ORIG_SIZE))
    files = ps1_build.build(src)
    if movie_subtitles:
        import movie_subs
        sectors = movie_subs.prepare(src, files)
    ps1_iso.patch_iso(src, out_bin, files, region)
    if movie_subtitles:
        with open(out_bin, 'r+b') as f:
            f.seek(movie_subs.FIRST_SECTOR * ps1_iso.SECTOR_RAW)
            f.write(sectors)


def add_region_argument(p):
    p.add_argument('--region', choices=('us', 'jp'), default='us',
                   help='PlayStation disc region (default: us, jp keeps the original license)')


def main():
    p = argparse.ArgumentParser()
    add_region_argument(p)
    p.add_argument('--movie-subtitles', action='store_true',
                   help='include experimental runtime subtitles for Advanced Techniques')
    p.add_argument('src', nargs='?')
    p.add_argument('out', nargs='?')
    args = p.parse_args()

    src = args.src or os.path.join(HERE, 'ps1')
    if os.path.isdir(src):
        src = os.path.join(src, ORIG_NAME)
    out_dir = args.out or os.path.join(HERE, 'dist', 'ps1')
    name = out_name(args.region)
    out_bin = os.path.join(out_dir, name + '.bin')
    build_bin(src, out_bin, args.region, args.movie_subtitles)
    with open(os.path.join(out_dir, name + '.cue'), 'w', newline='\r\n') as f:
        f.write('FILE "%s" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n' % (name + '.bin'))
    print('written', out_bin)


if __name__ == '__main__':
    main()
