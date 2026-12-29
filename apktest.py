"""Round trip: rebuilt bundles must unpack to the same content except the target field. usage: apktest.py GAME_DATA_DIR WORKDIR"""
import sys, os, glob, tempfile
from make_apk import rebundle, unpack, zero_crc, retarget

if __name__ == "__main__":
    G, W = sys.argv[1:3]
    t = tempfile.mkdtemp(dir=W); bad = 0
    bs = glob.glob(G + "/StreamingAssets/aa/*/*.bundle"); print(len(bs), sum(map(os.path.getsize, bs)) >> 20, "MB")
    for i, b in enumerate(bs):
        a, c = f"{t}/{i}a", f"{t}/{i}c"; os.mkdir(a); os.mkdir(c)
        open(t + "/r.bundle", "wb").write(rebundle(b, t)); unpack(b, a); unpack(t + "/r.bundle", c)
        for n in os.listdir(a):
            if n != "_blocks.bin":
                x, y = open(a + "/" + n, "rb").read(), open(c + "/" + n, "rb").read()
                bad += y != (x if n.endswith((".resS", ".resource")) else retarget(x))
    print("mismatches", bad)
    zero_crc(open(G + "/StreamingAssets/aa/catalog.json", encoding="utf-8").read())
