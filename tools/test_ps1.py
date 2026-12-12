#!/usr/bin/env python3
"""Stdlib-only test for the PlayStation build: usage test_ps1.py [ORIGINAL_BIN]

The Form 1 encoder must reproduce original sectors bit for bit; the build may change only the
EXE's sectors, each one a valid Form 1 sector, with every string replaced."""
import os, sys, tempfile

class BlockPIL:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'PIL' or fullname.startswith('PIL.'):
            raise ImportError('Pillow blocked: runtime builder must be stdlib-only')

sys.meta_path.insert(0, BlockPIL())
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ps1_build, ps1_iso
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

with tempfile.TemporaryDirectory() as tmp:
    out = os.path.join(tmp, 'out.bin')
    ps1_iso.patch_iso(src, out, ps1_build.build(src))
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
        assert changed and set(changed) <= set(exe_secs), 'sectors outside the EXE changed: %s' % changed[:8]
        for n in changed:
            b.seek(n * SECTOR_RAW)
            raw = b.read(SECTOR_RAW)
            assert ps1_iso.encode_form1_sector(raw, raw[DATA:DATA + 2048]) == raw, 'bad EDC/ECC at LBA %d' % n
        new = ps1_iso.read_file(b, ps1_build.EXE, ps1_iso.parse_iso(b))
    for off, old, text in ps1_build.PS1_STRINGS:
        assert new[off:off + len(text)] == text
print('PASS build: %d EXE sectors changed, all valid; %d strings' % (len(changed), len(ps1_build.PS1_STRINGS)))
