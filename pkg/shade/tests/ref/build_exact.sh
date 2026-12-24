#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# As build_ref.sh, for the SSE4.2 kernel, which Cycles runs on processors without AVX2: there is no
# fused multiply-add, and without the reciprocal flag every operation rounds as written. Sharp lobes
# multiply a rounding error by up to 1e7, so only against this build can a small tolerance show that
# the port does the same steps.
#
# fresnel_dielectric leaves the refracted cosine unset on total internal reflection, and Huang's hair
# goes on to use it: setting such variables to 0 makes the tables repeatable.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
src=${BLENDER_SRC:-$HOME/blender-src}/intern
out=$(mktemp -d)
clang++ -std=c++20 -O2 -msse4.2 -ffp-contract=off -ftrivial-auto-var-init=zero \
  -w -DWITH_KERNEL_SSE42 -I "$src/cycles" -I "$src/atomic" "$here/$1.cpp" -o "$out/ref"
mkdir -p "$here/../data"
SHADE_DATA="${SHADE_DATA:-$here/../data}" "$out/ref"
rm -r "$out"
