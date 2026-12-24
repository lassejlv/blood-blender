# SPDX-License-Identifier: GPL-3.0-or-later
"""Turns what the harness wrote (hashes.txt and *.raw) into pkg/pixels/fixtures/imbuf."""
import os
import shutil
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import pxf

src = sys.argv[1]
dst = os.path.join(pxf.FIXTURES, "imbuf")
os.makedirs(dst, exist_ok=True)
shutil.copy(os.path.join(src, "hashes.txt"), dst)
for f in sorted(os.listdir(src)):
    if f.endswith(".raw"):
        b = open(os.path.join(src, f), "rb").read()
        w, h, c = np.frombuffer(b[:12], "<u4")
        pxf.save("imbuf/" + f[:-4], np.frombuffer(b[12:], "<f4").reshape(h, w, c))
