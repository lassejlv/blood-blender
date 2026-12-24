# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender 5.3.1 imbuf/intern/scaling.cc via imbuf_py_api.cc and BKE_image_scale."""
import os
import sys

import bpy
import imbuf
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import pxf

assert bpy.app.version == (5, 3, 1)
for kind in ("FLOAT", "BYTE"):
    src = np.random.default_rng(65).integers(0, 256, (7, 11, 4), dtype=np.uint8)
    if kind == "FLOAT":
        src = (src.astype(np.float32) - 44) / 131
    pxf.save(f"imbuf/input_{kind}", src)
    for method in ("FAST", "BILINEAR"):
        # Despite the name, Python's BILINEAR selects IMBScaleFilter::Box.
        image = imbuf.new((11, 7), buffer_type=kind)
        with image.with_buffer(write=True) as buf:
            np.asarray(buf)[:] = src
        image.resize((4, 13), method=method)
        with image.with_buffer() as buf:
            pxf.save(f"imbuf/{method}_{kind}", np.asarray(buf))
        image.free()
    if kind == "FLOAT":
        image = bpy.data.images.new("Resize", 11, 7, float_buffer=True)
        image.pixels.foreach_set(src.ravel())
        image.scale(17, 3)
        pxf.save("imbuf/bpy_scale", np.asarray(image.pixels[:]).reshape(3, 17, 4))
