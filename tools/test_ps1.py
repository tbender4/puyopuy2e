#!/usr/bin/env python3
"""Stdlib-only test for the PlayStation build: usage test_ps1.py [ORIGINAL_BIN]

The Form 1 encoder must reproduce original sectors bit for bit; the build may change only the
sectors of the files it replaces, which must read back; the English tutorial scripts must chain
from their new pointers."""
import os, struct, sys, tempfile

class BlockPIL:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'PIL' or fullname.startswith('PIL.'):
            raise ImportError('Pillow blocked: runtime builder must be stdlib-only')

sys.meta_path.insert(0, BlockPIL())
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ps1_build, ps1_iso, ps1_screens, saturn_ui
from saturn_iso import SECTOR_RAW

src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'ps1', 'Puyo Puyo Tsuu - Ketteiban (Japan) (Rev 1).bin')
DATA = ps1_iso.DATA
if not os.path.isfile(src):
    raise SystemExit('put Puyo Puyo Tsuu - Ketteiban (Japan) (Rev 1).bin in ps1/ (or pass its path)')

with open(src, 'rb') as f:
    entries = ps1_iso.parse_iso(f)
    exe = entries[ps1_build.EXE]
    # 1. the encoder reproduces original Form 1 sectors (the system area 0-15 is not checked)
    checked = range(16, exe['lba'] + exe['sectors'])
    for lba in checked:
        f.seek(lba * SECTOR_RAW)
        raw = f.read(SECTOR_RAW)
        assert ps1_iso.encode_form1_sector(raw, raw[DATA:DATA + 2048]) == raw, 'encoder differs at LBA %d' % lba
print('PASS Form 1 encoder reproduces %d original sectors' % len(checked))

repl = ps1_build.build(src)
allowed = set()
for name in repl:
    e = entries[name]
    allowed |= set(range(e['lba'], e['lba'] + e['sectors']))
with tempfile.TemporaryDirectory() as tmp:
    out = os.path.join(tmp, 'out.bin')
    ps1_iso.patch_iso(src, out, repl)
    with open(src, 'rb') as a, open(out, 'rb') as b:
        assert os.path.getsize(src) == os.path.getsize(out)
        changed = []
        lba = 0
        while True:
            x, y = a.read(SECTOR_RAW * 256), b.read(SECTOR_RAW * 256)
            if not x:
                break
            if x != y:
                for i in range(0, len(x), SECTOR_RAW):
                    if x[i:i + SECTOR_RAW] != y[i:i + SECTOR_RAW]:
                        changed.append(lba + i // SECTOR_RAW)
            lba += 256
        assert changed and set(changed) <= allowed, 'sectors outside the replaced files changed: %s' % changed[:8]
        out_entries = ps1_iso.parse_iso(b)
        for name in repl:
            assert ps1_iso.read_file(b, name, out_entries) == repl[name], '%s does not read back' % name
new = repl[ps1_build.EXE]
print('PASS build: %d sectors changed (%s), the files read back' % (len(changed), ', '.join(repl)))

# 2. the English tutorial scripts, followed from their new pointers
for (off, _), want in zip(ps1_build.TUT_REFS, (9, 3)):
    hi, lo = struct.unpack_from('<II', new, off)
    p = ((hi & 0xffff) << 16) + ((lo & 0xffff) ^ 0x8000) - 0x8000 - ps1_build.RAM
    pages = 0
    while new[p + 1] != 0x0a:                       # op 0a ends the script
        assert ps1_build.TUT_AT <= p < ps1_build.TUT_END, 'script outside the profile area at 0x%x' % p
        if new[p + 1] == 0x03:                      # a page: resume address, then words up to ffff
            resume = struct.unpack_from('<I', new, p + 2)[0] - ps1_build.RAM
            end = p + 6
            while struct.unpack_from('<H', new, end)[0] != 0xffff:
                end += 2
            assert resume == end + 2, 'page at 0x%x does not resume after its end' % p
            pages, p = pages + 1, resume
        else:
            p += 4 if new[p + 1] == 0x0d else 2
    assert pages == want, 'tutorial script at 0x%x: %d pages' % (off, pages)
print('PASS text: 12 English tutorial pages in 2 scripts')

# 3. ERR: every text cell's 16x16 window shows its character pair (cells are pixel u/v into the sheet)
pat, tbl = repl[ps1_build.ERR_PAT], repl[ps1_build.ERR_TBL]
rows = (struct.unpack_from('<I', pat)[0] + 14) // 15
px = lambda x, y: pat[4 + y * 120 + x // 2] >> 4 * (x & 1) & 15
for (off, w, h), (row0, lines) in zip(ps1_screens.maps(tbl), ps1_screens.ERR_EN):
    cells = struct.unpack_from('<%dH' % (w * h), tbl, off)
    assert all(c & 0xff <= 224 and not c & 1 and (c >> 8) + 16 <= rows * 16 for c in cells)
    for i, line in enumerate(lines):
        for j in range(0, len(line), 2):
            p = line[j:j + 2].ljust(2)
            if '○' in p:
                continue
            c, img = cells[(row0 + i) * w + ps1_screens.LEFT + j // 2], saturn_ui._render_line_img(p, 2)
            assert all(px((c & 0xff) + x, (c >> 8) + y) == img[y][x] for y in range(16) for x in range(16)), p
print('PASS ERR: every cell shows its text')
