"""tools/ps1_iso.py - PlayStation Mode 2/2352 Form 1 sector codec and ISO-9660 file patcher.

Rewrites Form 1 files in place: each sector keeps its sync, header and subheader, gets the new
2048 bytes and a fresh EDC/ECC (emulators "correct" a stale one back to the old data). EDC and
ECC are the Mode 1 ones (saturn_iso), over the subheader on and with the header zeroed."""
import os, shutil, struct
from saturn_iso import SECTOR_RAW, SECTOR_USER, _edc, _ecc_pq

DATA = 24                       # user data offset in a Form 1 sector (after the 8-byte subheader)
LICENSE_LBA = 4                 # system area license text: emulators pick the console region from it
US_LICENSE = b'          Licensed  by          Sony Computer Entertainment Amer  ica '.ljust(SECTOR_USER, b'\0')


def encode_form1_sector(raw, user_data):
    """raw (2352-byte Form 1 sector) with its user data replaced and EDC/ECC recomputed"""
    assert raw[18] & 0x20 == 0, 'not a Form 1 sector'
    buf = bytearray(raw)
    buf[DATA:DATA + SECTOR_USER] = user_data
    struct.pack_into('<I', buf, DATA + SECTOR_USER, _edc(memoryview(buf)[16:DATA + SECTOR_USER]))
    header = buf[12:16]
    buf[12:16] = bytes(4)
    _ecc_pq(buf, 86, 24, 2, 86, 2076)
    _ecc_pq(buf, 52, 43, 86, 88, 2248)
    buf[12:16] = header
    return bytes(buf)


def _user(f, lba):
    f.seek(lba * SECTOR_RAW + DATA)
    return f.read(SECTOR_USER)


def parse_iso(f):
    """{'DIR/NAME.EXT': {'lba', 'size', 'sectors'}} for every file of the image"""
    entries = {}

    def walk(lba, size, path):
        for s in range((size + SECTOR_USER - 1) // SECTOR_USER):
            sec = _user(f, lba + s)
            i = 0
            while i < SECTOR_USER and sec[i]:
                n, flags, nl = sec[i], sec[i + 25], sec[i + 32]
                name = sec[i + 33:i + 33 + nl]
                elba, esize = struct.unpack_from('<I', sec, i + 2)[0], struct.unpack_from('<I', sec, i + 10)[0]
                if name not in (b'\0', b'\1'):
                    full = path + name.decode('ascii').split(';')[0]
                    if flags & 2:
                        walk(elba, esize, full + '/')
                    else:
                        entries[full] = {'lba': elba, 'size': esize, 'sectors': (esize + SECTOR_USER - 1) // SECTOR_USER}
                i += n

    root = _user(f, 16)[156:156 + 34]
    walk(struct.unpack_from('<I', root, 2)[0], struct.unpack_from('<I', root, 10)[0], '')
    return entries


def read_file(f, name, entries):
    e = entries[name]
    return b''.join(_user(f, e['lba'] + i) for i in range(e['sectors']))[:e['size']]


def patch_iso(src_bin, out_bin, replacements, region='us'):
    """copy src_bin to out_bin and write each {name: data} (same size as the file) over its sectors;
    region 'us' replaces the Japanese license text with the American one, 'jp' keeps it"""
    if region not in ('us', 'jp'):
        raise ValueError(f'unknown PlayStation region: {region}')
    os.makedirs(os.path.dirname(os.path.abspath(out_bin)), exist_ok=True)
    shutil.copyfile(src_bin, out_bin)           # raises SameFileError rather than overwrite the source
    with open(out_bin, 'r+b') as f:
        entries = parse_iso(f)
        for name, data in replacements.items():
            e = entries[name]
            if len(data) != e['size']:
                raise SystemExit('%s: size changed (%d -> %d bytes)' % (name, e['size'], len(data)))
            for i in range(e['sectors']):
                f.seek((e['lba'] + i) * SECTOR_RAW)
                raw = f.read(SECTOR_RAW)
                f.seek((e['lba'] + i) * SECTOR_RAW)
                f.write(encode_form1_sector(raw, data[i * SECTOR_USER:(i + 1) * SECTOR_USER].ljust(SECTOR_USER, b'\0')))
        if region == 'us':
            f.seek(LICENSE_LBA * SECTOR_RAW)
            raw = f.read(SECTOR_RAW)
            f.seek(LICENSE_LBA * SECTOR_RAW)
            f.write(encode_form1_sector(raw, US_LICENSE))
