# SPDX-License-Identifier: GPL-3.0-or-later
"""Times Blender on the sheets of cloth/bench.blood: milliseconds for one frame of the modifier."""
import math
import os
import sys
import time

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cloth_common import *


def globe(n, r):
    v = [(r * math.sin(math.pi * i / n) * math.cos(math.tau * j / n), r * math.sin(math.pi * i / n) * math.sin(math.tau * j / n),
          r * math.cos(math.pi * i / n)) for i in range(n + 1) for j in range(n)]
    f = [t for i in range(n) for j in range(n) for t in (
        (i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n), (i * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n))]
    return collider(mesh_object("globe", v, f))


for name, start, coll, pinned in (("hanging", 10, {"use_collision": False}, True), ("on ball", 20, {}, False),
                                  ("on ball and itself", 20, {"use_self_collision": True, "self_distance_min": 0.005,
                                                              "distance_min": 0.005}, False)):
    sc = reset()
    ob = mesh_object("c", *sheet(100, 100, size=2.0, z=0.55, wave=0.01))
    cloth(ob, {"bending_stiffness": 0.05}, coll, {"pin": [1.0 if i >= 9900 else 0.0 for i in range(10000)]} if pinned else None)
    if not pinned:
        globe(48, 0.5)
    for fr in range(1, start + 2):
        sc.frame_set(fr)
    ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    t = time.perf_counter()
    sc.frame_set(start + 2)
    print(f"{name}: {1000 * (time.perf_counter() - t):.1f} ms")
