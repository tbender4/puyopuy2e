"""tools/ps1_iso.py - PlayStation Mode 2/2352 Form 1 sector codec and ISO-9660 file patcher.

Rewrites Form 1 files in place: each sector keeps its sync, header and subheader, gets the new
2048 bytes and a fresh EDC/ECC (emulators "correct" a stale one back to the old data). EDC and
ECC are the Mode 1 ones (cdrom), over the subheader on and with the header zeroed."""
import os, shutil, struct
from cdrom import SECTOR_RAW, SECTOR_USER, edc, write_ecc

DATA = 24                       # user data offset in a Form 1 sector (after the 8-byte subheader)
LICENSE_LBA = 4                 # system area license text: emulators pick the console region from it
US_LICENSE = b'          Licensed  by          Sony Computer Entertainment Amer  ica '.ljust(SECTOR_USER, b'\0')


def encode_form1_sector(raw, user_data):
    """raw (2352-byte Form 1 sector) with its user data replaced and EDC/ECC recomputed"""
    if len(raw) != SECTOR_RAW or raw[15] != 2 or raw[18] & 0x20 or len(user_data) != SECTOR_USER:
        raise ValueError('Expected Mode 2 Form 1 sector with 2048 user bytes')
    buf = bytearray(raw)
    buf[DATA:DATA + SECTOR_USER] = user_data
    struct.pack_into('<I', buf, DATA + SECTOR_USER, edc(memoryview(buf)[16:DATA + SECTOR_USER]))
    header = buf[12:16]
    buf[12:16] = bytes(4)
    write_ecc(buf)
    buf[12:16] = header
    return bytes(buf)


def _user(f, lba):
    f.seek(lba * SECTOR_RAW + DATA)
    return f.read(SECTOR_USER)


def parse_iso(f):
    """{'DIR/NAME.EXT': {'lba', 'size', 'sectors'}} for every file of the image"""
    entries = {}
    sectors = f.seek(0, os.SEEK_END) // SECTOR_RAW
    seen = set()

    def walk(lba, size, path):
        if lba in seen or lba + (size + SECTOR_USER - 1) // SECTOR_USER > sectors:
            raise ValueError(f'Invalid ISO directory at sector {lba}')
        seen.add(lba)
        for s in range((size + SECTOR_USER - 1) // SECTOR_USER):
            sec = _user(f, lba + s)
            i = 0
            while i < SECTOR_USER and sec[i]:
                if sec[i] < 34 or i + sec[i] > len(sec) or 33 + sec[i + 32] > sec[i]:
                    raise ValueError(f'Invalid directory record in sector {lba + s}')
                n, flags, nl = sec[i], sec[i + 25], sec[i + 32]
                name = sec[i + 33:i + 33 + nl]
                elba, esize = struct.unpack_from('<I', sec, i + 2)[0], struct.unpack_from('<I', sec, i + 10)[0]
                if name not in (b'\0', b'\1'):
                    full = path + name.decode('ascii').split(';')[0]
                    if flags & 2:
                        walk(elba, esize, full + '/')
                    else:
                        count = (esize + SECTOR_USER - 1) // SECTOR_USER
                        if elba + count > sectors:
                            raise ValueError(f'{full} extends past the end of the disc')
                        entries[full] = {'lba': elba, 'size': esize, 'sectors': count}
                i += n

    pvd = _user(f, 16)
    if pvd[:7] != b'\x01CD001\x01':
        raise ValueError('Missing ISO-9660 volume descriptor in sector 16')
    root = pvd[156:156 + 34]
    walk(struct.unpack_from('<I', root, 2)[0], struct.unpack_from('<I', root, 10)[0], '')
    return entries


def read_file(f, name, entries):
    e = entries[name]
    return b''.join(_user(f, e['lba'] + i) for i in range(e['sectors']))[:e['size']]


def _build_iso_dir_record(name_bytes, lba, size, xa_su):
    """Build an even-length ISO-9660 + CD-ROM XA directory record."""
    nl = len(name_bytes)
    pad = b'\0' if nl % 2 == 0 else b''
    rec_len = 33 + nl + len(pad) + len(xa_su)
    # 7-byte recording date (1996-11-15 00:00:00 +09:00), flags=0 (file), vol_seq=1
    date7 = bytes([96, 11, 15, 0, 0, 0, 36])
    rec = (
        bytes([rec_len, 0])
        + struct.pack('<I', lba) + struct.pack('>I', lba)
        + struct.pack('<I', size) + struct.pack('>I', size)
        + date7
        + bytes([0, 0, 0])  # flags=0 (file), unit=0, gap=0
        + struct.pack('<H', 1) + struct.pack('>H', 1)
        + bytes([nl]) + name_bytes + pad + xa_su
    )
    assert len(rec) == rec_len
    return rec


def _insert_root_entries(f, extra_files, entries):
    """Write extra_files [(name, lba, data), ...] to Form 1 sectors and insert into root directory."""
    total_secs = f.seek(0, os.SEEK_END) // SECTOR_RAW
    pvd = _user(f, 16)
    root_lba = struct.unpack_from('<I', pvd, 156 + 2)[0]
    root_sz = struct.unpack_from('<I', pvd, 156 + 10)[0]
    if root_sz != SECTOR_USER:
        raise ValueError(f'Expected 1-sector root dir, got {root_sz}')

    # Parse existing root dir records
    f.seek(root_lba * SECTOR_RAW)
    root_raw = f.read(SECTOR_RAW)
    rsec = root_raw[DATA:DATA + SECTOR_USER]
    recs = []
    xa_file_su = None
    i = 0
    while i < SECTOR_USER and rsec[i]:
        n = rsec[i]
        rec = rsec[i:i + n]
        nl = rec[32]
        nm = rec[33:33 + nl]
        if (rec[25] & 2) == 0 and xa_file_su is None:
            xa_file_su = rec[33 + nl + (0 if nl % 2 else 1):]
        recs.append((nm, rec))
        i += n
    if not xa_file_su:
        xa_file_su = bytes.fromhex('000000000d555841000000000000')

    used = [(e['lba'], e['lba'] + e['sectors'], nm) for nm, e in entries.items()]
    for name, lba, data in extra_files:
        if '/' in name:
            raise ValueError(f'extra_files only supports root-dir files, got {name!r}')
        secs = (len(data) + SECTOR_USER - 1) // SECTOR_USER
        if lba < root_lba + 1:
            raise ValueError(f'{name} LBA {lba} overlaps ISO system/root area (< {root_lba + 1})')
        if lba + secs > total_secs:
            raise ValueError(f'{name} (LBA {lba}+{secs}) extends past end of disc ({total_secs})')
        for u0, u1, uname in used:
            if lba < u1 and lba + secs > u0:
                raise ValueError(f'{name} (LBA {lba}..{lba + secs - 1}) overlaps {uname} (LBA {u0}..{u1 - 1})')
        used.append((lba, lba + secs, name))
        # Write Form 1 sectors with Mode 2 Form 1 Data/EOF subheaders and fresh EDC/ECC
        for s in range(secs):
            f.seek((lba + s) * SECTOR_RAW)
            raw = bytearray(f.read(SECTOR_RAW))
            sub = b'\x00\x00\x89\x00' if s == secs - 1 else b'\x00\x00\x08\x00'
            raw[16:20] = sub
            raw[20:24] = sub
            chunk = data[s * SECTOR_USER:(s + 1) * SECTOR_USER].ljust(SECTOR_USER, b'\0')
            f.seek((lba + s) * SECTOR_RAW)
            f.write(encode_form1_sector(bytes(raw), chunk))
        iso_name = (name.upper() + ';1').encode('ascii')
        new_rec = _build_iso_dir_record(iso_name, lba, len(data), xa_file_su)
        # Keep '.' and '..' first, then alphabetical order per ECMA-119
        dot_recs = recs[:2]
        rest = [r for r in recs[2:] if r[0] != iso_name]
        rest.append((iso_name, new_rec))
        rest.sort(key=lambda kv: kv[0])
        recs = dot_recs + rest

    new_rsec = b''.join(rec for _, rec in recs)
    if len(new_rsec) > SECTOR_USER:
        raise ValueError(f'Root directory overflow ({len(new_rsec)} > {SECTOR_USER})')
    f.seek(root_lba * SECTOR_RAW)
    f.write(encode_form1_sector(root_raw, new_rsec.ljust(SECTOR_USER, b'\0')))


def patch_iso(src_bin, out_bin, replacements, region='us', extra_files=None):
    """copy src_bin to out_bin and write each {name: data} (same size as the file) over its sectors;
    region 'us' replaces the Japanese license text with the American one, 'jp' keeps it.
    Optional extra_files=[(name, lba, data), ...] writes root-dir Form 1 files into unused sectors."""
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
        if extra_files:
            _insert_root_entries(f, extra_files, entries)
        if region == 'us':
            f.seek(LICENSE_LBA * SECTOR_RAW)
            raw = f.read(SECTOR_RAW)
            f.seek(LICENSE_LBA * SECTOR_RAW)
            f.write(encode_form1_sector(raw, US_LICENSE))
