#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Gets what scripts need and the program does not contain: a CPython that can be moved to any
# folder, NumPy, and the Python files of Blender 5.3.1. The program looks for the folder beside
# itself first, then at the place this writes to by default.
#
#   pkg/python/fetch.sh [DIR] [linux|macos]
set -euo pipefail
OS=${2:-$(uname -s | sed 's/Darwin/macos/;s/Linux/linux/')}
case $OS in
  linux) DATA=${XDG_DATA_HOME:-$HOME/.local/share} TRIPLE=x86_64-unknown-linux-gnu WHEEL=manylinux_2_28_x86_64
    SHA=c249d2b96af6912c3910f234b96aa8d20d30e8b0c46d0584fa956d7a77036ea9 ;;
  macos) DATA="$HOME/Library/Application Support" TRIPLE=aarch64-apple-darwin WHEEL=macosx_14_0_arm64
    SHA=b929647e1ebe243bd8b66c731e102b97dd7bdcc08127f03b7b22997ac4667403 ;;
  *) echo "there is no Python for $OS" >&2; exit 2 ;;
esac
DIR=${1:-$DATA/blood-blender/python}
PYTHON=3.13.13 RELEASE=20260602 NUMPY=2.3.4 BLENDER=5.3.1
[ "$(cat "$DIR/version" 2>/dev/null)" != "$PYTHON $NUMPY $BLENDER $OS" ] || { echo "$DIR is up to date"; exit 0; }
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
curl -fsSL -o "$T/python.tar.gz" "https://github.com/astral-sh/python-build-standalone/releases/download/$RELEASE/cpython-$PYTHON%2B$RELEASE-$TRIPLE-install_only_stripped.tar.gz"
echo "$SHA  $T/python.tar.gz" | { sha256sum -c --quiet 2>/dev/null || shasum -a 256 -c --quiet; }
tar -xzf "$T/python.tar.gz" -C "$T"
rm -rf "$T"/python/lib/{tcl*,tk*,itcl*,thread*,libtcl*,libtk*,pkgconfig} "$T"/python/{share,include} "$T"/python/lib/python3.13/{idlelib,tkinter,turtledemo,test,ensurepip,config-3.13-*}
python3 -m pip download -q --no-deps --only-binary :all: --python-version 3.13 --platform "$WHEEL" -d "$T" "numpy==$NUMPY"
python3 -m zipfile -e "$T"/numpy-*.whl "$T/python/lib/python3.13/site-packages"
rm -rf "$T"/python/lib/python3.13/site-packages/{pip,pip-*,numpy/tests,numpy/*/tests}
export GIT_LFS_SKIP_SMUDGE=1
git -c advice.detachedHead=false clone -q --depth 1 --filter=blob:none --sparse --branch "v$BLENDER" https://github.com/blender/blender.git "$T/blender"
git -C "$T/blender" sparse-checkout set --no-cone /scripts /intern/cycles/blender/addon
mv "$T/blender/scripts" "$T/python/scripts"
mv "$T/blender/intern/cycles/blender/addon" "$T/python/scripts/addons_core/cycles"
echo "$PYTHON $NUMPY $BLENDER $OS" > "$T/python/version"
rm -rf "$DIR"
mkdir -p "$(dirname "$DIR")"
mv "$T/python" "$DIR"
echo "$DIR"
