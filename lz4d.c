/* LZ4 block decompressor (raw block), exported for unityfs.py */
#include <string.h>
__declspec(dllexport) long lz4d(const unsigned char *s, long n, unsigned char *d, long cap) {
    const unsigned char *e = s + n; long o = 0;
    while (s < e) {
        unsigned t = *s++; long l = t >> 4;
        if (l == 15) { unsigned b; do { if (s >= e) return -1; b = *s++; l += b; } while (b == 255); }
        if (l > e - s || o + l > cap) return -1;
        memcpy(d + o, s, l); s += l; o += l;
        if (s >= e) break;
        if (e - s < 2) return -1;
        long off = s[0] | s[1] << 8; s += 2; l = (t & 15) + 4;
        if ((t & 15) == 15) { unsigned b; do { if (s >= e) return -1; b = *s++; l += b; } while (b == 255); }
        if (!off || off > o || o + l > cap) return -1;
        while (l--) { d[o] = d[o - off]; o++; }
    }
    return o;
}
