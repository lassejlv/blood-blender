# SPDX-License-Identifier: GPL-3.0-or-later
"""Run in Blender 5.3.1. Build filtered and interlaced 16-bit PNGs independently of libpng."""
import os
from pathlib import Path
import struct
import sys
import zlib

import numpy as np
import OpenImageIO as oiio

sys.path.insert(0, str(Path(__file__).parent))
import formats


def chunk(name, body):
    return struct.pack(">I", len(body)) + name + body + struct.pack(">I", zlib.crc32(name + body))


def paeth(a, b, c):
    p = a + b - c
    return min((a, b, c), key=lambda v: abs(p - v))


def png(a, adam, key):
    h, w, n = a.shape
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 16, [0, 4, 2, 6][n-1], 0, 0, adam))
    data += chunk(b"pHYs", struct.pack(">IIB", 5000, 3000, 1))
    data += chunk(b"tEXt", b"Title\0Colour") + chunk(b"zTXt", b"Author\0\0" + zlib.compress(b"Ada"))
    data += chunk(b"iTXt", b"Description\0\1\0en\0\0" + zlib.compress("Grøn".encode()))
    if key:
        data += chunk(b"tRNS", a[0, 0].astype(">u2").tobytes())
    raw = bytearray()
    passes = [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]
    for x, y, dx, dy in passes if adam else [(0, 0, 1, 1)]:
        prev = bytes(2 * n * w)
        for i, row in enumerate(a[y::dy, x::dx]):
            if not row.size:
                continue
            line = row.astype(">u2").tobytes()
            filt = (i + x) % 5
            raw.append(filt)
            for j, v in enumerate(line):
                l = line[j-2*n] if j >= 2*n else 0
                u = prev[j]
                ul = prev[j-2*n] if j >= 2*n else 0
                raw.append((v - [0, l, u, (l+u)//2, paeth(l, u, ul)][filt]) % 256)
            prev = line
    z = zlib.compress(raw)
    return data + chunk(b"IDAT", z[:7]) + chunk(b"IDAT", z[7:]) + chunk(b"IEND", b"")


pack = formats.Pack(".png")
for n in range(1, 5):
    for w, h in [(1, 2), (19, 17)]:
        a = np.random.default_rng(w+n).integers(0, 65536, (h, w, n), np.uint16)
        for adam in (False, True):
            for key in [False, True] if n % 2 else [False]:
                name = f"n{n}_w{w}_adam{int(adam)}_key{int(key)}"
                assert pack.add(name, png(a, adam, key)) is not None
                cfg = oiio.ImageSpec()
                cfg.attribute("oiio:UnassociatedAlpha", 1)
                inp = oiio.ImageInput.open(os.path.join(formats.TMP, name + ".png"), cfg)
                assert np.array_equal(inp.read_image(oiio.UINT16).reshape(h, w, -1)[:, :, :n], a)
                inp.close()
for depth in (8, 16):
    im = formats.image(formats.noise(23, 7), depth == 16)
    for mode in ("BW", "RGB", "RGBA"):
        name = f"blender{depth}_{mode}"
        d = formats.render_as(im, name + ".png", file_format="PNG", color_mode=mode, color_depth=str(depth))
        if depth == 16:
            assert pack.add(name, d) is not None
        else:
            formats.put("png/" + name + ".png", d)
            inp = oiio.ImageInput.open(os.path.join(formats.TMP, name + ".png"), cfg)
            raw = inp.read_image(oiio.UINT8)[::-1]
            formats.put("png/" + name + ".raw", raw.tobytes())
            inp.close()
pack.save("png/cases.pack")
