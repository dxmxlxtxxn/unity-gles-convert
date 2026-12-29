"""usage: texinfo.py structs.dump DATADIR [file pathid]: Texture2D formats per file, or one texture in full"""
import sys, os, collections
import typetree
from serfile import SerFile
FMT = {1: "Alpha8", 3: "RGB24", 4: "RGBA32", 5: "ARGB32", 7: "RGB565", 9: "R16", 10: "DXT1", 12: "DXT5", 17: "RGBAHalf", 24: "BC6H", 25: "BC7", 26: "BC4", 27: "BC5", 28: "DXT1Crunched", 29: "DXT5Crunched", 63: "R8"}

if __name__ == "__main__":
    T = typetree.load(sys.argv[1], 28); c = collections.Counter(); sz = collections.Counter()
    for f in sorted(os.listdir(sys.argv[2])):
        if f.endswith(".resS") or f.startswith("_"):
            continue
        S = SerFile(open(os.path.join(sys.argv[2], f), "rb").read())
        for o in S.objs:
            if o[4] == 28:
                v, p = typetree.read(T, S.get(o)); k = FMT.get(v["m_TextureFormat"], v["m_TextureFormat"])
                n = v["m_StreamData"]["size"] or len(v.get("data", v.get("image data"))); key = (k, "sRGB" if v["m_ColorSpace"] else "lin", "x4" if v["m_Width"] % 4 == 0 and v["m_Height"] % 4 == 0 else "NOT x4")
                c[key] += 1; sz[key] += n
                if len(sys.argv) > 4 and f == sys.argv[3] and str(o[1]) in sys.argv[4:]:
                    print(o[1], {a: (len(b) if isinstance(b, bytes) and a != "m_Name" else b) for a, b in v.items()})
    for k, n in c.most_common():
        print(n, k, sz[k] >> 20, "MB")
