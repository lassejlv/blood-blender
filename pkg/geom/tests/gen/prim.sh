#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Writes the fixtures of pkg/geom/prim again: tests/data/prim_*.txt.
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p ../data
bash build_oracle.sh prim_geom.cc -o "${ORACLE:-$HOME/oracle}/prim_geom"
"${ORACLE:-$HOME/oracle}/prim_geom" ../data
