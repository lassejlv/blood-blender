# SPDX-License-Identifier: GPL-3.0-or-later
"""The input images shared by the tests, and a round trip that proves the oracle passes pixels on unchanged."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comp
import pxf


def photo(w, h):
    """A smooth scene with a bright light, hard edges, soft alpha and a little noise."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    u, v = (x + 0.5) / w, (y + 0.5) / h
    a = np.zeros((h, w, 4))
    a[..., 0] = 0.15 + 0.6 * u
    a[..., 1] = 0.2 + 0.5 * v
    a[..., 2] = 0.5 + 0.4 * np.sin(6 * u + 3 * v)
    a[..., 3] = 1
    disc = np.hypot(u - 0.3, (v - 0.6) * h / w) < 0.13
    a[disc] = (0.05, 0.8, 0.1, 1)
    box = (abs(u - 0.7) < 0.12) & (abs(v - 0.35) < 0.18)
    a[box] = (0.9, 0.1, 0.07, 1)
    light = np.exp(-((u - 0.78) ** 2 + (v - 0.8) ** 2) * 900)
    a[..., :3] += light[..., None] * np.array([14.0, 11.0, 6.0])
    fade = np.clip((u - 0.02) * 6, 0, 1)
    a *= fade[..., None]
    a[..., :3] += np.random.default_rng(7).normal(0, 0.01, (h, w, 3)) * fade[..., None]
    return a.astype(np.float32)


if __name__ == "__main__":
    c = comp.Cases()
    images = {"noise_64x48": comp.noise(64, 48, 1), "photo_96x64": photo(96, 64), "photo_48x32": photo(48, 32),
              "noise_40x30": comp.noise(40, 30, 1), "wild_45x31": comp.noise(45, 31, 2, -1, 3)}
    for name, a in images.items():
        c.want(name, c.image(a))
    got = c.run("")
    for name, a in images.items():
        assert np.array_equal(got[name], a), name
