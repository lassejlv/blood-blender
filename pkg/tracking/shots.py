# SPDX-License-Identifier: GPL-3.0-or-later
"""Draws the frames in shots/: a floor of tiles, dots and noise that drifts, turns and tilts.

Run with Blender: blender -b -P pkg/tracking/shots.py
"""
import math
import os

import numpy as np
import OpenImageIO as oiio

W, H, FRAMES, FINE = 160, 120, 10, 4
rng = np.random.default_rng(7)
noise = rng.random((64, 64, 3))
dots = [(rng.random() * 2 - 0.5, rng.random() * 2 - 0.5, 0.02 + 0.03 * rng.random(), rng.random(3)) for _ in range(40)]


def floor(u, v):
    """The color of the floor at places on it."""
    x, y = u * 14 % 64, v * 14 % 64
    i, j = x.astype(int), y.astype(int)
    a, b = (x - i)[..., None], (y - j)[..., None]
    a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
    at = lambda p, q: noise[(j + q) % 64, (i + p) % 64]
    c = 0.25 + 0.4 * ((at(0, 0) * (1 - a) + at(1, 0) * a) * (1 - b) + (at(0, 1) * (1 - a) + at(1, 1) * a) * b)
    c = c * np.where((np.floor(u * 5) + np.floor(v * 5)) % 2 == 0, 1.0, 0.7)[..., None]
    for x, y, r, color in dots:
        inside = np.clip((r - np.hypot(u - x, v - y)) * 200, 0, 1)[..., None]
        c = c * (1 - inside) + color * inside
    return c


if __name__ == "__main__":
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots")
    ys, xs = np.mgrid[0:H * FINE, 0:W * FINE]
    x, y = (xs + 0.5) / (W * FINE) - 0.5, (0.5 - (ys + 0.5) / (H * FINE)) * H / W
    for k in range(FRAMES):
        turn, tilt = 0.012 * k, 0.15 + 0.02 * k
        w = 1 + tilt * y
        a, b = x / w, y / w
        u = 0.5 + a * math.cos(turn) - b * math.sin(turn) + 0.012 * k
        v = 0.5 + a * math.sin(turn) + b * math.cos(turn) + 0.006 * k
        c = floor(u, v).reshape(H, FINE, W, FINE, 3).mean((1, 3))
        out = oiio.ImageOutput.create("x.png")
        out.open(os.path.join(folder, "floor_%04d.png" % (k + 1)), oiio.ImageSpec(W, H, 3, oiio.UINT8))
        out.write_image((np.clip(c, 0, 1) * 255 + 0.5).astype(np.uint8))
        out.close()
