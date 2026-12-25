# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes data/utility.bin: EEVEE's utility texture, 64x64 RGBA half floats in 20 layers.

    python3 pkg/eevee/tools/luts.py ~/blender-src

The numbers are Blender 5.3.1's (draw/engines/eevee/eevee_lut.cc); the layers are laid out as
UtilityTexture does in eevee_pipeline.hh.
"""
import re
import struct
import sys
from pathlib import Path

N = 64
source = (Path(sys.argv[1]) / "source/blender/draw/engines/eevee/eevee_lut.cc").read_text()


def table(name, count):
    start = source.index(" = {", source.index(f"const float {name}[")) + 3
    body = source[start:source.index("};", start)]
    body = re.sub(r"/\*.*?\*/|//[^\n]*", "", body, flags=re.S)
    values = [float(v) for v in re.findall(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", body)]
    assert len(values) == count, (name, len(values), count)
    return values


noise = table("blue_noise", N * N * 4)
burley = table("burley_sss_profile", N)
walk = table("random_walk_sss_profile", N)
disk = table("ltc_disk_integral", N * N)
ltc = table("ltc_mat_ggx", N * N * 4)
brdf = table("brdf_ggx", N * N * 3)
bsdf = table("bsdf_ggx", 16 * N * N * 3)
btdf = table("btdf_ggx", 16 * N * N)

out = list(noise)
for i in range(N * N):
    out += [burley[i % N], walk[i % N], 0.0, disk[i]]
out += ltc
for i in range(N * N):
    out += brdf[3 * i:3 * i + 3] + [0.0]
for i in range(16 * N * N):
    out += bsdf[3 * i:3 * i + 3] + [btdf[i]]
assert len(out) == 20 * N * N * 4
target = Path(__file__).parent.parent / "data/utility.bin"
target.write_bytes(struct.pack(f"<{len(out)}e", *out))
print(target, target.stat().st_size)
