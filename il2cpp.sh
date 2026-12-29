#!/bin/sh
# il2cpp.sh UNITY_EDITOR_DIR GAME_DATA_DIR WORKDIR   (Git Bash) the game's managed DLLs -> WORKDIR/lib/libil2cpp.so (Android arm64),
# WORKDIR/il2data (its metadata) and WORKDIR/imports.txt (what nx-unity has to provide).
# The generated C++ and the results derive from the game and from Unity: private use only.
set -e
E=$1; G=$2/Managed; W=$3; J=${JOBS:-8}
A=$E/Data/PlaybackEngines/AndroidPlayer; AOT=$E/Data/MonoBleedingEdge/lib/mono/unityaot-linux; V=$A/Variations/il2cpp
X=$E/Data/il2cpp/build/deploy/il2cpp.exe; BIN=$A/NDK/toolchains/llvm/prebuilt/windows-x86_64/bin
[ -d "$G" ] && [ -x "$X" ] && [ -d "$V" ] || { echo "need the editor with Android support and a game folder with Managed/"; exit 1; }
mkdir -p "$W/managed" "$W/cpp" "$W/il2data" "$W/sym" "$W/lib" "$W/cache"
cp "$G"/*.dll "$W/managed/"
for f in "$AOT"/*.dll "$AOT"/Facades/*.dll; do if [ -e "$W/managed/$(basename "$f")" ]; then cp "$f" "$W/managed/"; fi; done   # class library made for IL2CPP
cp "$V"/Managed/*.dll "$W/managed/"                                                                                          # the engine's Android modules
P="--platform=Android --architecture=ARM64 --dotnetprofile=unityaot-linux --jobs=$J"
echo "converting to C++"
"$X" --convert-to-cpp $P --directory="$W/managed" --generatedcppdir="$W/cpp" --data-folder="$W/il2data" --symbols-folder="$W/sym" \
  --emit-null-checks --enable-array-bounds-check --generics-option=EnableFullSharing --extra-types-file="$E/Data/il2cpp/il2cpp_default_extra_types.txt" > "$W/convert.log" 2>&1
echo "compiling (several minutes)"
"$X" --compile-cpp $P --configuration=Release --generatedcppdir="$W/cpp" --outputpath="$W/lib/libil2cpp.so" --cachedirectory="$W/cache" \
  --tool-chain-path="$A/NDK" --baselib-directory="$V/Release/StaticLibs/arm64-v8a" --incremental-g-c-time-slice=3 > "$W/compile.log" 2>&1
U=$V/Release/Libs/arm64-v8a/libunity.so
"$BIN/llvm-strip.exe" --strip-unneeded -o "$W/lib/libil2cpp.stripped.so" "$W/lib/libil2cpp.so"
"$BIN/llvm-nm.exe" -D --undefined-only "$U" "$W/lib/libil2cpp.so" | tr -d '\r' | awk 'NF>1 && $1 ~ /^[UwWvV]$/{print $NF}' | sed 's/@.*//' | sort -u > "$W/imports.txt"
ls -la "$W/lib"; echo "$(wc -l < "$W/imports.txt") imports"
