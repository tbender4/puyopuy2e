#!/usr/bin/env python3
"""Stdlib-only regression check for make_puyopuy2e.py across all --logo modes."""
import os, runpy, struct, sys, tempfile, zipfile, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, ROOT)
class BlockPIL:
    def find_spec(self, name, *args):
        if name == 'PIL' or name.startswith('PIL.'):
            raise ImportError('PIL blocked: build must stay stdlib-only')


sys.meta_path.insert(0, BlockPIL())
import lz, logo, menu_credits, romset, versions, make_puyopuy2e


def check_checksums(prog):
    want = [sum((prog[a] << 8) | prog[a + 2] for a in range(off, len(prog), 4)
                if not (0x1f8 <= a < 0x200)) & 0xffff for off in (0, 1)]
    stored = list(struct.unpack('>HH', prog[0x1f8:0x1fc]))
    assert stored == want, 'EPROM checksum mismatch: stored=%s want=%s' % (stored, want)


def build_via_cli(flags, out_dir):
    old_argv = sys.argv
    sys.argv = ['make_puyopuy2e.py', *flags, ROOT, out_dir]
    try:
        runpy.run_path(os.path.join(ROOT, 'make_puyopuy2e.py'), run_name='__main__')
    finally:
        sys.argv = old_argv
    with zipfile.ZipFile(os.path.join(out_dir, 'puyopuy2e.zip')) as z:
        return z.read('pp2e-17241.ic32'), z.read('pp2e-17240.ic31'), z.read('epr-17239.ic4')


def main():
    rom = os.path.join(ROOT, 'puyopuy2.zip')
    if not os.path.exists(rom):
        raise SystemExit('put puyopuy2.zip in the repo root to run this test')
    orig = romset.read_program(rom)
    _, orig_logo_end = lz.decompress(orig, logo.TILES)

    with tempfile.TemporaryDirectory(prefix='pp2e_test_') as tmp:
        built = {}
        cases = [('default', [])] + [(m, ['--logo', m]) for m in logo.MODES]
        for label, flags in cases:
            od = os.path.join(tmp, label)
            os.makedirs(od)
            ev, odd, snd = build_via_cli(flags, od)
            built[label] = (ev, odd, snd)

            mode = logo.DEFAULT_MODE if label == 'default' else label
            want_crcs = (*make_puyopuy2e.EXPECTED[mode], romset.SOUND[1])
            got_crcs = tuple(zlib.crc32(d) & 0xffffffff for d in (ev, odd, snd))
            assert got_crcs == want_crcs, '%s: CRC mismatch %s != %s' % (label, got_crcs, want_crcs)

            prog = bytearray(len(ev) * 2)
            prog[0::2], prog[1::2] = ev, odd
            check_checksums(prog)
            cred_at = struct.unpack_from('>I', prog, 0x2b2c)[0]
            cred = bytes(prog[cred_at:prog.index(0xff, cred_at)])
            assert versions.VERSIONS['arcade'].upper().encode('ascii') in cred
            assert all(h in cred for h in menu_credits.BASE_HANDLES) and b'DOMINO054' not in cred
            # Nomi defeat/win panel (0x0a602d rows 8..15) background fill must stay blank in 0x0a5ce6
            nomi_map, _ = lz.decompress(prog, 0xa602d)
            nomi_tiles, _ = lz.decompress(prog, 0xa5ce6)
            bg_tile = nomi_map[256 + 33]
            assert nomi_tiles[bg_tile * 32:(bg_tile + 1) * 32] == b'\x00' * 32, 'Nomi bg tile non-blank'
            _, end = lz.decompress(prog, logo.TILES)
            assert end <= orig_logo_end, '%s: logo stream grew past original slot' % label
            if mode == 'original':
                assert prog[logo.TILES:orig_logo_end] == orig[logo.TILES:orig_logo_end]
                assert prog[0x2a802:0x2a8c4] == orig[0x2a802:0x2a8c4]
                assert prog[0x2aa3e:0x2ab00] == orig[0x2aa3e:0x2ab00]

        assert built['default'] == built[logo.DEFAULT_MODE]
    print('ALL CHECKS PASSED (%d builds, stdlib-only, CRCs + 0x1f8/0x1fa checksums OK)' % len(cases))


if __name__ == '__main__':
    main()
