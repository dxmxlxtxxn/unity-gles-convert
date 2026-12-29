"""Minimal UnityFS (data.unity3d / AssetBundle) unpacker. usage: unityfs.py file outdir"""
import sys, os, struct, lzma
from multiprocessing import Pool


def lz4(s, usize):
    d, i, n = bytearray(), 0, len(s)
    while i < n:
        t = s[i]; i += 1
        l = t >> 4
        if l == 15:
            while True:
                b = s[i]; i += 1; l += b
                if b != 255:
                    break
        d += s[i:i + l]; i += l
        if i >= n:
            break
        off = s[i] | s[i + 1] << 8; i += 2
        l = (t & 15) + 4
        if l == 19:
            while True:
                b = s[i]; i += 1; l += b
                if b != 255:
                    break
        st = len(d) - off
        assert off and st >= 0
        if off >= l:
            d += d[st:st + l]
        else:
            d += (bytes(d[st:]) * (l // off + 1))[:l]
    assert len(d) == usize, (len(d), usize)
    return bytes(d)


def dec(a):
    b, usize, kind = a
    if kind == 0:
        return b
    if kind == 1:
        p, d = b[0], struct.unpack("<I", b[1:5])[0]
        f = [{"id": lzma.FILTER_LZMA1, "dict_size": d, "lc": p % 9, "lp": p // 9 % 5, "pb": p // 45}]
        return lzma.LZMADecompressor(lzma.FORMAT_RAW, filters=f).decompress(b[5:], usize)
    return lz4(b, usize)


def unpack(path, out):
    with open(path, "rb") as f:
        def cstr():
            r = b""
            while (c := f.read(1)) not in (b"\0", b""):
                r += c
            return r.decode()
        assert cstr() == "UnityFS"
        ver = struct.unpack(">I", f.read(4))[0]
        print("format", ver, cstr(), cstr())
        size, ci, ui, fl = struct.unpack(">QIII", f.read(20))
        if ver >= 7:
            f.seek(-f.tell() % 16, 1)
        pos = f.tell()
        if fl & 0x80:
            f.seek(size - ci)
        info = dec((f.read(ci), ui, fl & 63))
        f.seek(pos if fl & 0x80 else pos + ci)
        if fl & 0x200:
            f.seek(-f.tell() % 16, 1)
        p = 16
        nb = struct.unpack_from(">I", info, p)[0]; p += 4
        blocks = [struct.unpack_from(">IIH", info, p + 10 * i) for i in range(nb)]; p += 10 * nb
        nn = struct.unpack_from(">I", info, p)[0]; p += 4
        nodes = []
        for _ in range(nn):
            o, s, _fl = struct.unpack_from(">QQI", info, p); p += 20
            e = info.index(b"\0", p); nodes.append((o, s, info[p:e].decode())); p = e + 1
        tmp = os.path.join(out, "_blocks.bin")
        jobs = ((f.read(cs), us, bf & 63) for us, cs, bf in blocks)
        with open(tmp, "wb") as t:
            if nb < 200:
                for a in jobs:
                    t.write(dec(a))
            else:
                with Pool() as pool:
                    for b in pool.imap(dec, jobs, 8):
                        t.write(b)
        with open(tmp, "rb") as t:
            for o, s, n in nodes:
                t.seek(o)
                with open(os.path.join(out, os.path.basename(n)), "wb") as w:
                    while s:
                        b = t.read(min(s, 1 << 24)); assert b; w.write(b); s -= len(b)
                print(n, os.path.getsize(os.path.join(out, os.path.basename(n))))


if __name__ == "__main__":
    unpack(*sys.argv[1:3])
