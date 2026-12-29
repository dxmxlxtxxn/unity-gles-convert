"""usage: shaderlist.py structs.dump DATADIR [name regex]: list shaders; with a regex, passes and render state too"""
import sys, os, re
import typetree
from serfile import SerFile

if __name__ == "__main__":
    T = typetree.load(sys.argv[1], 48); rx = sys.argv[3] if len(sys.argv) > 3 else None
    for f in sorted(os.listdir(sys.argv[2])):
        if f.endswith(".resS") or f.startswith("_"):
            continue
        S = SerFile(open(os.path.join(sys.argv[2], f), "rb").read())
        for o in S.objs:
            if o[4] != 48:
                continue
            v, _ = typetree.read(T, S.get(o)); P = v["m_ParsedForm"]; n = P["m_Name"].decode()
            if not rx:
                print(f, o[1], n, "subshaders", len(P["m_SubShaders"])); continue
            if not re.search(rx, n):
                continue
            print("##", f, o[1], n, [k.decode() for k in P["m_KeywordNames"]])
            for s in P["m_SubShaders"]:
                print(" sub", s["m_LOD"], s["m_Tags"])
                for q in s["m_Passes"]:
                    st = q["m_State"]; g = lambda x: (x["val"], x["name"].decode())
                    print("  pass", st["m_Name"], "ztest", g(st["zTest"]), "zwrite", g(st["zWrite"]), "stencil ref/read/write", g(st["stencilRef"]), g(st["stencilReadMask"]), g(st["stencilWriteMask"]),
                          "op", {k: g(x) for k, x in st["stencilOp"].items()}, "tags", st["m_Tags"], "progs", len(sum(q["progVertex"]["m_PlayerSubPrograms"], [])))
