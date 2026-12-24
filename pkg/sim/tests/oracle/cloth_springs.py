# SPDX-License-Identifier: GPL-3.0-or-later
"""Springs, pins, weights and time, without collisions."""
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cloth_common import *

f = Fix()
OFF = {"use_collision": False}


def corners(nx, ny):
    return [1.0 if i in (nx * (ny - 1), nx * ny - 1) else 0.0 for i in range(nx * ny)]


# Hanging from two corners, with both kinds of bending.
for name, model in (("hang", "ANGULAR"), ("hang_linear", "LINEAR")):
    reset()
    ob = mesh_object("c", *sheet(9, 9, triangles=True, wave=0.02))
    cloth(ob, {"bending_model": model}, OFF, {"pin": corners(9, 9)})
    record(f, name, ob, 40)

f.save("tests/data/cloth_springs.fix")
