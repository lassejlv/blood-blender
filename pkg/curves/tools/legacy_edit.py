# SPDX-License-Identifier: GPL-3.0-or-later
"""fixtures/legacy_edit.txt: render resolution, splines turned around, and points along a bevel profile. Start Blender with -t 8,
the number of threads from which the order of edges stays the same."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from legacy_lib import *

r = random.Random(23)
rnd = lambda n, a, b: [round(r.uniform(a, b), 3) for _ in range(n)]
w = Writer("legacy_edit.txt")

for k in range(9):
    kind = ("POLY", "BEZIER", "NURBS")[k % 3]
    ob = curve(dimensions="2D" if k % 4 == 3 else "3D", extrude=0.1 * (k % 2), bevel_depth=0.05 * (k % 2), bevel_resolution=0,
               render_resolution_u=(0, 5)[k > 2], twist_smooth=1)
    ob.data.fill_mode = "BOTH" if k % 4 == 3 else "FULL"
    spline(ob.data, kind, ring(k, 4, flat=k % 4 == 3), True, 2)
    spline(ob.data, kind, wave(k, 3, k % 4 == 3), False, 3)
    w.case(f"render_{k}")
    write_curve(w, ob)
    # the object itself, not the evaluated one: Blender then takes the render settings
    write_mesh(w, ob.to_mesh())
    ob.to_mesh_clear()
# 1000 faces: from here on the order of the edges depends on the number of threads
ob = curve(extrude=1)
spline(ob.data, "POLY", [(i, i % 3, 0) for i in range(1001)])
w.case("many_faces")
write_curve(w, ob)
write_mesh(w, ob.to_mesh())
ob.to_mesh_clear()
bpy.ops.surface.primitive_nurbs_surface_sphere_add()
ob = bpy.context.active_object
ob.data.splines[0].resolution_u = ob.data.splines[0].resolution_v = 1
ob.data.render_resolution_u, ob.data.render_resolution_v = 2, 3
w.case("render_surface")
write_curve(w, ob)
write_mesh(w, ob.to_mesh())
ob.to_mesh_clear()

for k in range(18):
    kind = ("POLY", "BEZIER", "NURBS")[k % 3]
    n = 1 + k // 3 + (kind != "BEZIER")
    ob = curve(extrude=0.1)
    s = spline(ob.data, kind, wave(k, n), False, 2, tilt=rnd(n, -2, 2), radius=rnd(n, 0.3, 2), order=min(4, max(2, n)), endpoint=k % 2 == 0,
               w=rnd(n, 0.5, 2) if kind == "NURBS" else None, **({"handles": random_handles(k, n)} if kind == "BEZIER" else {}))
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.curve.select_all(action="SELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    w.case(f"turn_{k}")
    write_curve(w, ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.curve.switch_direction()
    bpy.ops.object.mode_set(mode="OBJECT")
    write_splines(w, ob.data, "after_")
    e = evaluated(ob)
    write_mesh(w, e.to_mesh())
    e.to_mesh_clear()

# Choosing a preset from Python leaves the points as they are, so the shapes are built from points.
for k in range(40):
    ob = curve(bevel_mode="PROFILE")
    p = ob.data.bevel_profile
    n = 2 + k % 9
    for i in range(1, n - 1):
        p.points.add(1 - i / (n - 1), i / (n - 1))
    assert len(p.points) == n
    kinds = [r.choice(["AUTO", "VECTOR"]) for _ in range(n)] if k % 4 else ["VECTOR"] * n
    for i, q in enumerate(p.points):
        for other in p.points:
            other.select = other == q
        q.handle_type_1 = kinds[i]
    for i, q in enumerate(p.points):
        if 0 < i < n - 1:
            q.location = rnd(2, 0, 1)
    frozen = -1
    if k % 5 == 4:
        # a free handle keeps the place it had when it was automatic
        p.initialize(1)
        frozen = r.randrange(n)
        for i, other in enumerate(p.points):
            other.select = i == frozen
        p.points[frozen].handle_type_1 = "FREE"
    before = [x for q in p.points for x in q.location]
    if frozen >= 0:
        for i, q in enumerate(p.points):
            if 0 < i < n - 1 and i != frozen:
                q.location = rnd(2, 0, 1)
    p.use_sample_straight_edges = k % 3 == 1
    p.use_sample_even_lengths = k % 3 == 2
    segments = r.choice([1, 2, 3, 5, 8, 14, 31])
    p.initialize(segments)
    w.case(f"profile_{k}")
    w.i("profile_set", [segments, p.use_sample_straight_edges, p.use_sample_even_lengths, frozen])
    w.i("kinds", [HANDLE[x] for x in kinds])
    w.f("before", before)
    w.f("path", [x for q in p.points for x in q.location])
    # the last one is not written when lengths are even
    w.f("segments", [x for q in list(p.segments)[:segments] for x in q.location])
    parts = [0, 0.05, 0.2, 0.37, 0.5, 0.75, 0.99, 1]
    w.f("parts", parts)
    w.f("at", [x for t in parts for x in p.evaluate(t)])
w.close()
