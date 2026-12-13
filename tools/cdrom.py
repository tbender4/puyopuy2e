"""ECMA-130 sector checks shared by Saturn Mode 1 and PlayStation Mode 2 Form 1."""

SECTOR_RAW = 2352
SECTOR_USER = 2048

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


def edc(data):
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


def write_ecc(buf):
    _ecc_pq(buf, 86, 24, 2, 86, 2076)
    _ecc_pq(buf, 52, 43, 86, 88, 2248)
