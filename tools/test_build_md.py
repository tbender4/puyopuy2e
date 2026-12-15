#!/usr/bin/env python3
"""Stdlib-only self-test for the Mega Drive Puyo Puyo 2 English builder (blocks Pillow).
usage: test_build_md.py [LINK_ROM]   (also checks the translation of a puyo2mdlink 4P link ROM)"""
import os, struct, subprocess, sys, tempfile, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)


class BlockPIL:
    def find_spec(self, fullname, path, target=None):
        if fullname == 'PIL' or fullname.startswith('PIL.'):
            raise ImportError('Pillow blocked: runtime builder must be stdlib-only')


sys.meta_path.insert(0, BlockPIL())
import logo, lz, md_build, menu_credits, versions, make_puyopuy2e_md  # noqa: E402

ROM = os.path.join(ROOT, make_puyopuy2e_md.ORIG_NAME)
if not os.path.exists(ROM):
    raise SystemExit('put %s in the repo root to run this test' % make_puyopuy2e_md.ORIG_NAME)
orig = make_puyopuy2e_md.read_rom(ROM)

with tempfile.TemporaryDirectory() as td:
    src, alias = os.path.join(td, 'game.md'), os.path.join(td, 'alias.md')
    with open(src, 'wb') as f:
        f.write(orig)
    os.link(src, alias)
    result = subprocess.run([sys.executable, make_puyopuy2e_md.__file__, src, alias], capture_output=True)
    assert result.returncode and b'refusing to overwrite' in result.stderr and open(src, 'rb').read() == orig

EXPECTED = {'original': 0x560ede47, 'no-red-puyos': 0x0752fa06, 'with-red-puyos': 0x431f4d06}
for mode in logo.MODES:
    out = bytes(md_build.build(orig, mode))
    assert len(out) == len(orig)
    hdr_csum = struct.unpack('>H', out[0x18e:0x190])[0]
    calc_csum = sum(struct.unpack('>%dH' % ((len(out) - 0x200) // 2), out[0x200:])) & 0xffff
    assert hdr_csum == calc_csum, '%s: checksum mismatch %04x != %04x' % (mode, hdr_csum, calc_csum)
    cred_at = struct.unpack_from('>I', out, 0x2882)[0]
    cred = out[cred_at:out.index(0xff, cred_at)]
    assert versions.VERSIONS['md'].upper().encode('ascii') in cred
    assert all(h in cred for h in menu_credits.BASE_HANDLES) and b'DOMINO054' not in cred
    nomi_map, _ = lz.decompress(out, 0xa602d)
    nomi_tiles, _ = lz.decompress(out, 0xa5ce6)
    bg_tile = nomi_map[256 + 33]
    assert nomi_tiles[bg_tile * 32:(bg_tile + 1) * 32] == b'\x00' * 32, 'Nomi bg tile non-blank'
    if mode == 'original':
        for tbl in md_build.LOGO_TABLES:
            assert out[tbl:tbl + 194] == orig[tbl:tbl + 194], 'original mode touched logo table'
        assert out[md_build.LOGO_TILES:md_build.LOGO_TILES + 4089] == orig[md_build.LOGO_TILES:md_build.LOGO_TILES + 4089]
    crc = zlib.crc32(out) & 0xffffffff
    assert crc == EXPECTED[mode], '%s: CRC32 %08x != expected %08x' % (mode, crc, EXPECTED[mode])
    print('PASS %-15s CRC32=%08x checksum=%04x' % (mode, crc, hdr_csum))

print('All %d Mega Drive builds passed (stdlib-only).' % len(logo.MODES))

# Optional: a 4P link ROM built by puyo2mdlink from the same ROM. Its translation must keep every
# byte the link changed except its GAME OPTION credit, and match the plain English build elsewhere.
if len(sys.argv) > 1:
    m = make_puyopuy2e_md
    link = open(sys.argv[1], 'rb').read()
    assert m.is_link(link), 'not a 4P link ROM'
    en = bytes(md_build.build(orig))
    out = bytes(md_build.build(m.drop_link_credit(link)))
    copy = struct.unpack_from('>I', link, m.OPTION_LIST)[0]
    credit = set(range(m.OPTION_DRAW, m.OPTION_DRAW + 6)) | set(range(m.OPTION_LIST, m.OPTION_LIST + 4)) | set(range(copy, link.index(0xff, copy) + 1))
    want = bytearray(en)
    for i in range(len(orig)):
        if link[i] != orig[i] and i not in credit:
            want[i] = link[i]
    md_build.update_md_checksum(want)
    bad = next((i for i in range(len(out)) if out[i] != want[i]), None)
    assert bad is None, '4P link: unexpected byte at %06x' % bad
    print('PASS 4P link       CRC32=%08x' % zlib.crc32(out))
