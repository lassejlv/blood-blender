# SPDX-License-Identifier: GPL-3.0-or-later
"""fixtures/legacy_fill.txt: 2D curve objects: filled sides, holes, bevels, offsets, caps, and the scan fill.
fixtures/legacy_shapes.txt: bevel objects, taper objects and bevel profiles."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from legacy_lib import *

r = random.Random(9)
rnd = lambda n, a, b: [round(r.uniform(a, b), 3) for _ in range(n)]
w = Writer("legacy_fill.txt")

SHAPES = {
    "triangle": lambda cu: spline(cu, "POLY", [(0, 0, 0), (2, 0, 0), (0, 1, 0)], True),
    "square": lambda cu: spline(cu, "POLY", [(0, 0, 0), (2, 0, 0), (2, 2, 0), (0, 2, 0)], True),
    "comb": lambda cu: spline(cu, "POLY", [(0, 0, 0), (7, 0, 0), (7, 3, 0), (6, 3, 0), (6, 1, 0), (5, 1, 0), (5, 3, 0), (4, 3, 0),
                                           (4, 1, 0), (3, 1, 0), (3, 3, 0), (2, 3, 0), (2, 1, 0), (1, 1, 0), (1, 3, 0), (0, 3, 0)], True),
    "clockwise": lambda cu: spline(cu, "POLY", ring(3, 9, flat=True, turn=-1), True),
    "star": lambda cu: spline(cu, "POLY", ring(4, 17, flat=True, jitter=0.6), True),
    "bezier": lambda cu: spline(cu, "BEZIER", ring(5, 5, flat=True), True, 5),
    "circle": lambda cu: spline(cu, "BEZIER", ring(5, 4, flat=True, jitter=0), True, 6),
    "nurbs": lambda cu: spline(cu, "NURBS", ring(6, 7, flat=True), True, 3, order=3),
    "ring": lambda cu: (spline(cu, "BEZIER", ring(7, 6, 2, True), True, 4), spline(cu, "BEZIER", ring(8, 5, 0.8, True), True, 4)),
    "nested": lambda cu: [spline(cu, "POLY", ring(9 + i, 8, 3 - 0.7 * i, True, 0.1, turn=(-1) ** (i // 2)), True) for i in range(4)],
    "holes": lambda cu: [spline(cu, "POLY", ring(1, 12, 4, True, 0.05), True)] + [
        spline(cu, "POLY", ring(20 + i, 5, 0.5, True, 0.2, (1.8 * math.cos(i * 1.3), 1.8 * math.sin(i * 1.3))), True) for i in range(5)],
    "apart": lambda cu: [spline(cu, "POLY", ring(30 + i, 5, 0.6, True, 0.2, (i * 2, 0)), True, material_index=[0, 2, 0, 1][i]) for i in range(4)],
    "crossing": lambda cu: spline(cu, "POLY", [(0, 0, 0), (2, 2, 0), (2, 0, 0), (0, 2, 0)], True),
    "overlap": lambda cu: [spline(cu, "POLY", ring(40 + i, 6, 1, True, 0.2, (i * 0.8, 0.1 * i)), True) for i in range(3)],
    "open": lambda cu: (spline(cu, "POLY", wave(50, 5, True)), spline(cu, "BEZIER", wave(51, 4, True), res=3)),
    "mixed": lambda cu: (spline(cu, "POLY", wave(52, 4, True)), spline(cu, "POLY", ring(53, 6, 1, True), True), spline(cu, "POLY", [(9, 9, 0)])),
    "doubles": lambda cu: spline(cu, "POLY", [(0, 0, 0), (1, 0, 0), (1, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 1, 0), (0, 0, 0)], True),
    "touching": lambda cu: spline(cu, "POLY", [(0, 0, 0), (2, 0, 0), (1, 1, 0), (2, 2, 0), (0, 2, 0), (1, 1, 0)], True),
    "tilted": lambda cu: spline(cu, "BEZIER", ring(54, 5, 1, True), True, 3, tilt=rnd(5, -2, 2), radius=rnd(5, 0.2, 3), use_smooth=False),
}
for name, make in SHAPES.items():
    for mode in ("BOTH", "NONE"):
        if mode == "NONE" and name not in ("ring", "open"):
            continue
        ob = curve(dimensions="2D", fill_mode=mode)
        make(ob.data)
        write_object(w, f"{name}_{mode}".lower(), ob)
SETTINGS = (("BOTH", 0.2, 0, 0, 0, False), ("BACK", 0.2, 0.05, 0, 0, True), ("FRONT", 0, 0.05, 1, 0.05, False),
            ("BOTH", 0.1, 0.05, 0, -0.05, True), ("NONE", 0.1, 0.04, 0, 0, True), ("BOTH", 0, 0, 0, 0.1, False))
for k, name in enumerate(("star", "bezier", "ring", "nested", "open", "mixed", "doubles", "tilted", "apart")):
    for mode, extrude, depth, res, offset, caps in (SETTINGS[k % 6], SETTINGS[(k + 2) % 6], SETTINGS[(k + 3) % 6]):
        ob = curve(dimensions="2D", fill_mode=mode, extrude=extrude, bevel_depth=depth, bevel_resolution=res, offset=offset, use_fill_caps=caps)
        SHAPES[name](ob.data)
        write_object(w, f"{name}_{mode}_{extrude}_{depth}_{offset}".lower(), ob)
w.close()

w = Writer("legacy_shapes.txt")
bevels = {
    "open": lambda cu: spline(cu, "POLY", [(-0.1, 0, 0), (0, 0.1, 0), (0.15, 0.02, 0)]),
    "closed": lambda cu: spline(cu, "BEZIER", ring(60, 4, 0.15, True), True, 3),
    "two": lambda cu: (spline(cu, "POLY", ring(61, 5, 0.1, True), True), spline(cu, "POLY", ring(62, 4, 0.1, True, center=(0.4, 0)), True)),
    "hole": lambda cu: (spline(cu, "POLY", ring(63, 7, 0.3, True), True), spline(cu, "POLY", ring(64, 5, 0.1, True), True)),
}
seed = 200
for name, make in bevels.items():
    for dims in ("2D", "3D"):
        for scale in ((0.7, 1.3, 1),):
            for caps in (False, True):
                b = curve("b", dimensions=dims, fill_mode="BOTH" if dims == "2D" else "FULL")
                make(b.data)
                b.scale = scale
                seed += 1
                ob = curve(dimensions="3D", bevel_mode="OBJECT", bevel_object=b, use_fill_caps=caps)
                spline(ob.data, ("POLY", "BEZIER")[seed % 2], wave(seed, 3), res=2, radius=rnd(3, 0.5, 1.5), tilt=rnd(3, -1, 1))
                write_object(w, f"object_{name}_{dims}_{scale[0]}_{caps}".lower(), ob)
b = curve("b", extrude=0.1)
spline(b.data, "POLY", ring(61, 5, 0.1, True), True)
ob = curve(bevel_mode="OBJECT", bevel_object=b)
spline(ob.data, "POLY", wave(1, 3))
write_object(w, "object_with_bevel", ob)

tapers = {
    "line": lambda cu: spline(cu, "POLY", [(0, 0.2, 0), (1, 1, 0), (3, 0.5, 0)]),
    "bezier": lambda cu: spline(cu, "BEZIER", [(0, 1, 0), (1, 0.2, 0), (2, 1.5, 0)], res=4),
    "backwards": lambda cu: spline(cu, "POLY", [(3, 0.2, 0), (0, 1, 0)]),
    "steps": lambda cu: spline(cu, "POLY", [(0, 0.2, 0), (1, 0.2, 0), (1, 1, 0), (2, 1, 0)]),
}
for name, make in tapers.items():
    for mode in ("OVERRIDE", "MULTIPLY", "ADD"):
        for mapped in (False, True):
            t = curve("t", dimensions="2D")
            make(t.data)
            seed += 1
            ob = curve(extrude=0.1, taper_object=t, taper_radius_mode=mode, use_map_taper=mapped, bevel_factor_start=0.13, bevel_factor_end=0.77)
            spline(ob.data, "BEZIER", wave(seed, 4), res=3, radius=rnd(4, 0.5, 2))
            spline(ob.data, "POLY", ring(seed, 4), True, radius=rnd(4, 0.5, 2))
            write_object(w, f"taper_{name}_{mode}_{mapped}".lower(), ob)

# The points of a profile come from Blender here; legacy_edit.py checks how they are made.
for shape in range(5):
    for res in (0, 3, 8):
        for straight, even in ((False, False), (True, False), (False, True)):
            seed += 1
            ob = curve(bevel_mode="PROFILE", bevel_depth=0.2, bevel_resolution=res, extrude=0.1 * (seed % 2), fill_mode=("FULL", "HALF", "FRONT", "BACK")[seed % 4])
            p = ob.data.bevel_profile
            for i in range(shape):
                p.points.add(1 - (i + 1) / (shape + 1), (i + 1) / (shape + 1))
            for q in list(p.points)[1:-1]:
                q.location = rnd(2, 0, 1)
            p.use_sample_straight_edges = straight
            p.use_sample_even_lengths = even
            p.initialize(res + 1)
            bpy.context.view_layer.update()
            spline(ob.data, "POLY", wave(seed, 2))
            write_object(w, f"profile_{shape}_{res}_{straight}_{even}".lower(), ob)
w.close()
