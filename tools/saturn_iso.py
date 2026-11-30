"""tools/saturn_iso.py - Sega Saturn Mode 1/2352 sector codec and ISO-9660 file patcher.

Stdlib-only ECMA-130 Mode 1/2352 (Sync, BCD MSF, EDC, Reed-Solomon P/Q ECC) encoder and
flat-root ISO-9660 reader/patcher for Sega Saturn Track 1 .bin/.cue images."""
import os, re, shutil, struct

SECTOR_RAW = 2352
SECTOR_USER = 2048
POSTGAP = 150           # sectors between the data track and the audio track (2 s)
PREGAP = 150
SYNC = b'\x00' + b'\xff' * 10 + b'\x00'
_CUE_FILE_RE = re.compile(r'(?im)^(\s*FILE\s+)(?:"([^"]+)"|(\S+))')

# Sega Saturn IP.BIN area codes (canonical order) and exact 28-byte BIOS validation strings (sega_101.bin @ 0x6f00)
SATURN_AREAS = (
    ('J', b'For JAPAN.                  '),
    ('T', b'For TAIWAN and PHILIPINES.  '),
    ('U', b'For USA and CANADA.         '),
    ('B', b'For BRAZIL.                 '),
    ('K', b'For KOREA.                  '),
    ('A', b'For ASIA PAL area.          '),
    ('E', b'For EUROPE.                 '),
    ('L', b'For LATIN AMERICA.          '),
)
_AREA_MAP = dict(SATURN_AREAS)
REGION_FREE = ''.join(code for code, _ in SATURN_AREAS)
_AREA_BRA = b'\xa0\x0e\x00\x09'  # SH-2: bra +0x20; nop (skips one 32-byte area block)
_IP_LOAD_ADDR = 0x06002000
_IP_AREA_OFF = 0x0E00

# Precompute ECMA-130 EDC (reflected CRC-32 poly 0xD8018001) and GF(2^8) ECC lookup tables
_EDC_LUT = []
for _i in range(256):
    _v = _i
    for _ in range(8):
        _v = (_v >> 1) ^ (0xD8018001 if (_v & 1) else 0)
    _EDC_LUT.append(_v)

_ECC_F = [0] * 256
_ECC_B = [0] * 256
for _i in range(256):
    _j = (_i << 1) ^ (0x11D if (_i & 0x80) else 0)
    _ECC_F[_i] = _j
    _ECC_B[_i ^ _j] = _i


def _bcd(n):
    return ((n // 10) << 4) | (n % 10)


def _edc(data):
    crc = 0
    lut = _EDC_LUT
    for b in data:
        crc = (crc >> 8) ^ lut[(crc ^ b) & 0xFF]
    return crc


def _ecc_pq(buf, major_count, minor_count, major_mult, minor_inc, dest_off):
    size = major_count * minor_count
    f_lut, b_lut = _ECC_F, _ECC_B
    for major in range(major_count):
        index = (major >> 1) * major_mult + (major & 1)
        a = b = 0
        for _ in range(minor_count):
            t = buf[12 + index]
            index += minor_inc
            if index >= size:
                index -= size
            a ^= t
            b ^= t
            a = f_lut[a]
        a = b_lut[f_lut[a] ^ b]
        buf[dest_off + major] = a
        buf[dest_off + major + major_count] = a ^ b


def encode_mode1_sector(lba, user_data):
    """Build one unscrambled 2352-byte Mode 1 sector for `lba` from 2048 bytes of user data."""
    if len(user_data) != SECTOR_USER:
        raise ValueError(f'expected {SECTOR_USER} bytes of user data, got {len(user_data)}')
    if lba < 0:
        raise ValueError(f'invalid negative LBA: {lba}')
    t = lba + PREGAP
    buf = bytearray(SECTOR_RAW)
    buf[0:12] = SYNC
    buf[12] = _bcd(t // 4500)
    buf[13] = _bcd((t // 75) % 60)
    buf[14] = _bcd(t % 75)
    buf[15] = 0x01
    buf[16:2064] = user_data
    struct.pack_into('<I', buf, 2064, _edc(memoryview(buf)[:2064]))
    # bytes 2068..2075 remain zero; compute Reed-Solomon P (172 B) then Q (104 B)
    _ecc_pq(buf, 86, 24, 2, 86, 2076)
    _ecc_pq(buf, 52, 43, 86, 88, 2248)
    return bytes(buf)


def verify_mode1_sector(lba, raw_sector):
    """Return True iff `raw_sector` is a bit-for-bit valid Mode 1/2352 sector for `lba`."""
    return len(raw_sector) == SECTOR_RAW and encode_mode1_sector(lba, raw_sector[16:2064]) == raw_sector


def _norm_name(name):
    return name.strip('/').split(';')[0].upper()


def _same_path(a, b):
    na, nb = os.path.normcase(os.path.abspath(a)), os.path.normcase(os.path.abspath(b))
    if na == nb:
        return True
    return os.path.exists(a) and os.path.exists(b) and os.path.samefile(a, b)


def _read_sector_user(f, lba):
    f.seek(lba * SECTOR_RAW + 16)
    data = f.read(SECTOR_USER)
    if len(data) != SECTOR_USER:
        raise ValueError(f'unexpected EOF reading LBA {lba}')
    return data


def parse_iso(f):
    """Parse flat ISO-9660 root directory from an open Mode 1/2352 file object.

    Returns dict mapping normalized uppercase filename (without ';1') to
    {'lba', 'size', 'sectors', 'dir_sec', 'dir_off'}."""
    pvd = _read_sector_user(f, 16)
    if pvd[0:6] != b'\x01CD001':
        raise ValueError('sector 16 is not an ISO-9660 Primary Volume Descriptor')
    root_lba = struct.unpack_from('<I', pvd, 156 + 2)[0]
    root_size = struct.unpack_from('<I', pvd, 156 + 10)[0]
    n_sec = (root_size + SECTOR_USER - 1) // SECTOR_USER
    entries = {}
    for i in range(n_sec):
        sec_lba = root_lba + i
        sec = _read_sector_user(f, sec_lba)
        pos = 0
        while pos < SECTOR_USER:
            rec_len = sec[pos]
            if rec_len == 0:
                break
            flags = sec[pos + 25]
            nlen = sec[pos + 32]
            raw_name = sec[pos + 33:pos + 33 + nlen].decode('ascii', 'replace')
            if not (flags & 2):
                lba = struct.unpack_from('<I', sec, pos + 2)[0]
                size = struct.unpack_from('<I', sec, pos + 10)[0]
                entries[_norm_name(raw_name)] = {
                    'lba': lba,
                    'size': size,
                    'sectors': (size + SECTOR_USER - 1) // SECTOR_USER,
                    'dir_sec': sec_lba,
                    'dir_off': pos,
                }
            pos += rec_len
    return entries


def read_iso_file(f, name, entries=None):
    """Read exact bytes of one ISO-9660 root file by name."""
    if entries is None:
        entries = parse_iso(f)
    key = _norm_name(name)
    if key not in entries:
        raise KeyError(f'file not found in ISO root: {name}')
    entry = entries[key]
    out = bytearray()
    rem, lba = entry['size'], entry['lba']
    while rem > 0:
        take = min(SECTOR_USER, rem)
        out.extend(_read_sector_user(f, lba)[:take])
        rem -= take
        lba += 1
    return bytes(out)


def _prepare_cue(src_bin, out_bin, out_cue):
    """Locate and validate source .cue and companion tracks before any disk writes."""
    if not _same_path(os.path.dirname(out_bin), os.path.dirname(out_cue)):
        raise ValueError('out_bin and out_cue must be in the same directory')
    src_dir = os.path.dirname(src_bin)
    src_base = os.path.basename(src_bin).lower()
    src_cue = cue_text = cue_files = None
    for name in sorted(os.listdir(src_dir)):
        if not name.lower().endswith('.cue'):
            continue
        path = os.path.join(src_dir, name)
        with open(path, 'r', encoding='utf-8', errors='replace') as f:
            text = f.read()
        files = [m.group(2) or m.group(3) for m in _CUE_FILE_RE.finditer(text)]
        if files and os.path.basename(files[0]).lower() == src_base:
            src_cue, cue_text, cue_files = path, text, files
            break
    if src_cue is None:
        raise FileNotFoundError(f'no source .cue referencing {os.path.basename(src_bin)} in {src_dir}')
    if _same_path(out_cue, src_cue):
        raise ValueError(f'refusing to overwrite source .cue: {src_cue}')
    extras = []
    for extra in cue_files[1:]:
        src_extra = os.path.abspath(os.path.join(src_dir, extra))
        if not os.path.isfile(src_extra):
            raise FileNotFoundError(f'missing companion track referenced by .cue: {src_extra}')
        extras.append((src_extra, os.path.basename(extra)))
    return cue_text, extras


def _write_out_cue(out_bin, out_cue, cue_text, extras):
    out_dir = os.path.dirname(out_cue)
    for src_extra, base in extras:
        dst_extra = os.path.abspath(os.path.join(out_dir, base))
        if not _same_path(src_extra, dst_extra):
            if not os.path.isfile(dst_extra) or os.path.getsize(dst_extra) != os.path.getsize(src_extra):
                shutil.copyfile(src_extra, dst_extra)
    idx = [0]
    def _sub(m):
        i = idx[0]
        idx[0] += 1
        target = os.path.basename(out_bin) if i == 0 else os.path.basename(m.group(2) or m.group(3))
        return f'{m.group(1)}"{target}"'
    out_text = _CUE_FILE_RE.sub(_sub, cue_text)
    with open(out_cue, 'w', encoding='utf-8', newline='\n') as f:
        f.write(out_text)


def normalize_regions(regions):
    """Validate and return Sega Saturn area codes in canonical JTUBKAEL order."""
    raw = regions.strip().upper()
    bad = sorted(set(raw) - set(_AREA_MAP))
    if not raw or bad:
        raise ValueError(f'invalid Saturn region {regions!r}: use letters from {REGION_FREE}')
    return ''.join(code for code, _ in SATURN_AREAS if code in raw)


def _ip_size(buf):
    """Validate and return the IP.BIN size from sector 0 (must fit in sectors 0..15 before PVD)."""
    ip_size = struct.unpack_from('>I', buf, 0x00E0)[0]
    if ip_size < 0x1000 or ip_size % SECTOR_USER != 0 or ip_size > 16 * SECTOR_USER:
        raise ValueError(f'unsupported IP.BIN size: 0x{ip_size:x}')
    return ip_size


def patch_ip_region(ip, regions=REGION_FREE):
    """Patch Saturn IP.BIN area symbols (0x0040) and 32-byte BIOS area blocks (0x0E00).

    When the region count changes, shifts SYS_INIT right after the area blocks and relocates
    its mov.l literal-pool pointers inside [0x06002000+old_init, 0x06002000+ip_size)."""
    if len(ip) < _IP_AREA_OFF or ip[0:15] != b'SEGA SEGASATURN':
        raise ValueError('not a Sega Saturn IP.BIN header')
    codes = normalize_regions(regions)
    ip_size = _ip_size(ip)
    if len(ip) < ip_size:
        raise ValueError(f'truncated IP.BIN: got {len(ip)} bytes, need {ip_size}')

    old_n = 0
    while old_n < len(SATURN_AREAS) and ip[_IP_AREA_OFF + old_n * 32:_IP_AREA_OFF + old_n * 32 + 4] == _AREA_BRA:
        old_n += 1
    hdr_n = len(ip[0x0040:0x0050].rstrip(b' '))
    if old_n == 0 or old_n != hdr_n:
        raise ValueError(f'IP.BIN area block count ({old_n}) does not match header ({hdr_n})')

    old_init = _IP_AREA_OFF + old_n * 32
    new_init = _IP_AREA_OFF + len(codes) * 32
    shift = new_init - old_init

    out = bytearray(ip[:ip_size])
    out[0x0040:0x0050] = codes.encode('ascii').ljust(16, b' ')
    for i, code in enumerate(codes):
        off = _IP_AREA_OFF + i * 32
        out[off:off + 32] = _AREA_BRA + _AREA_MAP[code]

    if shift != 0:
        if shift > 0 and any(ip[ip_size - shift:ip_size]):
            raise ValueError('IP.BIN SYS_INIT has insufficient trailing zero padding to add area blocks')
        sys_len = ip_size - old_init - max(shift, 0)
        sys_init = bytearray(ip[old_init:old_init + sys_len])
        lo, hi = _IP_LOAD_ADDR + old_init, _IP_LOAD_ADDR + ip_size
        # shortcut: scans all halfwords for SH-2 mov.l @(disp,PC) (0xDnxx), calibrated for T-6601G V1.200;
        # upgrade to code/data separation if reused on other Saturn titles
        targets = set()
        for off in range(0, sys_len, 2):
            w = struct.unpack_from('>H', sys_init, off)[0]
            if (w >> 12) == 0xD:
                tgt = (off & ~3) + 4 + (w & 0xFF) * 4       # old_init is 32-byte aligned
                if 0 <= tgt <= sys_len - 4:
                    targets.add(tgt)
        for tgt in targets:
            val = struct.unpack_from('>I', sys_init, tgt)[0]
            if lo <= val < hi:
                moved = val + shift
                if not (_IP_LOAD_ADDR + new_init <= moved < hi):
                    raise ValueError(f'IP.BIN relocated pointer out of range: 0x{val:08x} -> 0x{moved:08x}')
                struct.pack_into('>I', sys_init, tgt, moved)
        out[new_init:new_init + sys_len] = sys_init
        if shift < 0:
            out[new_init + sys_len:ip_size] = bytes(-shift)
    return bytes(out)


def patch_iso(src_bin, out_bin, replacements, out_cue=None, fresh=True, region=None):
    """Patch files in-place into a Mode 1/2352 Saturn Track 1 image.

    A file that outgrows its sectors (PUYOSHOW.FLD with the skit subtitles) moves to the end of
    the track, followed by a new 150-sector gap; the track grows by that much, so the volume
    size and the entries pointing past the track (SEGACDDA, into the audio track) move along.
    Pass region (e.g. REGION_FREE = 'JTUBKAEL') to patch IP.BIN area codes in sectors 0..N.

    Defaults to fresh=True (copies src_bin -> out_bin for deterministic builds). Pass
    fresh=False only to overlay onto an existing out_bin of the patched size (<1s dev loop)."""
    src_bin = os.path.abspath(src_bin)
    out_bin = os.path.abspath(out_bin)
    if _same_path(src_bin, out_bin):
        raise ValueError(f'refusing to overwrite source image: {src_bin}')
    cue_plan = None
    if out_cue is not None:
        out_cue = os.path.abspath(out_cue)
        cue_plan = _prepare_cue(src_bin, out_bin, out_cue)

    with open(src_bin, 'rb') as sf:
        entries = parse_iso(sf)
        pvd = bytearray(_read_sector_user(sf, 16))
        ip_patched = None
        if region is not None:
            sec0 = _read_sector_user(sf, 0)
            ip_size = _ip_size(sec0)
            ip_raw = sec0 + b''.join(_read_sector_user(sf, lba) for lba in range(1, ip_size // SECTOR_USER))
            ip_patched = patch_ip_region(ip_raw, region)
    track_end = os.path.getsize(src_bin) // SECTOR_RAW

    # Validate all replacements before touching disk; files that outgrow their sectors move to the end
    staged = []
    end = track_end
    for raw_name, new_data in replacements.items():
        key = _norm_name(raw_name)
        if key not in entries:
            raise KeyError(f'file not found in ISO root: {raw_name}')
        ent = entries[key]
        lba, sectors = ent['lba'], ent['sectors']
        if len(new_data) > sectors * SECTOR_USER:
            lba, sectors = end, (len(new_data) + SECTOR_USER - 1) // SECTOR_USER
            end += sectors
        staged.append((key, ent, new_data, lba, sectors))
    growth = end - track_end + (POSTGAP if end > track_end else 0)

    out_dir = os.path.dirname(out_bin)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    out_size = (track_end + growth) * SECTOR_RAW
    need_copy = fresh or not os.path.isfile(out_bin) or os.path.getsize(out_bin) != out_size
    if need_copy:
        shutil.copyfile(src_bin, out_bin)

    dir_cache = {}
    summary = {}

    def dir_sector(of, dsec):
        # read from out_bin to preserve sibling overlays
        if dsec not in dir_cache:
            dir_cache[dsec] = bytearray(_read_sector_user(of, dsec))
        return dir_cache[dsec]

    with open(out_bin, 'r+b') as of:
        if ip_patched is not None:
            for lba in range(len(ip_patched) // SECTOR_USER):
                of.seek(lba * SECTOR_RAW)
                of.write(encode_mode1_sector(lba, ip_patched[lba * SECTOR_USER:(lba + 1) * SECTOR_USER]))

        for key, ent, new_data, lba, sectors in staged:
            for i in range(sectors):
                chunk = bytes(new_data[i * SECTOR_USER:(i + 1) * SECTOR_USER]).ljust(SECTOR_USER, b'\x00')
                of.seek((lba + i) * SECTOR_RAW)
                of.write(encode_mode1_sector(lba + i, chunk))

            # Update LE + BE file LBA and size in the root directory sector
            sec, doff = dir_sector(of, ent['dir_sec']), ent['dir_off']
            # keep the original size when a file shrinks: MAME's Saturn CD loader hangs on a shrunk H_PUYODT.BIN
            size = max(len(new_data), ent['size'])
            struct.pack_into('<I', sec, doff + 2, lba)
            struct.pack_into('>I', sec, doff + 6, lba)
            struct.pack_into('<I', sec, doff + 10, size)
            struct.pack_into('>I', sec, doff + 14, size)
            summary[key] = {'lba': lba, 'old_size': ent['size'], 'new_size': len(new_data), 'sectors': sectors}

        if growth:
            for lba in range(end, track_end + growth):                  # the new gap before the audio track
                of.seek(lba * SECTOR_RAW)
                of.write(encode_mode1_sector(lba, bytes(SECTOR_USER)))
            for ent in entries.values():                                # entries in the audio track move with it
                if ent['lba'] >= track_end:
                    sec, doff = dir_sector(of, ent['dir_sec']), ent['dir_off']
                    struct.pack_into('<I', sec, doff + 2, ent['lba'] + growth)
                    struct.pack_into('>I', sec, doff + 6, ent['lba'] + growth)
            volume = struct.unpack_from('<I', pvd, 80)[0] + growth
            struct.pack_into('<I', pvd, 80, volume)
            struct.pack_into('>I', pvd, 84, volume)
            of.seek(16 * SECTOR_RAW)
            of.write(encode_mode1_sector(16, bytes(pvd)))

        for dsec, sec_buf in dir_cache.items():
            of.seek(dsec * SECTOR_RAW)
            of.write(encode_mode1_sector(dsec, bytes(sec_buf)))

    if cue_plan is not None:
        _write_out_cue(out_bin, out_cue, *cue_plan)
    return summary
