#!/usr/bin/env python3
"""Stdlib-only test for the PlayStation build: usage test_ps1.py [ORIGINAL_BIN]

The Form 1 encoder must reproduce original sectors bit for bit; the build may change only the
sectors of the files it replaces, each one a valid Form 1 sector, with every string replaced; the
text engine words, the font and the English tutorial scripts must be in place."""
import os, struct, sys, tempfile

class BlockPIL:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'PIL' or fullname.startswith('PIL.'):
            raise ImportError('Pillow blocked: runtime builder must be stdlib-only')

sys.meta_path.insert(0, BlockPIL())
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import font, ps1_build, ps1_iso
from saturn_iso import SECTOR_RAW

src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'ps1', 'Puyo Puyo Tsuu - Ketteiban (Japan) (Rev 1).bin')
DATA = ps1_iso.DATA
if not os.path.isfile(src):
    raise SystemExit('put Puyo Puyo Tsuu - Ketteiban (Japan) (Rev 1).bin in ps1/ (or pass its path)')

with open(src, 'rb') as f:
    entries = ps1_iso.parse_iso(f)
    exe = entries[ps1_build.EXE]
    exe_secs = range(exe['lba'], exe['lba'] + (exe['size'] + 2047) // 2048)
    # 1. the encoder reproduces original Form 1 sectors (the system area 0-15 is not checked)
    checked = range(16, exe_secs.stop)
    for lba in checked:
        f.seek(lba * SECTOR_RAW)
        raw = f.read(SECTOR_RAW)
        assert ps1_iso.encode_form1_sector(raw, raw[DATA:DATA + 2048]) == raw, 'encoder differs at LBA %d' % lba
print('PASS Form 1 encoder reproduces %d original sectors' % len(checked))

repl = ps1_build.build(src)
allowed = set()
for name in repl:
    e = entries[name]
    allowed |= set(range(e['lba'], e['lba'] + (e['size'] + 2047) // 2048))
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
        for n in changed:
            b.seek(n * SECTOR_RAW)
            raw = b.read(SECTOR_RAW)
            assert ps1_iso.encode_form1_sector(raw, raw[DATA:DATA + 2048]) == raw, 'bad EDC/ECC at LBA %d' % n
        out_entries = ps1_iso.parse_iso(b)
        new = ps1_iso.read_file(b, ps1_build.EXE, out_entries)
        fnt = ps1_iso.read_file(b, ps1_build.FONT_FILE, out_entries)
    for off, old, text in ps1_build.PS1_STRINGS:
        assert new[off:off + len(text)] == text
print('PASS build: %d sectors changed (%s), all valid; %d strings' % (len(changed), ', '.join(repl), len(ps1_build.PS1_STRINGS)))

# 2. the text: engine words, the font, and the English tutorial scripts (followed from their new pointers)
for off, old, word in ps1_build.ENGINE:
    assert struct.unpack_from('<I', new, off)[0] == word
for code, rows in font.font().items():
    assert fnt[code * 32:code * 32 + 16] == rows and not any(fnt[code * 32 + 16:code * 32 + 32])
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
print('PASS text: 8x16 engine, font, 12 English tutorial pages in 2 scripts')
