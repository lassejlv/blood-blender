# SPDX-License-Identifier: GPL-3.0-or-later
"""How long Blender takes for what `pkg/uv/bench.blood` measures. An operator also reads and writes
its edit mesh and packs the one island, which the "nothing to do" line puts a number on."""
import math
import os
import sys
import time

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy

import fix


def sheet(side):
    bm = bmesh.new()
    v = []
    for y in range(side):
        for x in range(side):
            a, b = 2 * x / (side - 1) - 1, 2 * y / (side - 1) - 1
            v.append(bm.verts.new((a, b, 0.2 * math.sin(5 * a) * math.cos(4 * b))))
    for y in range(side - 1):
        for x in range(side - 1):
            i = y * side + x
            bm.faces.new((v[i], v[i + 1], v[i + side + 1], v[i + side]))
    return bm


def best(name, run, times=3):
    took = []
    for _ in range(times):
        start = time.perf_counter()
        run()
        took.append(time.perf_counter() - start)
    print(f"{name}: {min(took) * 1000:.0f} ms", flush=True)


ob = fix.add("sheet", sheet(300))
fix.edit(ob)
best("conformal", lambda: bpy.ops.uv.unwrap(method="CONFORMAL", fill_holes=False))
best("angle based", lambda: bpy.ops.uv.unwrap(method="ANGLE_BASED", fill_holes=False))
best("minimum stretch, 10 steps", lambda: bpy.ops.uv.unwrap(method="MINIMUM_STRETCH", iterations=10))
with fix.uv_editor():
    best("minimise stretch, 1 step", lambda: bpy.ops.uv.minimize_stretch(iterations=1))
    best("average scale", lambda: bpy.ops.uv.average_islands_scale())
    best("pack one island", lambda: bpy.ops.uv.pack_islands())
