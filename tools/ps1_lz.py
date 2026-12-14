"""tools/ps1_lz.py - the PlayStation archives (GM/*.DAT, OP/*.DAT, FLD/*.DAT): read, decompress, recompress.

Archive: u32 count, u32 total, then (u32 offset from the archive start, u32 compressed size) per entry
(offset 0xffffffff: no entry), little-endian. Entry: LZ as decoded by RAM 0x80078b3c: a flag byte (read when
the previous 8 are used, LSB first, 1 = literal byte), then tokens copying from `dist` bytes back:
  b >= 0xc0: len ((b >> 2) & 15) + 4, dist (b & 3) << 8 | next byte
  0x80-0xbf: len ((b >> 5) & 1) + 2, dist b & 0x1f, or the next byte if that is 0
  0x7f:      len u16 + 2, dist u16
  0x00-0x7e: len b + 4, dist u16
Decoding stops when the entry's compressed size is used up; there is no stored output size."""
import struct


def entries(arc):
    """[(offset, size) or None] of an archive"""
    n = struct.unpack_from('<I', arc)[0]
    out = []
    for k in range(n):
        off, size = struct.unpack_from('<2I', arc, 8 + 8 * k)
        out.append(None if off == 0xffffffff else (off, size))
    return out


def decompress(src):
    out, p, flags = bytearray(), 0, 0
    while p < len(src):
        flags >>= 1
        if not flags & 0x100:
            flags = src[p] | 0xff00
            p += 1
        if flags & 1:
            out.append(src[p])
            p += 1
            continue
        if p == len(src):
            break
        b = src[p]
        p += 1
        if b >= 0xc0:
            n, dist = ((b >> 2) & 15) + 4, (b & 3) << 8 | src[p]
            p += 1
        elif b & 0x80:
            n, dist = ((b >> 5) & 1) + 2, b & 0x1f
            if not dist:
                dist, p = src[p], p + 1
        elif b == 0x7f:
            n, dist = struct.unpack_from('<H', src, p)[0] + 2, struct.unpack_from('<H', src, p + 2)[0]
            p += 4
        else:
            n, dist = b + 4, struct.unpack_from('<H', src, p)[0]
            p += 2
        for _ in range(n):
            out.append(out[-dist])
    return bytes(out)


def _token(n, dist):
    """the shortest token for a match, or None"""
    if 2 <= n <= 3 and 1 <= dist <= 0xff:
        return bytes([0x80 | (n - 2) << 5 | dist]) if dist < 0x20 else bytes([0x80 | (n - 2) << 5, dist])
    if 4 <= n <= 19 and 1 <= dist <= 0x3ff:
        return bytes([0xc0 | (n - 4) << 2 | dist >> 8, dist & 0xff])
    if 4 <= n <= 130 and dist <= 0xffff:
        return bytes([n - 4]) + struct.pack('<H', dist)
    if n <= 0x10001 and dist <= 0xffff:
        return b'\x7f' + struct.pack('<2H', n - 2, dist)
    return None


def compress(data):
    """greedy LZ (hash chains of 3-byte keys) in the format above; decompress(compress(x)) == x"""
    out, flags_at, bit = bytearray(), 0, 8
    chains, i = {}, 0

    def emit(literal, payload):
        nonlocal flags_at, bit
        if bit == 8:
            flags_at, bit = len(out), 0
            out.append(0)
        if literal:
            out[flags_at] |= 1 << bit
        bit += 1
        out.extend(payload)

    def best(i):
        n_best, d_best, gain = 0, 0, 0
        for j in reversed(chains.get(data[i:i + 3], ())[-64:]):
            if i - j > 0xffff:
                break
            n = 0
            while i + n < len(data) and data[j + n] == data[i + n] and n < 0x10001:
                n += 1
            t = _token(n, i - j)
            if t and n - len(t) > gain:
                n_best, d_best, gain = n, i - j, n - len(t)
        for d in range(1, min(i, 0xff) + 1):     # 2-byte matches the 3-byte chains miss
            if gain >= 1:
                break
            if data[i - d:i - d + 2] == data[i:i + 2]:
                n = 3 if data[i - d + 2:i - d + 3] == data[i + 2:i + 3] and i + 2 < len(data) else 2
                t = _token(n, d)
                if t and n - len(t) > gain:
                    n_best, d_best, gain = n, d, n - len(t)
        return n_best, d_best

    while i < len(data):
        n, d = best(i)
        if n:
            emit(False, _token(n, d))
        else:
            emit(True, data[i:i + 1])
            n = 1
        for k in range(i, i + n):
            chains.setdefault(data[k:k + 3], []).append(k)
        i += n
    return bytes(out)


def build(parts):
    """an archive of already compressed parts (None: no entry)"""
    head = 8 + 8 * len(parts)
    body, table = bytearray(), []
    for p in parts:
        if p is None:
            table.append((0xffffffff, 0))
        else:
            table.append((head + len(body), len(p)))
            body += p
            body += bytes(-len(p) % 16)                # each entry padded to 16 bytes
    arc = struct.pack('<2I', len(parts), head + len(body))
    return arc + b''.join(struct.pack('<2I', *t) for t in table) + body


def entry(arc, k):
    """entry k of an archive, decompressed"""
    off, size = entries(arc)[k]
    return decompress(arc[off:off + size])


def repack(arc, new, max_size=None):
    """the archive with the entries in new ({index: decompressed bytes}) recompressed, the others as they are,
    padded to the original size (or kept at its new length when max_size allows growth within existing sectors)"""
    parts = [arc[e[0]:e[0] + e[1]] if e else None for e in entries(arc)]
    for k, raw in new.items():
        parts[k] = compress(raw)
    out = build(parts)
    limit = len(arc) if max_size is None else max_size
    assert len(out) <= limit, 'archive grows by %d bytes' % (len(out) - limit)
    return out + bytes(max(0, len(arc) - len(out)))
