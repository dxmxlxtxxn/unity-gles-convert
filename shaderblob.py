"""Shader blobs: per platform, LZ4 segments holding an entry table and the programs themselves."""
import struct
from unityfs import lz4


def lz4_store(b):
    """valid LZ4 block made of literals only"""
    n = len(b); o = bytearray()
    if n < 15:
        o.append(n << 4)
    else:
        o.append(0xF0); r = n - 15
        o += b"\xff" * (r // 255) + bytes([r % 255])
    return bytes(o + b)


def segments(v, k):
    return [lz4(v["compressedBlob"][o:o + c], d) for o, c, d in zip(v["offsets"][k], v["compressedLengths"][k], v["decompressedLengths"][k])]


def entries(segs):
    """-> [(segment, offset, length)]"""
    n = struct.unpack_from("<I", segs[0], 0)[0]
    return [(s, o, l) for o, l, s in struct.iter_unpack("<III", segs[0][4:4 + 12 * n])]
