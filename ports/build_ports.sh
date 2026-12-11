#!/usr/bin/env bash
# Builds the desktop ports of Sugar Rush with zig (the MPC build uses the SDK's tools/build.py).
#
#   ports/build_ports.sh <path to mpc-plugin-builder-sdk> <CLAP headers repo (github.com/free-audio/clap)> <VST3 C API repo (github.com/steinbergmedia/vst3_c_api)>
#
# Output (in dist/):
#   windows-vst3/Sugar Rush.vst3/Contents/x86_64-win/Sugar Rush.vst3    64-bit Windows VST3 (a standard .vst3 bundle folder)
#   linux-clap/Sugar Rush.clap                                    64-bit Linux CLAP (glibc 2.28+)
#
# zig: the SDK installs it on first build (.sdk-tools/zigenv); or set ZIG="zig" to use your own.
set -euo pipefail
SDK="$(cd "${1:?SDK path}" && pwd)"
CLAP="$(cd "${2:?CLAP repo path}" && pwd)"
VST3="$(cd "${3:?VST3 C API repo path}" && pwd)"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
ZIG="${ZIG:-$SDK/.sdk-tools/zigenv/bin/python -m ziglang}"
OUT="$HERE/dist"
COMMON=(-std=c++17 -shared -O2 -fvisibility=hidden -fvisibility-inlines-hidden -ffunction-sections -fdata-sections
        -Wall -Wextra -I"$SDK/framework" -I"$HERE/src")

BUNDLE="$OUT/windows-vst3/Sugar Rush.vst3"
mkdir -p "$BUNDLE/Contents/x86_64-win" "$OUT/linux-clap"

echo "[windows] VST3 (x86_64)"
$ZIG c++ -target x86_64-windows-gnu "${COMMON[@]}" -I"$VST3" -I"$HERE/ports/vst3" "$HERE/ports/vst3/sugar-rush_vst3.cpp" -Wl,--gc-sections -s \
    -o "$BUNDLE/Contents/x86_64-win/Sugar Rush.vst3"
rm -f "$BUNDLE/Contents/x86_64-win/"*.lib "$BUNDLE/Contents/x86_64-win/"*.pdb

echo "[linux] CLAP (x86_64, glibc 2.28)"
$ZIG c++ -target x86_64-linux-gnu.2.28 -fPIC "${COMMON[@]}" -I"$CLAP/include" -I"$HERE/ports/clap" "$HERE/ports/clap/sugar-rush_clap.cpp" \
    -Wl,--gc-sections -Wl,--version-script="$HERE/ports/clap/exports.map" -s -o "$OUT/linux-clap/Sugar Rush.clap"

echo "done: $OUT"
