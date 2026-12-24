#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# What Blood's window and GPU packages need on Ubuntu 24.04. Without the headers their C parts
# compile to stubs, and the link of a program with a window fails. Afterwards: BLOOD_CC=clang-19.
set -euo pipefail

sudo apt-get update -qq
sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq clang-19 lld-19 lld g++ libwayland-dev \
  libxkbcommon-dev libxcb1-dev libxcb-randr0-dev libxcb-imdkit-dev libxcb-cursor-dev libdbus-1-dev \
  libfreetype-dev libharfbuzz-dev libfontconfig-dev unzip mesa-vulkan-drivers vulkan-tools xvfb openbox \
  xdotool xclip wmctrl imagemagick fonts-dejavu-core >/dev/null

# The version that Blood 0.0.22 is built against.
dir=$(mktemp -d)
curl -fsSL --retry 3 -o "$dir/wgpu.zip" \
  https://github.com/gfx-rs/wgpu-native/releases/download/v29.0.1.1/wgpu-linux-x86_64-release.zip
echo "95a4d90c071005a98d03eab348beaa6b07e16eb00d1dcdb9f8348f75eb97ec5a  $dir/wgpu.zip" | sha256sum -c --quiet
unzip -q "$dir/wgpu.zip" -d "$dir/wgpu"
sudo install -d /usr/local/include/webgpu
sudo install -m 644 "$dir"/wgpu/include/webgpu/*.h /usr/local/include/webgpu/
sudo install -m 755 "$dir/wgpu/lib/libwgpu_native.so" /usr/local/lib/
sudo ldconfig
