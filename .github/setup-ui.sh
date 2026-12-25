#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# What Blood's window and GPU packages need on Ubuntu 24.04. Without the headers their C parts
# compile to stubs, and the link of a program with a window fails. Afterwards: BLOOD_CC=clang-19.
# Downloads stay in ~/.cache/blood-blender-ui, which the workflows keep.
set -euo pipefail

kept="$HOME/.cache/blood-blender-ui"
mkdir -p "$kept/debs/partial"

# Installing sometimes hangs on GitHub's machines, so it gets four minutes and a second try.
apt() {
  local run=(sudo env DEBIAN_FRONTEND=noninteractive timeout -k 10 240 apt-get -qq -o DPkg::Lock::Timeout=60
    -o Acquire::Retries=3 -o Acquire::http::Timeout=20 -o "Dir::Cache::archives=$kept/debs")
  "${run[@]}" "$@" >/dev/null && return
  echo "apt-get $1 did not finish, trying once more"
  sudo timeout -k 10 60 dpkg --configure -a || true
  "${run[@]}" "$@" >/dev/null
}
apt update
apt install -y clang-19 lld-19 lld g++ libwayland-dev \
  libxkbcommon-dev libxcb1-dev libxcb-randr0-dev libxcb-imdkit-dev libxcb-cursor-dev libdbus-1-dev \
  libfreetype-dev libharfbuzz-dev libfontconfig-dev unzip mesa-vulkan-drivers vulkan-tools xvfb openbox \
  xdotool xclip wmctrl imagemagick fonts-dejavu-core
sudo chown -R "$(id -u):$(id -g)" "$kept"

# The version that Blood 0.0.22 is built against.
wgpu="$kept/wgpu-29.0.1.1.zip"
[ -f "$wgpu" ] || { curl -fsSL --retry 3 --connect-timeout 20 --max-time 120 -o "$wgpu.part" \
  https://github.com/gfx-rs/wgpu-native/releases/download/v29.0.1.1/wgpu-linux-x86_64-release.zip && mv "$wgpu.part" "$wgpu"; }
echo "95a4d90c071005a98d03eab348beaa6b07e16eb00d1dcdb9f8348f75eb97ec5a  $wgpu" | sha256sum -c --quiet
dir=$(mktemp -d)
unzip -q "$wgpu" -d "$dir"
sudo install -d /usr/local/include/webgpu
sudo install -m 644 "$dir"/include/webgpu/*.h /usr/local/include/webgpu/
sudo install -m 755 "$dir/lib/libwgpu_native.so" /usr/local/lib/
sudo ldconfig
