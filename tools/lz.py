def decompress(p, a):
    """Compile LZ (puyopuy2 0x1e72): 0 ends; 1-0x7f: that many literal bytes;
    0x80|k, b: copy k+3 bytes from 256-byte ring at pos-b-1. Returns (data, end)"""
    ring=bytearray(256); pos=0; out=bytearray()
    while True:
        n=p[a]; a+=1
        if n==0: return bytes(out), a
        if n<0x80:
            for _ in range(n):
                c=p[a]; a+=1; out.append(c); ring[pos]=c; pos=(pos+1)&255
        else:
            k=(n&0x7f)+3; src=(pos-p[a]-1)&255; a+=1
            for _ in range(k):
                c=ring[src]; out.append(c); ring[pos]=c; pos=(pos+1)&255; src=(src+1)&255
def compress(data):
    """greedy-optimal-ish LZ for the same format"""
    data = bytes(data)
    out, lit = bytearray(), bytearray()
    i, n = 0, len(data)
    rfind = data.rfind

    def flush():
        for k in range(0, len(lit), 0x7f):
            ch = lit[k:k + 0x7f]
            out.append(len(ch))
            out.extend(ch)
        lit.clear()

    while i < n:
        best, bo = 2, 0
        if i + 3 <= n:
            lo, maxl, limit = max(0, i - 256), min(0x7f + 3, n - i), i + 2
            while best < maxl:
                cand = rfind(data[i:i + best + 1], lo, limit)
                if cand == -1:
                    break
                best += 1
                while best < maxl and data[cand + best] == data[i + best]:
                    best += 1
                bo, limit = i - cand - 1, cand + best
        if best >= 3:
            flush()
            out.append(0x80 | (best - 3))
            out.append(bo)
            i += best
        else:
            lit.append(data[i])
            i += 1
    flush()
    out.append(0)
    return bytes(out)
