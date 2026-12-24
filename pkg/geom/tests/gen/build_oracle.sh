#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Builds ~/oracle/libbli.a from the unmodified Blender 5.3.1 source with the release
# binary's own flags, so tests can get numbers from functions Python cannot reach.
#   build_oracle.sh                 the library
#   build_oracle.sh prog.cc -o prog a program against it
set -euo pipefail
S="${BLENDER_SRC:-$HOME/blender-src}"; O="${ORACLE:-$HOME/oracle}"
FLAGS=(-std=c++20 -O3 -DNDEBUG -DWITH_TBB -march=x86-64-v2 -pipe -fPIC -funsigned-char -fno-strict-aliasing -ffp-contract=off -w
  -I"$S/source/blender/blenlib" -I"$S/intern/guardedalloc" -I"$S/intern/atomic" -I"$S/intern/profile" -I"$S/intern/eigen"
  -I"$S/source/blender/makesdna" -I"$S/intern/mikktspace" -I"$S/extern/xxhash" -I"$S/intern/clog" -I"$S/extern/bullet2/src"
  -I"$S/extern/fast_float" -I"$S/extern/wcwidth" -isystem /usr/include/eigen3)
if [ $# -gt 0 ]; then
  exec g++ "${FLAGS[@]}" "$@" "$O/libbli.a" -ltbb -lfmt -lzstd -lz -lpthread -ldl
fi
mkdir -p "$O/obj"; cd "$O/obj"
one() { local f=$1 o; o=$(echo "${f#$S/}" | tr / _).o; shift; [ -s "$o" ] || g++ "$@" -c "$f" -o "$o" 2>"$o.log" || { echo "skip $f"; rm -f "$o"; }; }
export -f one; export S
printf '%s\0' "$S"/source/blender/blenlib/intern/*.cc "$S"/intern/guardedalloc/intern/*.cc "$S"/intern/eigen/intern/*.cc \
  "$S"/intern/clog/*.cc "$S"/extern/bullet2/src/LinearMath/*.cpp "$S"/extern/wcwidth/*.c "$S"/extern/xxhash/*.c |
  xargs -0 -P "$(nproc)" -I{} bash -c 'one "$@"' _ {} "${FLAGS[@]}"
rm -f "$O/libbli.a"; ar rcs "$O/libbli.a" ./*.o; ls -la "$O/libbli.a"
