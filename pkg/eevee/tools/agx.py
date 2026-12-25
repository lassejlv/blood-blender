# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes data/agx.bin: the table of Blender's AgX view for an sRGB display, 57^3 RGBA half floats.

    ~/blender/blender --background --python pkg/eevee/tools/agx.py

It prints the matrix from linear Rec.709 to FilmLight's E-Gamut that film.wgsl holds, and what
OpenColorIO makes of the colours in view_tests.blood. The steps are those of config.ocio.
"""
from pathlib import Path

import bpy
import numpy as np
import PyOpenColorIO as ocio

folder = Path(bpy.utils.resource_path("LOCAL")) / "datafiles/colormanagement"
config = ocio.Config.CreateFromFile(str(folder / "config.ocio"))
steps = list(config.getProcessor(ocio.DisplayViewTransform(src="Linear Rec.709", display="sRGB", view="AgX")).createGroupTransform())
to_gamut = np.eye(4)
for s in steps[:4]:
    to_gamut = np.array(s.getMatrix()).reshape(4, 4) @ to_gamut
print("to E-Gamut, by columns:", [f"{x:.9g}" for x in to_gamut[:3, :3].T.ravel()])
lut = next(s for s in steps if isinstance(s, ocio.Lut3DTransform))
n = lut.getGridSize()
# OpenColorIO keeps blue fastest; a 3D texture has red along x.
data = np.array(lut.getData()).reshape(n, n, n, 3).transpose(2, 1, 0, 3)
out = np.ones((n, n, n, 4), "<f2")
out[..., :3] = data
target = Path(__file__).parent.parent / "data/agx.bin"
target.write_bytes(out.tobytes())
print(target, n)
cpu = config.getProcessor(ocio.DisplayViewTransform(src="Linear Rec.709", display="sRGB", view="AgX")).getDefaultCPUProcessor()
for c in ([0.18] * 3, [0, 0, 0], [1, 0, 0], [0, 0, 1], [4, 2, 0.5], [50, 50, 50], [0.02, 0.3, 0.1], [0.9, 0.5, 0.4]):
    print(c, [round(x, 5) for x in cpu.applyRGB(list(map(float, c)))])
