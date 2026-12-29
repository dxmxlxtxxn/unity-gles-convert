"""Read/write Unity serialized objects from a text type-tree dump (AssetRipper TypeTreeDumps format), for files
that ship without type trees. Values are plain dicts/lists; byte arrays stay bytes."""
import re, struct

LINE = re.compile(r"^(\t*)(.+?) (\S+) // ByteSize\{(\w+)\}.*?IsArray\{(\d)\}, MetaFlag\{(\w+)\}")
PRIM = {"int": "i", "unsigned int": "I", "SInt8": "b", "UInt8": "B", "char": "B", "bool": "B", "SInt16": "h", "UInt16": "H",
        "short": "h", "unsigned short": "H", "SInt32": "i", "UInt32": "I", "SInt64": "q", "UInt64": "Q", "long long": "q",
        "unsigned long long": "Q", "float": "f", "double": "d", "FileSize": "Q", "Type*": "I"}


class Node:
    __slots__ = ("type", "name", "kids", "align", "array", "fmt")


def load(dump, cls):
    s = open(dump, encoding="utf-8").read()
    i = s.index("// classID{%d}:" % cls); j = s.find("// classID", i + 10)
    st = []
    root = None
    for l in s[i:j if j > 0 else None].splitlines():
        m = LINE.match(l)
        if not m:
            continue
        n = Node(); d = len(m[1])
        n.type, n.name, n.kids, n.align, n.array = m[2], m[3], [], bool(int(m[6], 16) & 0x4000), m[5] == "1"
        n.fmt = PRIM.get(n.type)
        del st[d:]
        if st:
            st[-1].kids.append(n)
        else:
            root = n
        st.append(n)
    return root


def read(n, b, p=0):
    """-> value, next offset"""
    if n.array:
        c = struct.unpack_from("<i", b, p)[0]; p += 4
        assert 0 <= c <= len(b), (n.name, c, p)
        e = n.kids[1]
        if e.fmt and not e.align:
            z = struct.calcsize(e.fmt)
            v = bytes(b[p:p + c]) if z == 1 else list(struct.unpack_from("<%d%s" % (c, e.fmt), b, p)); p += c * z
        else:
            v = []
            for _ in range(c):
                x, p = read(e, b, p); v.append(x)
    elif n.fmt and not n.kids:
        v = struct.unpack_from("<" + n.fmt, b, p)[0]; p += struct.calcsize(n.fmt)
    elif len(n.kids) == 1 and n.kids[0].array:
        v, p = read(n.kids[0], b, p)
    else:
        v = {}
        for k in n.kids:
            v[k.name], p = read(k, b, p)
    if n.align:
        p += -p % 4
    return v, p


def write(n, v, o):
    if n.array:
        o += struct.pack("<i", len(v)); e = n.kids[1]
        if e.fmt and not e.align:
            o += bytes(v) if struct.calcsize(e.fmt) == 1 else struct.pack("<%d%s" % (len(v), e.fmt), *v)
        else:
            for x in v:
                write(e, x, o)
    elif n.fmt and not n.kids:
        o += struct.pack("<" + n.fmt, v)
    elif len(n.kids) == 1 and n.kids[0].array:
        write(n.kids[0], v, o)
    else:
        for k in n.kids:
            write(k, v[k.name], o)
    if n.align:
        o += bytes(-len(o) % 4)
    return o
