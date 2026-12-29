"""Desktop GLSL as emitted by Unity's HLSLcc (150..430) -> GLSL ES 3.10.
usage: glsl_es.py SRCDIR GLSLC [jobs]   converts every *.glsl there and compiles each stage with glslc"""
import re, sys, os

STAGE = re.compile(r"#ifdef (VERTEX|FRAGMENT|GEOMETRY|HULL|DOMAIN)\n(.*?)\n#endif\n(?=\s*(?:#ifdef (?:VERTEX|FRAGMENT|GEOMETRY|HULL|DOMAIN)\n|\Z))", re.S)
DROP = ("GL_ARB_explicit_attrib_location", "GL_ARB_shader_bit_encoding", "GL_ARB_shading_language_420pack", "GL_ARB_shader_storage_buffer_object",
        "GL_ARB_derivative_control", "GL_ARB_explicit_uniform_location", "GL_ARB_shader_image_load_store", "GL_ARB_gpu_shader5", "GL_ARB_texture_gather")
SAMPLERS = ["sampler3D", "samplerCubeShadow", "sampler2DShadow", "sampler2DArray", "sampler2DArrayShadow", "sampler2DMS",
            "sampler2D", "samplerCube", "isampler2D", "usampler2D", "isampler3D", "usampler3D", "isampler2DArray", "usampler2DArray", "image2D"]
PREC = "precision highp float;\nprecision highp int;\n" + "".join(f"precision highp {s};\n" for s in SAMPLERS)


# libunity.so (GlslGpuProgramGLES::Create) looks for "#define UNITY_SUPPORTS_UNIFORM_LOCATION 1" at the top of each stage and gives up at
# the first line that does not start with '#' or white space. Found: texture unit = uniform location, which is what the parameter blobs
# expect. Not found: units are counted in active-uniform order and textures land on the wrong samplers. So nothing but
# preprocessor lines may come before Unity's header: precision statements go after it.
HEADER_END = "#define UNITY_BINDING(x) layout(std140)\n#endif\n"
ES31 = re.compile(r"std430|\bu?i?image[23]D|bitfield|bitCount|findMSB|findLSB|textureGather|sampler2DMS|GEOMETRY")


def version(src):
    return 310 if ES31.search(src) else 300


def stage(src, name, ver):
    src = re.sub(r"#version \d+[^\n]*\n", "", src, count=1)
    for d in DROP:
        src = re.sub(r"#ifdef %s\n(?:#extension %s[^\n]*\n)#endif\n" % (d, d), "", src)
        src = re.sub(r"#extension %s\b[^\n]*\n" % d, "", src)
    src = re.sub(r"\bnoperspective\s+", "", src)
    src = re.sub(r"\bprecise\b[ \t]*", "", src)     # ES 3.2 only; an optimization barrier, not needed for validity
    if name == "GEOMETRY":
        src = "#extension GL_EXT_geometry_shader : require\n" + src
    if name == "FRAGMENT":
        src = re.sub(r"\bdFd([xy])(?:Fine|Coarse)\b", r"dFd\1", src)
    ext = "".join(dict.fromkeys(re.findall(r"#extension[^\n]*\n", src)))
    src = re.sub(r"#extension[^\n]*\n", "", src)
    prec = PREC if ver == 310 else PREC.replace("precision highp sampler2DMS;\n", "").replace("precision highp image2D;\n", "")
    i = src.find(HEADER_END)
    i = i + len(HEADER_END) if i >= 0 else 0
    return f"#version {ver} es\n" + ext + src[:i] + prec + src[i:]


def explicit_units(src):
    """what the engine's scan answers for one converted stage"""
    for l in src.split("\n"):
        if l.startswith("#define UNITY_SUPPORTS_UNIFORM_LOCATION 1"):
            return True
        if l and l[0] not in "# \t\r":
            return False
    return False


def convert(src):
    ver = version(src)
    out = STAGE.sub(lambda m: f"#ifdef {m[1]}\n{stage(m[2], m[1], ver)}\n#endif\n", src)
    assert out.count(f"#version {ver} es") == src.count("#version"), "stage split"
    dbg = os.environ.get("GLSL_DEBUG")          # "needle=>code": programs using needle run code before the fragment's last return
    if dbg and dbg.split("=>")[0] in out and "    return;" in out:
        i = out.rindex("    return;"); out = out[:i] + dbg.split("=>", 1)[1] + "\n" + out[i:]
    return out


def check(a):
    import subprocess
    path, glslc = a
    errs = []
    for m in STAGE.finditer(convert(open(path, encoding="latin1").read())):
        st = {"VERTEX": "vertex", "FRAGMENT": "fragment", "GEOMETRY": "geometry", "HULL": "tesscontrol", "DOMAIN": "tesseval"}[m[1]]
        r = subprocess.run([glslc, "-fshader-stage=" + st, "--target-env=opengl", "-fauto-map-locations", "-fauto-bind-uniforms", "-D" + m[1], "-O0", "-o", "-", "-"],
                           input=m[2].replace("#version 300 es", "#version 310 es").encode("latin1"), capture_output=True)
        if r.returncode:
            errs.append((os.path.basename(path), m[1], r.stderr.decode(errors="replace")))
    return errs


if __name__ == "__main__":
    import glob, collections
    from multiprocessing import Pool
    fs = sorted(glob.glob(sys.argv[1] + "/*.glsl"))
    with Pool(int(sys.argv[3]) if len(sys.argv) > 3 else 16) as p:
        R = [e for r in p.imap_unordered(check, [(f, sys.argv[2]) for f in fs], 8) for e in r]
    print("programs", len(fs), "failing stages", len(R), "failing programs", len({e[0] for e in R}))
    c = collections.Counter(); ex = {}
    for f, s, t in R:
        for l in t.splitlines()[:1]:
            k = re.sub(r"^.*?error: ", s + " ", l); k = re.sub(r"u_xlat\w+", "u_xlat", k); c[k] += 1; ex.setdefault(k, f)
    for k, n in c.most_common(25):
        print(n, ex[k], k[:200])
