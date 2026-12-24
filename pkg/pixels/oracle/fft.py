# SPDX-License-Identifier: GPL-3.0-or-later
"""Real 2D transforms in double precision, from the numpy that ships with Blender, for pkg/pixels/fft_tests.blood."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pxf

for w, h in ((2, 1), (4, 3), (6, 5), (14, 7), (30, 21), (64, 48), (70, 36), (90, 25)):
    a = np.random.default_rng(w * h).uniform(-1, 1, (h, w)).astype(np.float32)
    s = np.fft.rfft2(a.astype(np.float64))
    name = "fft/%dx%d" % (w, h)
    pxf.save(name, a)
    pxf.save(name + "_spectrum", np.stack((s.real, s.imag), axis=-1))
