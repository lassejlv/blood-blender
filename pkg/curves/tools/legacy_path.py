# SPDX-License-Identifier: GPL-3.0-or-later
"""fixtures/legacy_path.txt: meshes bent by the Curve modifier, and objects that follow a path.
fixtures/legacy_handles.txt: Bezier handles before and after Blender calculates them, and curves converted to the
newer type."""
import os
import random
import sys

import mathutils

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fixture_lib import write_curves
from legacy_lib import *

r = random.Random(17)
rnd = lambda n, a, b: [round(r.uniform(a, b), 3) for _ in range(n)]
w = Writer("legacy_path.txt")
AXES = ["POS_X", "POS_Y", "POS_Z", "NEG_X", "NEG_Y", "NEG_Z"]


def matrix(m):
    return [m[c][k] for k in range(4) for c in range(4)]


def path(seed, kind, cyclic, dims="3D", n=5, **props):
    ob = curve(dimensions=dims, **props)
    flat = dims == "2D"
    spline(ob.data, kind, ring(seed, n, flat=flat) if cyclic else wave(seed, n, flat), cyclic, 4, tilt=rnd(n, -1.5, 1.5), radius=rnd(n, 0.4, 2),
           weight=rnd(n, 0.1, 2), order=3 if kind == "NURBS" else None)
    return ob


seed = 0
for kind in ("POLY", "BEZIER", "NURBS"):
    for cyclic in (False, True):
        for dims in ("3D", "2D"):
            for axis in range(6):
                seed += 1
                ob = path(seed, kind, cyclic, dims, use_stretch=seed % 3 == 0, use_deform_bounds=seed % 2 == 0, use_radius=seed % 5 != 0)
                me = bpy.data.meshes.new("m")
                me.from_pydata([tuple(rnd(3, -3, 5)) for _ in range(24)], [], [])
                mo = bpy.data.objects.new("m", me)
                bpy.context.scene.collection.objects.link(mo)
                if seed % 4 > 1:
                    ob.location, ob.rotation_euler, ob.scale = rnd(3, -2, 2), rnd(3, -3, 3), rnd(3, 0.5, 2)
                if seed % 4 > 2:
                    mo.location, mo.rotation_euler, mo.scale = rnd(3, -2, 2), rnd(3, -3, 3), rnd(3, 0.5, 2)
                mod = mo.modifiers.new("c", "CURVE")
                mod.object, mod.deform_axis = ob, AXES[axis]
                weights = []
                if seed % 5 == 1:
                    weights = rnd(24, -0.2, 1)
                    group = mo.vertex_groups.new(name="g")
                    for i, x in enumerate(weights):
                        group.add([i], max(x, 0), "REPLACE")
                    mod.vertex_group = "g"
                    mod.invert_vertex_group = seed % 2 == 0
                    if mod.invert_vertex_group:
                        weights = [np.float32(1) - np.float32(max(x, 0)) for x in weights]
                w.case(f"deform_{kind}_{cyclic}_{dims}_{AXES[axis]}".lower())
                write_curve(w, ob)
                e = evaluated(mo)
                w.i("axis", [axis])
                w.f("curve_matrix", matrix(ob.matrix_world))
                w.f("mesh_matrix", matrix(mo.matrix_world))
                w.f("weights", [max(x, 0) for x in weights])
                w.f("before", [x for v in me.vertices for x in v.co])
                w.f("after", [x for v in e.to_mesh().vertices for x in v.co])

for kind in ("POLY", "BEZIER", "NURBS"):
    for cyclic in (False, True):
        ob = path(seed + 7, kind, cyclic, use_path=True, use_path_follow=True)
        seed += 1
        times = [-0.4, 0, 0.001, 0.1, 0.25, 0.333, 0.5, 0.77, 0.9, 0.999, 1, 1.3]
        out, scaled = [], []
        em = bpy.data.objects.new("e", None)
        bpy.context.scene.collection.objects.link(em)
        con = em.constraints.new("FOLLOW_PATH")
        con.target, con.use_fixed_location, con.use_curve_follow, con.use_curve_radius = ob, True, True, False
        con.forward_axis, con.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"
        for t in times:
            con.offset_factor = t
            con.use_curve_radius = False
            out += matrix(evaluated(em).matrix_world)
            con.use_curve_radius = True
            scaled += matrix(evaluated(em).matrix_world)
        w.case(f"follow_{kind}_{cyclic}".lower())
        write_curve(w, ob)
        w.f("times", times)
        w.f("matrices", out)
        w.f("scaled", scaled)
w.close()

w = Writer("legacy_handles.txt")
for k in range(60):
    n = 2 + k % 6
    ob = curve()
    pts = wave(300 + k, n) if k % 7 else [(0, 0, 0)] * n
    s = spline(ob.data, "BEZIER", pts, k % 2 == 1, 2, handles=random_handles(300 + k, n))
    for p in s.bezier_points:
        p.select_left_handle, p.select_right_handle = r.random() < 0.5, r.random() < 0.5
    s.bezier_points.foreach_set("co", [x + (r.uniform(-0.3, 0.3) if k % 7 else 0) for p in s.bezier_points for x in p.co])
    w.case(f"handles_{k}")
    write_curve(w, ob)
    s.bezier_points[0].co = s.bezier_points[0].co
    w.f("left", [x for p in s.bezier_points for x in p.handle_left])
    w.f("right", [x for p in s.bezier_points for x in p.handle_right])
    w.f("lengths", [s.calc_length(), s.calc_length(resolution=5)])

for k in range(40):
    act = bpy.data.actions.new("a")
    ob = bpy.data.objects.new("o", None)
    ob.animation_data_create().action = act
    n = 2 + k % 6
    y = rnd(n, -2, 2)
    for i in range(n):
        ob.location[0] = y[i]
        ob.keyframe_insert("location", index=0, frame=1 + i * 5 + r.uniform(-2, 2))
    fc = act.layers[0].strips[0].channelbags[0].fcurves[0]
    fc.extrapolation = "LINEAR"
    fc.auto_smoothing = "NONE"
    for i, p in enumerate(fc.keyframe_points):
        kinds = ["FREE", "AUTO", "VECTOR", "ALIGNED", "AUTO_CLAMPED", "AUTO_CLAMPED"]
        p.handle_left_type, p.handle_right_type = r.choice(kinds), r.choice(kinds)
        p.select_left_handle, p.select_right_handle = r.random() < 0.5, r.random() < 0.5
        p.handle_left = (p.co.x - r.uniform(0.5, 2), p.co.y + r.uniform(-1, 1))
        p.handle_right = (p.co.x + r.uniform(0.5, 2), p.co.y + r.uniform(-1, 1))
    keys = {"FREE": 0, "AUTO": 1, "VECTOR": 2, "ALIGNED": 3, "AUTO_CLAMPED": 4}
    w.case(f"animation_{k}")
    w.f("keys", [[*p.handle_left, *p.co, *p.handle_right] for p in fc.keyframe_points])
    w.i("types", [[keys[p.handle_left_type], keys[p.handle_right_type], p.select_left_handle] for p in fc.keyframe_points])
    fc.update()
    w.f("after", [[*p.handle_left, *p.handle_right] for p in fc.keyframe_points])

for twist in ("Z_UP", "MINIMUM", "TANGENT"):
    for k in range(4):
        ob = curve(twist_mode=twist)
        kinds = [("POLY",), ("BEZIER",), ("NURBS", "POLY"), ("POLY", "BEZIER", "NURBS", "BEZIER")][k]
        for i, kind in enumerate(kinds):
            n = 4 + i
            spline(ob.data, kind, wave(400 + 10 * k + i, n), r.random() < 0.5, 3 + i, tilt=rnd(n, -2, 2), radius=rnd(n, 0.3, 2),
                   w=rnd(n, 0.4, 2), handles=random_handles(k, n), order=3, endpoint=r.random() < 0.5)
        w.case(f"convert_{twist}_{k}".lower())
        write_curve(w, ob)
        geometry = bpy.types.GeometrySet.from_evaluated_object(evaluated(ob))
        write_curves(w, geometry.curves, "n_", mask_unused=False)
        w.f("m_co", np.array([v.co for v in evaluated(ob).to_mesh().vertices]))
w.close()
