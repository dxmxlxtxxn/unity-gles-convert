"""Minimal SerializedFile (format 22) reader and object replacer."""
import struct


class SerFile:
    def __init__(self, b):
        self.b = b
        self.msize, self.fsize, self.data = struct.unpack_from(">IQQ", b, 20)
        assert struct.unpack_from(">I", b, 8)[0] == 22 and b[16] == 0
        p = b.index(b"\0", 48) + 1
        self.target = struct.unpack_from("<i", b, p)[0]
        trees = b[p + 4]
        p += 5
        n = struct.unpack_from("<i", b, p)[0]; p += 4
        self.types = []
        for _ in range(n):
            c, _s, si = struct.unpack_from("<iBh", b, p); p += 7
            p += 32 if c == 114 or si >= 0 else 16
            self.types.append(c)
            if trees:
                nn, ns = struct.unpack_from("<ii", b, p); p += 8 + 32 * nn + ns
                p += 4 + 4 * struct.unpack_from("<i", b, p)[0]
        n = struct.unpack_from("<i", b, p)[0]; p += 4
        self.objs = []      # [entry offset, path id, start, size, class]
        for _ in range(n):
            p += -p % 4
            i, st, sz, t = struct.unpack_from("<qQII", b, p)
            self.objs.append([p, i, st, sz, self.types[t]]); p += 24

    def get(self, o):
        return self.b[self.data + o[2]:self.data + o[2] + o[3]]

    def replace(self, new):
        """new: {path id: bytes} -> whole file, objects laid out again in their original order"""
        h = bytearray(self.b[:self.data]); out = bytearray()
        for o in sorted(self.objs, key=lambda o: o[2]):
            d = new.get(o[1]) if o[1] in new else self.get(o)
            out += bytes(-len(out) % 16)
            struct.pack_into("<QI", h, o[0] + 8, len(out), len(d)); out += d
        struct.pack_into(">Q", h, 24, len(h) + len(out))
        return bytes(h + out)
