#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Blender 5.3.1 imbuf/intern/{scaling,rotate,transform,filter}.cc, one thread.
# Requires g++, Eigen 3 headers (libeigen3-dev), and Blender's source and release.
set -eu
src=${BLENDER_SRC:-$HOME/blender-src}
b=$src/source/blender
here=$(cd "$(dirname "$0")" && pwd)
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
fixtures="$here/../../fixtures/imbuf"
# Only the fixed-size matrix operations through invert<float,3> are needed.
head -n 216 "$b/blenlib/intern/math_matrix.cc" > "$out/matrix.cc"
echo '}}' >> "$out/matrix.cc"
g++ -std=c++20 -O2 -DNDEBUG -march=x86-64-v2 -ffp-contract=off -funsigned-char \
    -fno-strict-aliasing -ffunction-sections -fdata-sections -Wl,--gc-sections \
    -I"${EIGEN_INCLUDE:-/usr/include/eigen3}" -I"$src/extern/fmtlib/include" \
    -I"$src"/intern/{guardedalloc,atomic,clog,profile} \
    -I"$b"/{blenlib,makesdna,makesrna,blenkernel,imbuf,imbuf/intern,imbuf/opencolorio,blenloader,gpu,imbuf/movie} \
    "$here/operations.cpp" "$out/matrix.cc" \
    "$b"/imbuf/intern/{scaling,rotate,transform,filter,allocimbuf}.cc \
    "$b"/blenlib/intern/{math_interp,math_vector_inline,implicit_sharing,rct,BLI_assert}.cc \
    "$src"/intern/guardedalloc/intern/{mallocn,mallocn_guarded_impl,mallocn_lockfree_impl,memory_usage,leak_detector}.cc \
    -o "$out/oracle"
if [ "${1:-}" = bench ]; then
    "$out/oracle" bench
else
    "$out/oracle" > "$out/operations.txt"
    cp "$out/operations.txt" "$fixtures/"
    "${BLENDER:-$HOME/blender}/blender" -b --factory-startup --python-exit-code 1 -P "$here/resize.py"
fi
