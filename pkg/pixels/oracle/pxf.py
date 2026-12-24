# SPDX-License-Identifier: GPL-3.0-or-later
"""The fixture format of pkg/pixels: float images from the real Blender, small enough to commit.

`PXF1`, width, height, channels (u32 LE), then zlib over the f32 values split into four byte planes.
Rows run from the bottom up, as in Blender."""
import os
import struct
import zlib

import numpy as np

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures")


def save(name, a):
    """`a` is (h, w) or (h, w, channels), bottom row first."""
    a = np.ascontiguousarray(a, dtype="<f4")
    if a.ndim == 2:
        a = a[..., None]
    h, w, c = a.shape
    planes = a.reshape(-1).view(np.uint8).reshape(-1, 4).T.tobytes()
    path = os.path.join(FIXTURES, name + ".pxf")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"PXF1" + struct.pack("<III", w, h, c) + zlib.compress(planes, 9))


def load(name):
    with open(os.path.join(FIXTURES, name + ".pxf"), "rb") as f:
        b = f.read()
    assert b[:4] == b"PXF1"
    w, h, c = struct.unpack("<III", b[4:16])
    planes = np.frombuffer(zlib.decompress(b[16:]), np.uint8).reshape(4, -1)
    return planes.T.copy().view("<f4").reshape(h, w, c)
