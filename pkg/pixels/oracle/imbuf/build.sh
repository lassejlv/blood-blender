#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Compiles Blender's own image code with the case files beside this script, runs them and writes
# pkg/pixels/fixtures/imbuf. Needs g++, Blender 5.3.1's source and, for its Python with numpy, the
# Blender binary.
#   pkg/pixels/oracle/imbuf/build.sh          writes the fixtures
#   pkg/pixels/oracle/imbuf/build.sh bench    prints the timings of Blender's functions
# BLENDER_SRC and BLENDER name the two folders when they are not in $HOME.
set -eu
src=${BLENDER_SRC:-$HOME/blender-src}
blender=${BLENDER:-$HOME/blender}
here=$(cd "$(dirname "$0")" && pwd)
out=$(mktemp -d)
b=$src/source/blender
# The flags of Blender's release build on Linux: build_files/cmake/platform/platform_unix.cmake.
g++ -std=c++20 -O2 -DNDEBUG -march=x86-64-v2 -ffp-contract=off -funsigned-char -fno-strict-aliasing \
    -fno-builtin-sinf -fno-builtin-cosf -fno-builtin-atan2f \
    -I"$b/blenlib" -I"$src/intern/guardedalloc" -I"$src/intern/atomic" -I"$src/extern/fmtlib/include" \
    "$here"/*.cc "$b/blenlib/intern/math_interp.cc" -o "$out/oracle"
if [ "${1:-}" = bench ]; then
    "$out/oracle" bench
    rm -r "$out"
    exit
fi
mkdir "$out/data"
"$out/oracle" "$out/data"
"$blender"/5.3/python/bin/python3.13 "$here/pack.py" "$out/data"
rm -r "$out"
