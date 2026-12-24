# SPDX-License-Identifier: GPL-3.0-or-later
"""Records Spline IK with every scale mode and option on poly and Bezier curves.

On a cyclic curve Blender reads past the end of the points when a bone that keeps its length is
expected to end in the closing segment (`position_tail_on_spline` starts at `bevpoints + nr`), and what
it finds there is chance. So the loops here are longer than the chains.
"""
import math
import os
import random
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import dump, flat
from ik_rig import add_object, bones_of, channels_of, fresh_scene, flat43, matrices_of, quat, random_rig

rng = random.Random(21)
Y_MODES = {"NONE": "None", "FIT_CURVE": "FitCurve", "BONE_ORIGINAL": "BoneOriginal"}
XZ_MODES = {"NONE": "None", "BONE_ORIGINAL": "BoneOriginal", "INVERSE_PRESERVE": "InverseScale", "VOLUME_PRESERVE": "VolumePreserve"}


def make_curve(kind, size, cyclic):
    data = bpy.data.curves.new("Path", "CURVE")
    data.dimensions = "3D"
    data.resolution_u = 5
    spline = data.splines.new(kind)
    count = 5 if kind != "POLY" else (8 if cyclic else rng.choice([2, 3, 8, 14]))
    if kind == "BEZIER":
        spline.bezier_points.add(count - 1)
    else:
        spline.points.add(count - 1)
    phase = rng.uniform(0, 6)
    for i in range(count):
        t = i / count * 4 + phase
        if cyclic:
            t = i / count * 2 * math.pi
        at = Vector((math.sin(t), math.cos(t) * 0.7, (0 if cyclic else i / count) + rng.uniform(-0.1, 0.1))) * size
        if kind == "BEZIER":
            p = spline.bezier_points[i]
            p.co = at
            p.handle_left_type = p.handle_right_type = "AUTO"
        else:
            p = spline.points[i]
            p.co = (*at, 1)
        if kind == "POLY":
            p.radius = rng.uniform(0.4, 2)
    spline.use_cyclic_u = cyclic
    return add_object("Path", data)


def path_of(ob):
    """The points Blender runs the path through. A mesh of the curve without a bevel has the same ones."""
    spline = ob.data.splines[0]
    if spline.type == "POLY":
        points, radii = [list(p.co[:3]) for p in spline.points], [p.radius for p in spline.points]
    else:
        got = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        points = [list(v.co) for v in got.to_mesh().vertices]
        radii = [1.0] * len(points)
        if spline.use_cyclic_u:
            # The path starts at the last control point.
            points = points[-spline.resolution_u:] + points[:-spline.resolution_u]
    return {"points": points, "radii": radii, "cyclic": spline.use_cyclic_u, "matrix": flat(ob.matrix_world)}


cases = []
for n in range(90):
    fresh_scene()
    count = [1, 2, 3, 5, 6, 12][n % 6]
    cyclic = n % 9 in (4, 8)
    ob = random_rig(rng, count, n % 10 == 9)
    if n % 3 == 1:
        ob.location = [rng.uniform(-1, 1) for _ in range(3)]
        ob.rotation_quaternion = quat(rng)
    for p in ob.pose.bones:
        p.rotation_mode = "QUATERNION"
        p.rotation_quaternion = quat(rng, 0.3)
        if n % 2:
            # Scale adds up along the chain.
            p.scale = [rng.uniform(*((0.95, 1.05) if cyclic else (0.6, 1.6))) for _ in range(3)]
    size = sum(p.bone.length for p in ob.pose.bones) * (0.9 if cyclic else rng.choice([0.15, 0.25, 0.5]))
    curve = make_curve("BEZIER" if n % 4 == 2 else "POLY", size, cyclic)
    if n % 5 != 4:
        curve.location = [rng.uniform(-0.5, 0.5) for _ in range(3)]
        curve.rotation_quaternion = quat(rng)
        curve.scale = [rng.uniform(0.7, 1.5)] * 3
    tip = count - 1 if n % 7 else rng.randrange(count)
    con = ob.pose.bones[tip].constraints.new("SPLINE_IK")
    con.target = curve
    con.chain_count = count if n % 5 else rng.randint(1, count)
    con.y_scale_mode = list(Y_MODES)[n % 3]
    con.xz_scale_mode = list(XZ_MODES)[n // 3 % 4]
    con.use_original_scale = n % 8 < 4
    con.use_curve_radius = n % 7 < 4
    con.use_even_divisions = n % 4 == 1
    con.use_chain_offset = n % 11 == 5
    con.bulge = rng.uniform(0, 3)
    con.use_bulge_max = n % 5 < 3
    con.use_bulge_min = n % 5 > 1
    con.bulge_max = rng.uniform(1, 1.6)
    con.bulge_min = rng.uniform(0.3, 1)
    con.bulge_smooth = rng.uniform(0, 1)
    con.influence = 1.0 if n % 6 != 5 else rng.uniform(0.1, 1)
    con.mute = n % 47 == 46
    bpy.context.view_layer.update()
    cases.append({
        "bones": bones_of(ob), "channels": channels_of(ob), "armature": flat(ob.matrix_world), "curve": path_of(curve),
        "constraint": {
            "bone": tip, "enabled": not con.mute, "influence": con.influence, "chain_count": con.chain_count,
            "y_scale": Y_MODES[con.y_scale_mode], "xz_scale": XZ_MODES[con.xz_scale_mode],
            "use_original_scale": con.use_original_scale, "use_curve_radius": con.use_curve_radius,
            "use_even_divisions": con.use_even_divisions, "use_chain_offset": con.use_chain_offset,
            "bulge": con.bulge, "bulge_min": con.bulge_min, "bulge_max": con.bulge_max,
            "bulge_smooth": con.bulge_smooth, "use_bulge_min": con.use_bulge_min, "use_bulge_max": con.use_bulge_max,
        },
        "pose": matrices_of(ob),
    })
dump("splineik.json", cases)
