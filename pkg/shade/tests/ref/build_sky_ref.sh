#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Runs ref_sky.cpp with the sky library and the SkyTextureNode functions of ~/blender-src (tag
# v5.3.1). `build_sky_ref.sh` writes the tables, `build_sky_ref.sh bench` prints nanoseconds.
# The sky library gets the flags Blender builds it with, the rest those of the AVX2 kernel.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
src=${BLENDER_SRC:-$HOME/blender-src}/intern
out=$(mktemp -d)
node=$src/cycles/scene/shader_nodes.cpp
{
  sed -n '/^static float2 sky_spherical_coordinates/,/^NODE_DEFINE(SkyTextureNode)/p' "$node" | sed '$d'
  sed -n '/^void SkyTextureNode::simplify_settings/,/^}/p' "$node"
} >"$out/sky_node.h"
for f in sky_hosek sky_single_scattering sky_multiple_scattering; do
  clang++ -std=c++20 -O2 -march=x86-64-v2 -ffp-contract=off -I "$src/sky/include" -c "$src/sky/source/$f.cpp" -o "$out/$f.o"
done
clang++ -std=c++20 -O2 -msse4.2 -mavx2 -mfma -mf16c -mlzcnt -mbmi -mbmi2 \
  -ffp-contract=on -fno-math-errno -fno-trapping-math -fno-signed-zeros -freciprocal-math \
  -w -DWITH_KERNEL_AVX2 -I "$out" -I "$src/cycles" -I "$src/atomic" -I "$src/sky/include" "$here/ref_sky.cpp" "$out"/*.o -o "$out/ref"
mkdir -p "$here/../data"
SHADE_DATA="$here/../data" "$out/ref" "$@"
rm -r "$out"
