# SPDX-License-Identifier: GPL-3.0-or-later
"""DPX files: the ones Blender writes, and every element kind, depth and packing it reads, made by hand."""
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import formats
import pxf

R = np.random.default_rng(31)
W, H = 14, 5
p = formats.Pack(".dpx")
a = formats.noise(W, H, seed=32) * 1.3 - 0.1
b = np.rint(formats.noise(W, H, seed=33) * 255) / 255
pxf.save("dpx/float", a)
pxf.save("dpx/byte", b)
for source, is_float in ((a, True), (b, False)):
    im = formats.image(source, is_float)
    for depth in (10, 12, 16) if is_float else (8, 10, 12, 16):
        for mode in ("BW", "RGB", "RGBA"):
            name = "%s_%d_%s" % ("float" if is_float else "byte", depth, mode.lower())
            d = formats.render_as(im, name + ".dpx", file_format="DPX", color_mode=mode, color_depth=str(depth), use_cineon_log=mode == "RGB")
            i = d.index(b"/")
            name_end = d.index(b"\0", i)
            d = d[:i] + bytes(name_end - i) + d[name_end:]
            formats.put("dpx/%s.dpx" % name, d)
            p.add("blender_" + name, d)

COUNT = {0: 1, 1: 1, 4: 1, 6: 1, 8: 1, 50: 3, 51: 4, 52: 4, 100: 2, 101: 3, 102: 3, 103: 4, 151: 3}


def dpx(desc, bits, packing=0, big=True, colour=6, w=W, h=H, pad=0, way=0, sign=0, offset=2048, encoding=0, user=0, elements=1):
    e = ">" if big else "<"
    head = bytearray(2048)
    head[:4] = b"SDPX" if big else b"XPDS"
    struct.pack_into(e + "I", head, 4, offset)
    head[8:12] = b"V2.0"
    struct.pack_into(e + "I", head, 32, user)
    head[160:165] = b"maker"
    struct.pack_into(e + "HHII", head, 768, way, elements, *((h, w) if 4 <= way <= 7 else (w, h)))
    struct.pack_into(e + "IIfIfBBBBHHIII", head, 780, sign, 0, 0.0, 0, 0.0, desc, 2, colour, bits, packing, encoding, offset, pad, 0)
    head[820:824] = b"desc"
    n = w * COUNT[desc]
    body = b""
    for y in range(h):
        if bits in (32, 64):
            body += R.random(n).astype("%sf%d" % (e, bits // 8)).tobytes()
        elif bits == 8:
            body += R.integers(0, 256, n, np.uint8).tobytes()
        else:
            v = [int(x) for x in R.integers(0, 1 << bits, n)]
            if bits == 10 and packing:
                v += [0] * (-n % 3)
                s = 2 if packing == 1 else 0
                body += b"".join(struct.pack(e + "I", (v[i] << 20 | v[i + 1] << 10 | v[i + 2]) << s) for i in range(0, len(v), 3))
            elif bits < 16 and packing == 0:
                k = sum(x << i * bits for i, x in enumerate(v)).to_bytes((n * bits + 31) // 32 * 4, "little")
                body += np.frombuffer(k, "<u4").astype(e + "u4").tobytes()
            else:
                body += np.array(v, np.uint16).astype(e + "u2").tobytes() if packing != 1 else (np.array(v, np.uint16) << (16 - bits)).astype(e + "u2").tobytes()
        body += b"\xee" * pad
    return bytes(head) + bytes(offset - 2048) + body


for bits, packings in ((8, (0,)), (10, (0, 1, 2)), (12, (0, 1, 2)), (16, (0,)), (32, (0,)), (64, (0,))):
    for packing in packings:
        for desc in COUNT:
            # libdpx leaves the last word of a line out when one sample is left for it.
            width = 15 if bits == 10 and packing else W
            big = (desc + bits) % 2 == 0
            p.add("d%d_%dbit_p%d_%s" % (desc, bits, packing, "be" if big else "le"), dpx(desc, bits, packing, big, w=width))
for big in (True, False):
    p.add("rgb10a_%d" % big, dpx(50, 10, 1, big, w=17))
    p.add("rgb16_%d" % big, dpx(50, 16, 0, big))
    p.add("rgb64_%d" % big, dpx(50, 64, 0, big))
    p.add("rgb12p_%d" % big, dpx(50, 12, 0, big, w=17))
for colour in (0, 5, 7, 8, 9):
    p.add("video_%d" % colour, dpx(102, 8, 0, True, colour))
p.add("video_odd", dpx(100, 8, 0, True, w=7))
p.add("video_odd_16", dpx(101, 16, 0, True, w=7))
for pad in (4, 6):
    p.add("pad_%d_8" % pad, dpx(50, 8, pad=pad))
    p.add("pad_%d_10" % pad, dpx(50, 10, 1, pad=pad))
    p.add("pad_%d_16" % pad, dpx(50, 16, pad=pad))
p.add("pad_undefined", dpx(50, 8)[:812] + b"\xff" * 4 + dpx(50, 8)[816:])
for way in range(1, 9):
    p.add("way_%d" % way, dpx(50, 8, way=way))
p.add("signed_8", dpx(50, 8, sign=1))
p.add("signed_16", dpx(50, 16, sign=1))
p.add("signed_10", dpx(50, 10, 1, sign=1, w=15))
p.add("offset", dpx(50, 8, offset=3000))
p.add("rle", dpx(50, 8, encoding=1))
p.add("no_element", dpx(6, 8)[:800] + b"\xff" + dpx(6, 8)[801:])
p.add("elements_0", dpx(50, 8, elements=0))
p.add("elements_9", dpx(50, 8, elements=9))
p.add("user_too_large", dpx(50, 8, user=1 << 20))
p.add("cut_short", dpx(50, 8)[:-5])
p.add("cut_header", dpx(50, 8)[:2000])
p.save("dpx/cases.pack")
