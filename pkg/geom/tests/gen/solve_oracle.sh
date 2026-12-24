#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Builds a program against libbli.a (build_oracle.sh) with the Eigen that Blender 5.3.1 is built
# with, the snapshot of build_files/build_environment/cmake/versions.cmake, not the system's 3.4.
#   solve_oracle.sh solve_small.cc && ./a.out    writes tests/data/solve_*.txt from pkg/geom
set -euo pipefail
V=8a1083e9bf41b91fdea6546681f806154efdc25a; E="${EIGEN_SRC:-$HOME/eigen-src}"
S="${BLENDER_SRC:-$HOME/blender-src}"; HERE="$(cd "$(dirname "$0")" && pwd)"
if [ ! -d "$E/Eigen" ]; then
  T=$(mktemp); curl -fsSL -o "$T" "https://gitlab.com/libeigen/eigen/-/archive/$V/eigen-$V.tar.gz"
  echo "cc28a84fdec496c6777596350ea805519bf10f717d21044ae6ba3dd562183a26  $T" | sha256sum -c
  mkdir -p "$E"; tar xzf "$T" -C "$E" --strip-components=1; rm "$T"
fi
exec bash "$HERE/build_oracle.sh" -I"$E" -I"$HERE" "$@" "$S"/intern/eigen/intern/{linear_solver,eigenvalues,svd,matrix}.cc
