# SPDX-License-Identifier: GPL-3.0-or-later
"""Cineon files: the ones Blender writes, and every depth and packing cineonlib.cc reads, made by hand."""
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import formats
import pxf

R = np.random.default_rng(41)
W, H = 37, 6
p = formats.Pack(".cin")
ramp = np.linspace(-0.05, 1.1, 3000, dtype=np.float32).reshape(20, 50, 3)
a = np.concatenate([ramp, formats.noise(50, 20, 1, seed=42)], axis=2)
b = np.rint(formats.noise(50, 20, seed=43) * 255) / 255
for name, source, is_float in (("float", a, True), ("byte", b, False)):
    pxf.save("cineon/" + name, source)
    im = formats.image(source, is_float)
    d = formats.render_as(im, name + ".cin", file_format="CINEON", color_mode="RGB")
    formats.put("cineon/%s.cin" % name, d)
    p.add("blender_" + name, d)


def cin(bits, packing, depth=3, big=True, planes=False, low=0xffffffff, high=0xffffffff, quantity=float("nan"), offset=2048, w=W, h=H):
    e = ">" if big else "<"
    head = bytearray(2048)
    struct.pack_into(e + "II", head, 0, 0x802A5FD7, offset)
    head[193] = depth
    for i in range(8):
        struct.pack_into(e + "BBBBIIIfIf", head, 196 + 28 * i, 0, i, bits, 0, w, h, low, 0.0, high, quantity)
    head[680], head[681] = 2 if planes else 0, packing
    n = w if planes else w * depth
    body = b""
    for _ in range(h * (depth if planes else 1)):
        v = [int(x) for x in R.integers(0, 1 << bits, n)]
        if bits == 8:
            body += bytes(v) + bytes(-n % 4)
        elif bits == 16 or bits == 12 and packing:
            body += np.array([x << 4 if packing == 5 and bits == 12 else x for x in v], np.uint16).astype(e + "u2").tobytes()
        elif bits == 10 and packing:
            v += [0] * (-n % 3)
            s = 2 if packing == 5 else 0
            body += b"".join(struct.pack(e + "I", (v[i] << 20 | v[i + 1] << 10 | v[i + 2]) << s) for i in range(0, len(v), 3))
        else:
            k = sum(x << i * bits for i, x in enumerate(v)).to_bytes((n * bits + 31) // 32 * 4, "little")
            body += np.frombuffer(k, "<u4").astype(e + "u4").tobytes()
    return bytes(head) + bytes(offset - 2048) + body


for bits in (1, 8, 10, 12, 16):
    for packing in (0, 5, 6):
        for depth, planes in ((1, False), (3, False), (3, True)):
            for big in (True, False):
                p.add("c%d_p%d_%d%s_%s" % (bits, packing, depth, "planes" if planes else "", "be" if big else "le"),
                      cin(bits, packing, depth, big, planes))
p.add("low_high", cin(10, 5, 1, low=100, high=900))
p.add("quantity", cin(10, 5, 3, quantity=1.5))
p.add("quantity_infinite", cin(10, 5, 3, quantity=float("inf")))
p.add("offset", cin(10, 5, 3, offset=4096))
p.add("depth_4", cin(8, 0, 4))
p.add("packing_1", cin(8, 1, 3))
p.add("bits_9", cin(9, 0, 3))
p.add("cut_short", cin(10, 5, 3)[:-4])
p.add("cut_header", cin(10, 5, 3)[:2000])
p.save("cineon/cases.pack")
