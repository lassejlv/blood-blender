#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Compiles and runs tests/ref/$1.cpp against the Cycles kernel in ~/blender-src (tag v5.3.1).
# Needs clang and libtbb-dev.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
src=${BLENDER_SRC:-$HOME/blender-src}/intern
out=$(mktemp -d)
clang++ -std=c++20 -O2 -msse4.2 -mavx2 -mfma -mf16c -mlzcnt -mbmi -mbmi2 \
  -ffp-contract=on -fno-math-errno -fno-trapping-math -fno-signed-zeros -freciprocal-math \
  -w -DWITH_KERNEL_AVX2 -I "$src/cycles" -I "$src/atomic" "$here/$1.cpp" -o "$out/ref"
mkdir -p "$here/../data"
SHADE_DATA="$here/../data" "$out/ref"
rm -r "$out"
