# unity-gles-convert - desktop Unity builds to Android arm64 / OpenGL ES 3.1

Turns the data of a **desktop Linux** Unity build (desktop OpenGL shaders) into data that Unity's **Android** engine can load with OpenGL ES 3.1.
Written for Unity 2022.3, serialized file format 22, without type trees.

Made for [nx-unity](https://github.com/dxmxlxtxxn/nx-unity), which runs the result on a Nintendo Switch. Example: [nunholy-switch](https://github.com/dxmxlxtxxn/nunholy-switch).

Contains no game files. Use it on your own copy only, and do not redistribute the result.

| File | Purpose |
|---|---|
| `unityfs.py`, `lz4d.c` | Unpack `data.unity3d` and AssetBundles |
| `serfile.py`, `typetree.py` | Read and rewrite serialized objects, using a type-tree dump in AssetRipper's TypeTreeDumps format (`structs.dump`, not included) |
| `shaderblob.py`, `glsl_es.py`, `convert_shaders.py` | Rewrite HLSLcc's desktop GLSL as GLSL ES 3.10 |
| `il2cpp.sh` | The game's managed DLLs to an arm64 `libil2cpp.so`, with the Unity editor's own IL2CPP |
| `make_apk.py`, `apktest.py` | Pack engine, scripts and data as an application, and check the round trip |
| `shaderinfo.py`, `shaderlist.py`, `texinfo.py` | Inspection |

## Usage

Needs Windows with Git Bash, Python 3, and the Unity editor of the **same version** as the game, installed with Android support (SDK, NDK, JDK).
The game must be a Mono build (it has a `Managed` folder). `GAME` is its `*_Data` folder and `WORK` an empty folder.

    sh il2cpp.sh EDITOR GAME WORK
    python unityfs.py GAME/data.unity3d WORK/data
    python convert_shaders.py WORK/shaders/structs.dump WORK/data WORK/data_es
    python make_apk.py EDITOR GAME WORK

`EDITOR` is the folder that contains `Data`. Put the type-tree dump of your Unity version in `WORK/shaders/structs.dump` first.
The result is `WORK/nunholy-probe.apk` (the name and package are fixed in `make_apk.py`). Its base is also what nx-unity reads as `base.apk`.

One lesson worth sharing: Unity's GLES back end looks for `#define UNITY_SUPPORTS_UNIFORM_LOCATION 1` at the start of every stage and stops at the first
line that is neither a directive nor blank. A `precision` line placed before it silently shifts every texture slot.

In the game it was written for, 1,567 of 1,568 distinct programs compile; the missing one uses `GL_AMD_vertex_shader_layer`.

MIT license. Not affiliated with Unity Technologies.
