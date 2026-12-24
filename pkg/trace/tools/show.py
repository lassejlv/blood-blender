# SPDX-License-Identifier: GPL-3.0-or-later
"""Puts the real picture, ours and ten times the difference side by side: python3 show.py FOLDER OUT.png NAME..."""
import struct
import sys
import zlib

import numpy as np


def srgb(x):
    x = np.clip(np.nan_to_num(x), 0, 1)
    return np.where(x < 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)


def png(path, a):
    h, w = a.shape[:2]
    raw = b"".join(b"\0" + a[y].tobytes() for y in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">2I5B", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def real(path):
    b = open(path, "rb").read()
    raw = np.frombuffer(zlib.decompress(b[8 + struct.unpack("<I", b[4:8])[0]:]), np.uint8).reshape(4, -1).T.tobytes()
    _, w, h, n, _, c = struct.unpack("<6I", raw[:24])
    return np.frombuffer(raw, "<f4", w * h * c, 24).reshape(h, w, c)


folder, out, names = sys.argv[1], sys.argv[2], sys.argv[3:]
rows = []
for n in names:
    a = real("%s/%s.trace" % (folder, n))
    b = np.fromfile("%s/%s.mine" % (folder, n), "<f4").reshape(a.shape[0], a.shape[1], -1)
    row = np.concatenate([a[:, :, :3], b[:, :, :3], np.abs(a[:, :, :3] - b[:, :, :3]) * 10], 1)[::-1]
    k = max(1, 300 // a.shape[1])
    rows.append(np.repeat(np.repeat((srgb(row) * 255 + 0.5).astype(np.uint8), k, 0), k, 1))
w = max(r.shape[1] for r in rows)
png(out, np.concatenate([np.pad(r, ((0, 4), (0, w - r.shape[1]), (0, 0))) for r in rows], 0))
