# SPDX-License-Identifier: GPL-3.0-or-later
"""The C library functions that Blender itself is linked to, asked from inside Blender."""
import ctypes
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fix

f = Fix()
lib = ctypes.CDLL("libm.so.6")
rs = np.random.RandomState(3)
x = np.concatenate([rs.uniform(-1, 1, 200), rs.uniform(-12, 12, 200), rs.uniform(-1e5, 1e5, 60)]).astype("f4")
y = rs.uniform(-9, 9, len(x)).astype("f4")
f.add("x", "f", x)
f.add("y", "f", y)


def ask(name, *args):
    fn = getattr(lib, name)
    fn.restype = ctypes.c_float
    fn.argtypes = [ctypes.c_float] * len(args)
    return [fn(*map(float, a)) for a in zip(*args)]


for name in ("sinf", "cosf", "atanf"):
    f.add(name, "f", ask(name, x))
f.add("acosf", "f", ask("acosf", x[:200]))
f.add("expf", "f", ask("expf", y))
f.add("atan2f", "f", ask("atan2f", x, y))
f.add("powf", "f", ask("powf", np.abs(x), y))
f.save("tests/data/particles_libm.fix")
