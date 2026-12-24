# SPDX-License-Identifier: GPL-3.0-or-later
"""Iris files: the ones Blender writes, and raw, packed, 8 and 16-bit ones made by hand."""
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import formats
import pxf

R = np.random.default_rng(21)
a = formats.blocks(300, 5, seed=22)
pxf.save("iris/blocks", a)
im = formats.image(a, False)
p = formats.Pack(".rgb")
for mode in ("BW", "RGB", "RGBA"):
    d = formats.render_as(im, mode + ".rgb", file_format="IRIS", color_mode=mode)
    formats.put("iris/%s.rgb" % mode.lower(), d)
    p.add("blender_" + mode.lower(), d)


def head(packed, size, dim, w, h, n, colours=0, magic=474):
    return struct.pack(">HBBHHHHiii80si", magic, packed, size, dim, w, h, n, 0, 255, 0, b"a name", colours) + bytes(404)


def pack(row, dtype):
    out, i, n = [], 0, len(row)
    while i < n:
        k = min(int(R.integers(1, 128)), n - i)
        if R.random() < 0.5:
            row[i:i + k] = row[i]
            out += [k, row[i]]
        else:
            out += [128 | k, *row[i:i + k]]
        i += k
    return np.array(out + [0], dtype).tobytes()


W, H = 23, 9
for size, dtype in ((1, ">u1"), (2, ">u2")):
    for n in (1, 2, 3, 4, 5):
        px = R.integers(0, 256 ** size, (n, H, W)).astype(dtype)
        dim = 2 if n == 1 else 3
        p.add("raw%d_%d" % (size * 8, n), head(0, size, dim, W, H, n) + px.tobytes())
        at, starts, lengths, body = 512 + 8 * n * H, [], [], b""
        for c in range(n):
            for y in range(H):
                d = pack(px[c, y], dtype)
                starts.append(at + len(body))
                lengths.append(len(d))
                body += d
        packed = head(1, size, dim, W, H, n) + np.array(starts + lengths, ">u4").tobytes() + body
        p.add("rle%d_%d" % (size * 8, n), packed)
p.add("one_row", head(0, 1, 1, W, 77, 5) + bytes(range(W)))
p.add("dimension_2_ignores_channels", head(0, 1, 2, W, H, 3) + R.integers(0, 256, W * H * 3, np.uint8).tobytes())
p.add("dithered", head(0, 1, 2, W, H, 1, 1) + bytes(W * H))
p.add("screen", head(0, 1, 2, W, H, 1, 2) + bytes(W * H))
p.add("colour_map", head(0, 1, 2, W, H, 1, 3) + bytes(W * H))
p.add("size_3", head(0, 3, 2, W, H, 1) + bytes(3 * W * H))
p.add("cut_short", head(0, 1, 2, W, H, 1) + bytes(W * H - 1))
p.add("cut_in_table", packed[:560])
p.add("cut_in_run", packed[:-3])
p.save("iris/cases.pack")
