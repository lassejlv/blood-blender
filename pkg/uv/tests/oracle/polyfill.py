# SPDX-License-Identifier: GPL-3.0-or-later
"""Triangles of flat polygons: loop triangles (`BLI_polyfill_calc_arena`) and the "beauty" method
of bmesh, which runs `BLI_polyfill_beautify` over them."""
import math
import os
import random
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np

import fix

rng = random.Random(7)
points, counts, fill, beauty = [], [], [], []
for case in range(60):
    n = rng.randint(5, 40)
    step = 2 * math.pi / n
    spread = rng.choice([0.0, 0.2, 0.7, 0.95])
    ring = [(i * step + rng.uniform(0, 0.4) * step, 1 - rng.uniform(0, spread)) for i in range(n)]
    co = [(round(r * math.cos(a), 4), round(r * math.sin(a), 4)) for a, r in ring]
    bm = bmesh.new()
    face = bm.faces.new([bm.verts.new((x, y, 0)) for x, y in co])
    face.normal_update()
    me = bpy.data.meshes.new("p")
    bm.to_mesh(me)
    me.calc_loop_triangles()
    counts.append(n)
    points += [c for p in co for c in p]
    fill += [i for t in me.loop_triangles for i in t.loops]
    bm.verts.index_update()
    out = bmesh.ops.triangulate(bm, faces=[face], ngon_method="BEAUTY")
    beauty += [i for t in sorted(sorted(v.index for v in f.verts) for f in out["faces"]) for i in t]
fix.write("polyfill", {
    "points": np.array(points, np.float32),
    "counts": counts,
    "fill": fill,
    "beauty": beauty,
})
