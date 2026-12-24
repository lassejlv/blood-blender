# SPDX-License-Identifier: GPL-3.0-or-later
"""fixtures/libm.txt: what the C library of the machine that wrote the other fixtures gives (glibc 2.39)."""
import ctypes
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fixture_lib import *

lib = ctypes.CDLL("libm.so.6")
r = random.Random(1)
w = Writer("libm.txt")
for name, lo, hi in (("sinf", -20, 20), ("cosf", -20, 20), ("tanf", -20, 20), ("asinf", -1, 1), ("acosf", -1, 1), ("atan2f", -3, 3)):
    f = getattr(lib, name)
    f.restype = ctypes.c_float
    two = name == "atan2f"
    f.argtypes = [ctypes.c_float] * (2 if two else 1)
    xs = [float(np.float32(r.uniform(lo, hi) * r.choice([1, 0.1, 0.01]))) for _ in range(int(os.environ.get("COUNT", "400")))]
    if two:
        for y in (2**25 - 2, 2**25, 2**26):
            xs.extend([y, 1, -y, 1, 1, 1 / y])
    else:
        xs += [float(np.float32(x)) for x in (0, 1, -1, 0.5, math.pi / 4) if lo <= x <= hi]
    xs = xs[:len(xs) // 2 * 2]
    if name in ("sinf", "cosf", "tanf"):
        xs += [sign * math.ldexp(1.375, e) for e in range(7, 128) for sign in (1, -1)]
    w.case(name)
    w.f("x", xs)
    w.f("y", [f(a, b) for a, b in zip(xs[::2], xs[1::2])] if two else [f(x) for x in xs])
w.close()
