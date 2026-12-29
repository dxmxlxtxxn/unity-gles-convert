"""usage: shaderinfo.py structs.dump DATADIR : round trip every Shader and summarize platforms / program types"""
import sys, os, collections
import typetree
from serfile import SerFile

if __name__ == "__main__":
    T = typetree.load(sys.argv[1], 48); tot = bad = 0; plats = collections.Counter(); progs = collections.Counter(); size = 0
    for f in sorted(os.listdir(sys.argv[2])):
        if f.endswith(".resS") or f.startswith("_"):
            continue
        S = SerFile(open(os.path.join(sys.argv[2], f), "rb").read()); k = 0
        for o in S.objs:
            if o[4] != 48:
                continue
            b = S.get(o); v, p = typetree.read(T, b); k += 1; tot += 1
            bad += p != len(b) or typetree.write(T, v, bytearray()) != b
            plats[tuple(v["platforms"])] += 1; size += len(v["compressedBlob"])
            for s in v["m_ParsedForm"]["m_SubShaders"]:
                for q in s["m_Passes"]:
                    for a in ("progVertex", "progFragment", "progGeometry", "progHull", "progDomain"):
                        for i, l in enumerate(q[a]["m_PlayerSubPrograms"]):
                            for r in l:
                                progs[a, i, r["m_GpuProgramType"]] += 1
        if k:
            print(f, "shaders", k)
    print("total", tot, "round-trip bad", bad, "platforms", dict(plats), "blob MB", size >> 20)
    for k, n in sorted(progs.items()):
        print(k, n)
    print({k: (x if not isinstance(x, (bytes, list, dict)) else type(x).__name__ + str(len(x))) for k, x in v.items()}); print({k: v[k] for k in ("offsets", "compressedLengths", "decompressedLengths", "stageCounts")})
