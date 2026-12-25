# SPDX-License-Identifier: GPL-3.0-or-later
"""Radiance files: the ones Blender writes, and hand-made ones that Blender reads."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import formats
import pxf

wide = formats.blocks(150, 9, seed=3) * np.exp2(np.random.default_rng(4).integers(-20, 20, (9, 150, 1)))
wide[2, 5:9] = 0
wide[3, :20, 0] = -0.3
wide[4, 3, 1] = 1e-33
wide[5, :6, 0] = (np.inf, np.nan, -np.inf, -1e20, 3e38, 1e-40)
wide = wide.astype(np.float32)
narrow = formats.noise(5, 4, seed=5) * 3

written = {}
for name, a in (("wide", wide), ("narrow", narrow)):
    pxf.save("hdr/" + name, a)
    written[name] = formats.render_as(formats.image(a, True), name + ".hdr", file_format="HDR", color_mode="RGB")
    formats.put("hdr/" + name + ".hdr", written[name])

p = formats.Pack(".hdr")
for name in written:
    p.add(name, written[name])
body = written["wide"].split(b"+X 150\n", 1)[1]
head = b"#?%s\n%sFORMAT=32-bit_rle_rgbe\n%s\n%s\n"
p.add("rgbe_magic", head % (b"RGBE", b"", b"", b"-Y 9 +X 150") + body)
p.add("comments", head % (b"RADIANCE", b"# made by hand\nEXPOSURE= 2.5\n", b"GAMMA=1.0\n", b"-Y 9 +X 150") + body)
p.add("dos_lines", (head % (b"RADIANCE", b"", b"", b"-Y 9 +X 150")).replace(b"\n", b"\r\n") + body)
for i, way in enumerate((b"-Y 9 -X 150", b"+Y 9 -X 150", b"+Y 9 +X 150", b"+X 9 -Y 150", b"+X 9 +Y 150", b"-X 9 +Y 150", b"-X 9 -Y 150")):
    p.add("orientation_%d" % (i + 2), head % (b"RADIANCE", b"", b"", way) + body)
flat = np.random.default_rng(6).integers(0, 256, (6, 12, 4), np.uint8)
flat[..., 0] |= 128
flat[1, :, 3] = 0
p.add("flat", head % (b"RADIANCE", b"", b"", b"-Y 6 +X 12") + flat.tobytes())
every = np.zeros((2, 256, 4), np.uint8)
every[..., 0], every[..., 1], every[..., 2], every[..., 3] = 255, 128, np.arange(256), np.arange(256)
p.add("every_exponent", head % (b"RADIANCE", b"", b"", b"-Y 2 +X 256") + every.tobytes())
p.add("long_comment", head % (b"RADIANCE", b"#" + b"x" * 300 + b"\n", b"", b"-Y 9 +X 150") + body)
p.add("no_format", b"#?RADIANCE\n\n-Y 9 +X 150\n" + body)
p.add("xyze", (head % (b"RADIANCE", b"", b"", b"-Y 9 +X 150")).replace(b"rgbe", b"xyze") + body)
p.add("cut_short", (head % (b"RADIANCE", b"", b"", b"-Y 9 +X 150") + body)[:-40])
p.add("wrong_width", head % (b"RADIANCE", b"", b"", b"-Y 9 +X 149") + body)
p.add("no_size", head % (b"RADIANCE", b"", b"", b"Y 9 X 150") + body)
p.save("hdr/cases.pack")
