"""Assemble a test APK: Android ARM64 Unity engine + IL2CPP build + the user's own Linux game data.
usage: make_apk.py UNITY_EDITOR_DIR GAME_DATA_DIR WORKDIR      (WORKDIR/data: unityfs.py output,
WORKDIR/lib/libil2cpp.so and WORKDIR/il2data: il2cpp.exe output). The APK holds game files: private use only."""
import sys, os, re, json, struct, base64, shutil, subprocess, zipfile, tempfile
from unityfs import unpack
from convert_shaders import convert_file

ANDROID = 13


def target_offset(b):
    assert struct.unpack_from(">I", b, 8)[0] >= 22 and b[16] == 0, "unexpected SerializedFile"
    return b.index(b"\0", 48) + 1


def retarget(b):
    b = bytearray(b); o = target_offset(b)
    assert struct.unpack_from("<i", b, o)[0] in (24, ANDROID)
    struct.pack_into("<i", b, o, ANDROID)
    return bytes(b)


def rebundle(path, tmp, dump=None):
    """AssetBundle -> same bundle, uncompressed, retargeted; with a type tree dump, shaders converted too."""
    d = tempfile.mkdtemp(dir=tmp)
    unpack(path, d)
    nodes, data = [], b""
    for n in sorted(os.listdir(d)):
        if n == "_blocks.bin":
            continue
        b = open(os.path.join(d, n), "rb").read()
        ser = not n.endswith((".resS", ".resource"))
        if ser and dump:
            b, msg = convert_file(b, dump)
            if msg:
                print("BUNDLE", os.path.basename(path), msg)
        nodes.append((len(data), len(b), 4 if ser else 0, n)); data += retarget(b) if ser else b
        data += b"\0" * (-len(data) % 16)
    info = bytes(16) + struct.pack(">I", 1) + struct.pack(">IIH", len(data), len(data), 0) + struct.pack(">I", len(nodes))
    for o, s, f, n in nodes:
        info += struct.pack(">QQI", o, s, f) + n.encode() + b"\0"
    head = b"UnityFS\0" + struct.pack(">I", 8) + b"5.x.x\0" + b"2022.3.56f1\0"
    pre = len(head) + 20; pre += -pre % 16
    body = pre + len(info); pad = -body % 16
    fl = 0x40 | 0x200
    out = head + struct.pack(">QIII", body + pad + len(data), len(info), len(info), fl)
    return out + bytes(pre - len(out)) + info + bytes(pad) + data


def zero_crc(cat):
    j = json.loads(cat)
    b = base64.b64decode(j["m_ExtraDataString"])
    n = [0]

    def rep(m):
        n[0] += 1
        t = m.group(0); k = t.index(":".encode("utf-16-le")) + 2
        return t[:k] + "0".encode("utf-16-le") + " ".encode("utf-16-le") * ((len(t) - k) // 2 - 1)
    pat = re.escape('"m_Crc":'.encode("utf-16-le")) + rb"(?:[0-9]\x00)+"
    j["m_ExtraDataString"] = base64.b64encode(re.sub(pat, rep, b)).decode()
    print("catalog: CRCs cleared", n[0])
    return json.dumps(j, separators=(",", ":")).encode()


def main(ed, game, work):
    A = os.path.join(ed, "Data/PlaybackEngines/AndroidPlayer"); bt = A + "/SDK/build-tools/34.0.0"
    jar = A + "/SDK/platforms/android-34/android.jar"; ujar = A + "/Variations/il2cpp/Release/Classes/classes.jar"
    java = A + "/OpenJDK/bin/"; s = work + "/apk"
    dump = work + "/shaders/structs.dump"
    os.makedirs(s + "/cls", exist_ok=True); os.makedirs(s + "/dex", exist_ok=True)

    def run(*a):
        r = subprocess.run(a, capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"FAILED {a[0]}\n{r.stdout}\n{r.stderr}")
    open(s + "/AndroidManifest.xml", "w").write('''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="org.nxprobe.nunholy"
 android:versionCode="1" android:versionName="1">
<uses-sdk android:minSdkVersion="26" android:targetSdkVersion="34"/>
<uses-feature android:glEsVersion="0x00030000"/>
<application android:label="Nunholy probe" android:icon="@mipmap/app_icon" android:extractNativeLibs="true" android:debuggable="true">
<activity android:name="com.unity3d.player.UnityPlayerActivity" android:theme="@style/UnityThemeSelector"
 android:exported="true" android:screenOrientation="sensorLandscape" android:launchMode="singleTask" android:hardwareAccelerated="false"
 android:configChanges="mcc|mnc|locale|touchscreen|keyboard|keyboardHidden|navigation|orientation|screenLayout|uiMode|screenSize|smallestScreenSize|fontScale|layoutDirection|density">
<intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter>
<meta-data android:name="unityplayer.UnityActivity" android:value="true"/>
</activity></application></manifest>''')
    res = s + "/res"; shutil.copytree(A + "/Apk/res", res, dirs_exist_ok=True)
    os.makedirs(res + "/values", exist_ok=True)
    if "app_name" not in open(res + "/values/strings.xml").read():
        open(res + "/values/probe.xml", "w").write('<resources><string name="app_name">Nunholy probe</string></resources>')
    run(bt + "/aapt2.exe", "compile", "--dir", res, "-o", s + "/res.zip")
    run(bt + "/aapt2.exe", "link", "-I", jar, "--manifest", s + "/AndroidManifest.xml", "-o", s + "/base.apk", "--auto-add-overlay", s + "/res.zip")
    run(java + "javac.exe", "-source", "8", "-target", "8", "-cp", jar + ";" + ujar, "-d", s + "/cls", A + "/Source/com/unity3d/player/UnityPlayerActivity.java")
    cls = [os.path.join(r, f) for r, _, fs in os.walk(s + "/cls") for f in fs]
    run(java + "java.exe", "-cp", bt + "/lib/d8.jar", "com.android.tools.r8.D8", "--release", "--min-api", "26", "--lib", jar, "--output", s + "/dex", ujar, *cls)
    shutil.copy(s + "/base.apk", s + "/unsigned.apk")
    with zipfile.ZipFile(s + "/unsigned.apk", "a", zipfile.ZIP_STORED, allowZip64=False) as z:
        z.write(s + "/dex/classes.dex", "classes.dex")
        L = "lib/arm64-v8a/"; E = A + "/Variations/il2cpp/Release/Libs/arm64-v8a/"
        il = s + "/libil2cpp.so"
        run(A + "/NDK/toolchains/llvm/prebuilt/windows-x86_64/bin/llvm-strip.exe", "--strip-unneeded", "-o", il, work + "/lib/libil2cpp.so")
        for p in (E + "libunity.so", E + "libmain.so", il):
            z.write(p, L + os.path.basename(p), zipfile.ZIP_DEFLATED, 1)
        D = "assets/bin/Data/"
        for n in sorted(os.listdir(work + "/data")):
            if n == "_blocks.bin":
                continue
            es = work + "/data_es/" + n         # output of convert_shaders.py, when present
            b = open(es if os.path.exists(es) else work + "/data/" + n, "rb").read()
            z.writestr(D + ("Resources/" if n == "unity_builtin_extra" else "") + n, b if n.endswith(".resS") else retarget(b))
        for n in os.listdir(game):
            if n.endswith(".resource") or n in ("RuntimeInitializeOnLoads.json", "ScriptingAssemblies.json"):
                z.write(os.path.join(game, n), D + n)
        z.write(A + "/Data/unity default resources", D + "unity default resources")
        z.writestr(D + "unity_app_guid", "7f0c2f5e-0d8e-4a55-9d0c-2b8f5f1e0a01")
        z.writestr(D + "boot.config", "gfx-enable-gfx-jobs=0\ngfx-enable-native-gfx-jobs=0\nwait-for-native-debugger=0\nhdr-display-enabled=0\n")
        for r, _, fs in os.walk(work + "/il2data"):
            for f in fs:
                p = os.path.join(r, f); z.write(p, D + "Managed/" + os.path.relpath(p, work + "/il2data").replace("\\", "/"))
        sa = os.path.join(game, "StreamingAssets")
        for r, _, fs in os.walk(sa):
            for f in fs:
                p = os.path.join(r, f); k = "assets/" + os.path.relpath(p, sa).replace("\\", "/")
                if f.endswith(".bundle"):
                    z.writestr(k, rebundle(p, s, dump if os.path.exists(dump) else None))
                elif f == "catalog.json":
                    z.writestr(k, zero_crc(open(p, encoding="utf-8").read()))
                else:
                    z.write(p, k)
    run(bt + "/zipalign.exe", "-f", "-p", "4", s + "/unsigned.apk", s + "/aligned.apk")
    ks = s + "/debug.keystore"
    if not os.path.exists(ks):
        run(java + "keytool.exe", "-genkeypair", "-keystore", ks, "-storepass", "android", "-keypass", "android", "-alias", "d", "-keyalg", "RSA", "-validity", "9999", "-dname", "CN=probe")
    run(java + "java.exe", "-jar", bt + "/lib/apksigner.jar", "sign", "--ks", ks, "--ks-pass", "pass:android", "--out", work + "/nunholy-probe.apk", s + "/aligned.apk")
    print("APK", os.path.getsize(work + "/nunholy-probe.apk") >> 20, "MB")


if __name__ == "__main__":
    main(*sys.argv[1:4])
