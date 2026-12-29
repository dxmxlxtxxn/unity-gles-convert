"""Rewrite the desktop GL programs of every Shader as OpenGL ES 3.1 and select OpenGLES3 as graphics API.
usage: convert_shaders.py structs.dump DATADIR OUTDIR     (Vulkan programs are left untouched)"""
import sys, os, struct
from multiprocessing import Pool
import typetree
from serfile import SerFile
from shaderblob import segments, entries, lz4_store
from glsl_es import convert, version

GLCORE, GLES3 = 15, 9
GL_TYPES, GLES31, GLES30 = (6, 7, 8), 3, 4          # GpuProgramType


def program(b):
    i = b.find(b"#ifdef VERTEX")
    if i < 0:
        return b
    assert struct.unpack_from("<i", b, 4)[0] in GL_TYPES
    n = struct.unpack_from("<I", b, i - 4)[0]; tail = b[i + n + -(i + n) % 4:]
    old = b[i:i + n].decode("latin1"); src = convert(old).encode("latin1")
    h = bytearray(b[:i]); struct.pack_into("<i", h, 4, GLES31 if version(old) == 310 else GLES30); struct.pack_into("<I", h, i - 4, len(src))
    h += src; h += bytes(-len(h) % 4)
    return bytes(h + tail)


def shader(v):
    k = v["platforms"].index(GLCORE)
    segs = segments(v, k); E = entries(segs); assert len(segs) == 1
    body = bytearray(4 + 12 * len(E)); struct.pack_into("<I", body, 0, len(E)); done = {}
    for i, (s, o, l) in enumerate(E):
        if (s, o, l) not in done:
            p = program(segs[s][o:o + l]); done[s, o, l] = (len(body), len(p)); body += p
        struct.pack_into("<III", body, 4 + 12 * i, *done[s, o, l], 0)
    old = v["compressedBlob"]; blob = b""
    for j in range(len(v["platforms"])):
        if j == k:
            c = lz4_store(bytes(body)); v["offsets"][j] = [len(blob)]; v["compressedLengths"][j] = [len(c)]; v["decompressedLengths"][j] = [len(body)]; blob += c
        else:
            off = []
            for o, c in zip(v["offsets"][j], v["compressedLengths"][j]):
                off.append(len(blob)); blob += old[o:o + c]
            v["offsets"][j] = off
    v["compressedBlob"] = blob; v["platforms"][k] = GLES3; n = 0
    for s in v["m_ParsedForm"]["m_SubShaders"]:
        for q in s["m_Passes"]:
            q["m_Platforms"] = bytes(GLES3 if x == GLCORE else x for x in q["m_Platforms"])
            for a in q:
                if a.startswith("prog"):
                    for l in q[a]["m_PlayerSubPrograms"]:
                        for r in l:
                            if r["m_GpuProgramType"] in GL_TYPES:
                                s_, o_, l_ = E[r["m_BlobIndex"]]; r["m_GpuProgramType"] = struct.unpack_from("<i", program(segs[s_][o_:o_ + l_]), 4)[0]; n += 1
    return n


def convert_file(data, dump):
    """-> (new bytes, summary); summary is empty when there was nothing to change"""
    S = SerFile(data); T = typetree.load(dump, 48); new = {}; n = 0; msg = ""
    for o in S.objs:
        if o[4] == 48:
            b = S.get(o); v, p = typetree.read(T, b)
            assert p == len(b) and typetree.write(T, v, bytearray()) == b, "Shader round trip"
            if GLCORE in v["platforms"]:
                n += shader(v); new[o[1]] = bytes(typetree.write(T, v, bytearray()))
        elif o[4] == 141:
            B = typetree.load(dump, 141); b = S.get(o); v, p = typetree.read(B, b)
            assert typetree.write(B, v, bytearray()) == b, "BuildSettings round trip"
            msg = f" graphics APIs {v['m_GraphicsAPIs']} -> [11]"; v["m_GraphicsAPIs"] = [11]; new[o[1]] = bytes(typetree.write(B, v, bytearray()))
    if not new:
        return data, ""
    out = S.replace(new); R = SerFile(out)          # reread: untouched objects must be identical
    A = {o[1]: S.get(o) for o in S.objs}; C = {o[1]: R.get(o) for o in R.objs}
    assert A.keys() == C.keys() and all(C[i] == new.get(i, A[i]) for i in A), "object mismatch"
    return out, f"{sum(o[4] == 48 for o in S.objs)} shaders, {n} programs{msg}"


def one(a):
    dump, src, dst = a
    out, msg = convert_file(open(src, "rb").read(), dump)
    if msg:
        open(dst, "wb").write(out)
    return msg and f"{os.path.basename(src)}: {msg}"


if __name__ == "__main__":
    dump, d, out = sys.argv[1:4]; os.makedirs(out, exist_ok=True)
    fs = [f for f in sorted(os.listdir(d)) if not f.endswith(".resS") and not f.startswith("_")]
    with Pool(8) as p:
        for m in p.imap(one, [(dump, os.path.join(d, f), os.path.join(out, f)) for f in fs]):
            if m:
                print(m)
