# SPDX-License-Identifier: GPL-3.0-or-later
"""Random curve objects with random settings, for a larger check than the committed fixtures:

    blender --background --factory-startup --python pkg/curves/tools/legacy_fuzz.py -- SEED COUNT

writes fixtures/legacy_fuzz.txt, which is not committed. Start Blender with -t 8: the order of the edges of a mesh
with 1000 faces or more depends on the number of threads.
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from legacy_lib import *

seed, count = (int(x) for x in sys.argv[sys.argv.index("--") + 1:][:2])
r = random.Random(seed)
w = Writer("legacy_fuzz.txt")
rnd = lambda n, a, b: [round(r.uniform(a, b), 3) for _ in range(n)]


def add(cu, flat, scale=1.0, kinds=("POLY", "BEZIER", "NURBS")):
    kind = r.choice(kinds)
    n = r.choice([1, 2, 2, 3, 3, 4, 5, 6, 8, 12])
    closed = r.random() < 0.6
    if closed:
        pts = ring(r.random(), n, scale * r.uniform(0.3, 3), flat, r.choice([0, 0.1, 0.5, 0.9]), rnd(2, -1.5 * scale, 1.5 * scale), r.choice([1, 1, -1, 2]))
    else:
        pts = wave(r.random(), n, flat, scale)
    if r.random() < 0.15:
        pts[r.randrange(n)] = pts[0]
    more = {}
    if kind == "BEZIER" and r.random() < 0.6:
        more["handles"] = random_handles(r.random(), n) if not flat else r.choice(["AUTO", "VECTOR"])
    if kind == "NURBS":
        more = dict(order=r.choice([2, 3, 4, 5, 6]), w=rnd(n, 0.3, 3) if r.random() < 0.5 else None, endpoint=r.random() < 0.4, bezier=r.random() < 0.3)
    spline(cu, kind, pts, closed if r.random() < 0.9 else not closed, r.choice([1, 2, 3, 5]), tilt=rnd(n, -3, 3) if r.random() < 0.5 else None,
           radius=rnd(n, 0, 2) if r.random() < 0.5 else None, material_index=r.choice([0, 0, 0, 1, 3]), use_smooth=r.random() < 0.7,
           tilt_interpolation=r.choice(list(INTERPOLATION)), radius_interpolation=r.choice(list(INTERPOLATION)), **more)


for k in range(count):
    clear()
    dims = r.choice(["2D", "3D"])
    flat = dims == "2D"
    ob = curve(dimensions=dims, fill_mode=r.choice(["NONE", "BACK", "FRONT", "BOTH"] if flat else ["FULL", "BACK", "FRONT", "HALF"]))
    cu = ob.data
    cu.extrude = r.choice([0, 0, 0.1, 0.35])
    cu.bevel_depth = r.choice([0, 0.05, 0.2])
    cu.bevel_resolution = r.choice([0, 1, 2, 5])
    cu.offset = r.choice([0, 0, 0, 0.1, -0.15])
    cu.use_fill_caps = r.random() < 0.5
    cu.twist_mode = r.choice(["Z_UP", "MINIMUM", "TANGENT"])
    cu.twist_smooth = r.choice([0, 0, 0.5, 2, 8])
    cu.use_radius = r.random() < 0.8
    if r.random() < 0.4:
        cu.fill_solver, cu.fill_rule = "CDT", r.choice(["EVEN_ODD", "NONZERO"])
    if r.random() < 0.5:
        cu.bevel_factor_start, cu.bevel_factor_end = rnd(2, 0, 1)
        if r.random() < 0.2: cu.bevel_factor_end = 1
        cu.bevel_factor_mapping_start = r.choice(["RESOLUTION", "SEGMENTS", "SPLINE"])
        cu.bevel_factor_mapping_end = r.choice(["RESOLUTION", "SEGMENTS", "SPLINE"])
    mode = r.random()
    if mode < 0.25:
        b = curve("b", dimensions=r.choice(["2D", "3D"]))
        for _ in range(r.choice([1, 1, 2, 3])):
            add(b.data, True, 0.15)
        b.scale = (*rnd(2, 0.3, 2), 1)
        cu.bevel_mode, cu.bevel_object = "OBJECT", b
    elif mode < 0.4:
        cu.bevel_mode = "PROFILE"
        cu.bevel_profile.preset = r.choice(["LINE", "CORNICE", "CROWN", "SUPPORTS", "STEPS"])
        cu.bevel_profile.use_sample_straight_edges = r.random() < 0.3
        bpy.context.view_layer.update()
    if r.random() < 0.3:
        t = curve("t")
        add(t.data, True)
        cu.taper_object = t
        cu.taper_radius_mode = r.choice(["OVERRIDE", "MULTIPLY", "ADD"])
        cu.use_map_taper = r.random() < 0.5
    for _ in range(r.choice([1, 1, 2, 3, 6])):
        add(cu, flat)
    write_object(w, f"fuzz_{seed}_{k}", ob)
w.close()
