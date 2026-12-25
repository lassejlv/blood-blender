# SPDX-License-Identifier: GPL-3.0-or-later
"""Records Follow Path and Clamp To on animated curves of every kind of twist. Poly splines are
given by their points, Bezier and closed NURBS splines by the points of the mesh Blender makes of
them. (Those of an open NURBS spline are not quite the ones its path has.)"""
import os
import random
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import dump, flat
from constraint_common import *

random.seed(8)
bpy.ops.wm.read_factory_settings(use_empty=True)
layer = bpy.context.view_layer
owner = [link("owner", mode="YXZ"), link("owner0", mode="YXZ")]
custom = link("custom")
KEYS = [1, 11, 21, 31]
for item in (owner, [custom]):
    animate(item, KEYS)

curves = []
for i in range(15):
    data = bpy.data.curves.new("path", "CURVE")
    data.dimensions = "2D" if i in (5, 6, 12) else "3D"
    data.twist_mode = ["MINIMUM", "Z_UP", "TANGENT"][i % 3]
    data.twist_smooth = 0 if i % 4 else 0.35
    data.path_duration = random.randint(20, 90)
    data.use_path_clamp = i % 2 == 0
    data.use_path_follow = data.use_path = True
    kind = "POLY" if i < 9 or i == 13 else ("BEZIER" if i < 11 or i == 14 else "NURBS")
    spline = data.splines.new(kind)
    points = [2, 3, 5, 6, 4, 5, 6, 9, 3, 4, 3, 5, 4, 2, 4][i]
    spline.use_cyclic_u = i in (3, 4, 6, 8, 10, 11, 12, 13)
    if kind == "BEZIER":
        spline.bezier_points.add(points - 1)
        for p in spline.bezier_points:
            p.co = vec(-2, 2)
            p.handle_left_type = p.handle_right_type = "AUTO"
            p.radius = 1
    else:
        spline.points.add(points - 1)
        for p in spline.points:
            p.co = vec(-2, 2) + [1]
            if kind == "POLY":
                p.tilt = u(-2, 2)
                p.radius = u(0.3, 2)
        if i == 7:
            spline.points[4].co = spline.points[3].co
            spline.points[5].co = spline.points[3].co
        if i == 6:
            spline.points[0].co = spline.points[5].co
    if kind == "NURBS":
        spline.order_u = 3
        spline.use_endpoint_u = not spline.use_cyclic_u
    spline.resolution_u = 6
    ob = link("curve" + str(i), data, mode=ORDERS[i % 6])
    animate([ob], KEYS)
    for f in KEYS:
        data.eval_time = u(-20, 120)
        data.keyframe_insert("eval_time", frame=f)
    curves.append(ob)

learn_defaults(custom)


def describe(ob, graph):
    e = ob.evaluated_get(graph)
    data, spline = e.data, e.data.splines[0]
    rec = {
        "cyclic": spline.use_cyclic_u, "flat": data.dimensions == "2D", "twist": ["MINIMUM", "Z_UP", "TANGENT"].index(data.twist_mode),
        "smooth": data.twist_smooth, "resolution": spline.resolution_u, "eval_time": data.eval_time, "duration": data.path_duration,
        "clamp": data.use_path_clamp, "min": [min(c[k] for c in e.bound_box) for k in range(3)], "max": [max(c[k] for c in e.bound_box) for k in range(3)],
    }
    if spline.type == "POLY":
        rec["points"] = [[*p.co[:3], p.tilt, p.radius] for p in spline.points]
    else:
        mesh = e.to_mesh()
        rec["points"] = [[*v.co, 0, 1] for v in mesh.vertices]
        if spline.type == "BEZIER" and spline.use_cyclic_u:
            # The path of a closed Bezier spline starts at its last control point.
            rec["points"] = rec["points"][-spline.resolution_u:] + rec["points"][:-spline.resolution_u]
        if spline.type == "BEZIER" and not spline.use_cyclic_u:
            a, b = spline.bezier_points[0], spline.bezier_points[-1]
            rec["start"] = list((a.handle_right - a.co).normalized())
            rec["end"] = list((b.co - b.handle_left).normalized())
            if data.twist_mode == "TANGENT":
                rec["bezier"] = [[*p.handle_left, *p.co, *p.handle_right] for p in spline.bezier_points]
        e.to_mesh_clear()
    return rec


scenes, cases = [], []
for n, frame in enumerate([5, 17, 28]):
    bpy.context.scene.frame_set(frame)
    scene = Scene()
    paths = [describe(ob, layer.depsgraph) for ob in curves]
    for i, ob in enumerate(curves):
        for k in range(8):
            con = owner[0].constraints.new("FOLLOW_PATH" if k < 6 else "CLAMP_TO")
            con.target = ob
            con.owner_space = random.choice(["WORLD", "CUSTOM", "LOCAL"])
            # Blender turns these constraints off when the custom space is anything but a curve.
            con.space_object = curves[1]
            shuffle(con, {"offset": (-60, 60), "offset_factor": (-0.4, 1.4)})
            if k < 6:
                con.use_fixed_location = k < 4
                con.use_curve_follow = k != 5
                while con.forward_axis[-1] == con.up_axis[-1]:
                    con.up_axis = random.choice(["UP_X", "UP_Y", "UP_Z"])
                if k in (0, 1):
                    con.offset_factor = [0.0, 1.0][k]
            case = {
                "scene": n, "path": i, "stack": [settings(con)], "owner": scene.target(owner[1]), "targets": [[scene.target(ob)]],
                "space": scene.target(curves[1]),
            }
            layer.update()
            assert con.is_valid
            case["got"] = flat(owner[0].evaluated_get(layer.depsgraph).matrix_world)
            cases.append(case)
            owner[0].constraints.remove(con)
    scenes.append(scene.dump() | {"paths": paths})
dump("constraint_path.json", {"scenes": scenes, "cases": cases})
