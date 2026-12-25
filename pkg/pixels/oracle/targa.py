# SPDX-License-Identifier: GPL-3.0-or-later
"""Targa files: the ones Blender writes, and every kind of header, made by hand, that Blender reads."""
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import formats
import pxf

R = np.random.default_rng(11)
a = formats.blocks(300, 5, seed=12)
pxf.save("targa/blocks", a)
im = formats.image(a, False)
p = formats.Pack(".tga")
for mode in ("BW", "RGB", "RGBA"):
    for kind in ("TARGA", "TARGA_RAW"):
        name = "%s_%s" % (kind.lower(), mode.lower())
        d = formats.render_as(im, name + ".tga", file_format=kind, color_mode=mode)
        formats.put("targa/%s.tga" % name, d)
        p.add("blender_" + name, d)


def head(kind, w, h, bits, attr=0, cmap=(0, 0, 0), ident=b""):
    return struct.pack("<BBBHHBHHHHBB", len(ident), int(cmap[2] != 0), kind, *cmap, 0, 0, w, h, bits, attr) + ident


def pixels(w, h, bits):
    return R.integers(0, 256, (w * h, (bits + 7) // 8), np.uint8)


def pack(px, seed=1):
    """Packets that run over the ends of rows."""
    r, out, i = np.random.default_rng(seed), b"", 0
    while i < len(px):
        n = min(int(r.integers(1, 129)), len(px) - i)
        if r.random() < 0.5:
            px[i:i + n] = px[i]
            out += bytes([127 + n]) + px[i].tobytes()
        else:
            out += bytes([n - 1]) + px[i:i + n].tobytes()
        i += n
    return out


W, H = 21, 11
for bits in (15, 16, 24, 32):
    for attr in (0, 8, 0x10, 0x20, 0x30, 0x28):
        p.add("rgb%d_attr%02x" % (bits, attr), head(2, W, H, bits, attr) + pixels(W, H, bits).tobytes())
    p.add("rgb%d_rle" % bits, head(10, W, H, bits, 0x20) + pack(pixels(W, H, bits)))
p.add("rgb8", head(2, W, H, 8) + pixels(W, H, 8).tobytes())
for bits, attr in ((8, 0), (8, 8), (16, 0), (16, 8), (24, 8), (32, 0), (32, 8)):
    p.add("grey%d_attr%02x" % (bits, attr), head(3, W, H, bits, attr) + pixels(W, H, bits).tobytes())
    p.add("grey%d_attr%02x_rle" % (bits, attr), head(11, W, H, bits, attr) + pack(pixels(W, H, bits), bits))
for entry in (15, 16, 24, 32):
    for bits in (8, 16, 24, 32):
        first, count = (3, 40)
        cm = R.integers(0, 256, count * ((entry + 7) // 8), np.uint8).tobytes()
        k = R.integers(first, first + count, W * H, np.uint32).view(np.uint8).reshape(-1, 4)[:, :bits // 8].copy()
        p.add("map%d_index%d" % (entry, bits), head(1, W, H, bits, 0, (first, count, entry)) + cm + k.tobytes())
        p.add("map%d_index%d_rle" % (entry, bits), head(9, W, H, bits, 0x20, (first, count, entry)) + cm + pack(k, entry))
p.add("rgb24_with_map", head(2, W, H, 24, 0, (0, 16, 24)) + bytes(48) + pixels(W, H, 24).tobytes())
p.add("ident", head(2, W, H, 24, 0, ident=b"a picture") + pixels(W, H, 24).tobytes())
raw = head(2, W, H, 32, 8) + pixels(W, H, 32).tobytes()
ext = bytearray(495)
ext[:2] = struct.pack("<H", 495)
ext[2:8] = b"author"
ext[43:47] = b"line"
ext[494] = 4


def tga2(ext, at=None):
    return raw + bytes(ext) + struct.pack("<II", len(raw) if at is None else at, 0) + b"TRUEVISION-XFILE.\0"


p.add("tga2_premultiplied", tga2(ext))
bad = bytearray(ext)
bad[494] = 9
p.add("tga2_bad_alpha", tga2(bad))
p.add("tga2_outside", tga2(ext, 1 << 30))
p.add("tga2_no_extension", tga2(ext, 0))
p.add("index_past_map", head(1, 2, 2, 8, 0, (0, 2, 24)) + bytes(6) + bytes([0, 1, 2, 0]))
p.add("map_too_long", head(1, 2, 2, 8, 0, (200, 100, 24)) + bytes(300) + bytes([200] * 4))
p.add("cut_short", raw[:-3])
p.add("kind_0", head(0, 2, 2, 24) + bytes(12))
p.add("map_in_grey", head(3, 2, 2, 8, 0, (0, 2, 24)) + bytes(10))
p.add("bits_12", head(2, 2, 2, 12) + bytes(12))
p.save("targa/cases.pack")
