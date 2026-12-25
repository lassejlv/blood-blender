#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Gives a GitHub runner swap, and writes ~/limited, which runs a command that may not take all the
# memory, for MINUTES or 30: a runner has 16 GB, the compiler can want more, and a runner without any stops answering.
set -euo pipefail
sudo fallocate -l 16G /swap-blood
sudo chmod 600 /swap-blood
sudo mkswap -q /swap-blood
sudo swapon /swap-blood
# Pages are compressed in memory first, which is much faster than the disk.
echo zstd | sudo tee /sys/module/zswap/parameters/compressor || true
echo Y | sudo tee /sys/module/zswap/parameters/enabled || true
free -m
cat > ~/limited <<'S'
exec sudo systemd-run --quiet --scope -p MemoryHigh=12500M -p MemoryMax=13500M --uid=$(id -u) --gid=$(id -g) \
  env PATH="$PATH" HOME="$HOME" BLOOD_CC="$BLOOD_CC" /usr/bin/time -f '%e s, %M KB at most' timeout -k 30s "${MINUTES:-30}m" "$@"
S
