# SPDX-License-Identifier: GPL-3.0-or-later
"""The images the checks of the Image node read, besides those of pkg/image_check:

    ~/blender/blender --background --factory-startup --python make.py

shot_0001.png to shot_0003.png  a sequence of three
overscan.exr                    pixels that reach out of the display window, which is not at the origin"""
import os

import numpy as np
import OpenImageIO as oiio

HERE = os.path.dirname(os.path.abspath(__file__))
y, x = np.mgrid[0:9, 0:14].astype(np.float32)
for i in range(3):
    a = np.stack([x / 13, y / 8, np.full_like(x, i / 2), 1 - x * y / 200], -1)
    spec = oiio.ImageSpec(14, 9, 4, oiio.UINT8)
    spec.attribute("oiio:UnassociatedAlpha", 1)
    f = oiio.ImageOutput.create("png")
    f.open(os.path.join(HERE, "shot_%04d.png" % (i + 1)), spec)
    f.write_image(a)
    f.close()
spec = oiio.ImageSpec(14, 9, 4, oiio.FLOAT)
spec.x, spec.y = 2, 3
spec.full_x, spec.full_y, spec.full_width, spec.full_height = 5, 4, 10, 6
spec.attribute("compression", "zip")
f = oiio.ImageOutput.create("exr")
f.open(os.path.join(HERE, "overscan.exr"), spec)
f.write_image(np.stack([x / 4, y / 8, x * y / 50, np.ones_like(x)], -1))
f.close()
