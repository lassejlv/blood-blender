# SPDX-License-Identifier: GPL-3.0-or-later
"""Records applying one constraint of a stack, and applying the visual transform, on objects and
bones in every rotation mode, with delta transforms."""
import os
import random
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import dump, flat
from constraint_common import *

random.seed(41)
bpy.ops.wm.read_factory_settings(use_empty=True)
layer = bpy.context.view_layer
RANGES = {
    "COPY_LOCATION": {}, "COPY_ROTATION": {}, "COPY_TRANSFORMS": {}, "DAMPED_TRACK": {},
    "LIMIT_LOCATION": {"_x": (-2, 2), "_y": (-2, 2), "_z": (-2, 2)}, "COPY_SCALE": {"power": (0.5, 1.5)},
}


def place(items):
    loc, rot, size = vec(-2, 2), rotation(items[0].rotation_mode), vec(0.5, 1.6)
    for item in items:
        item.location, item.scale = loc, size
        set_rotation(item, rot)


def channels(item, prefix=""):
    if prefix:
        return {"loc": list(item.delta_location), "scale": list(item.delta_scale), "quat": list(item.delta_rotation_quaternion), "eul": list(item.delta_rotation_euler)}
    a = list(item.rotation_axis_angle)
    return {"loc": list(item.location), "scale": list(item.scale), "quat": list(item.rotation_quaternion), "eul": list(item.rotation_euler), "axis": a[1:], "angle": a[0]}


scene, cases = None, []
learn_defaults(link("spare"))
modes = ["QUATERNION", "AXIS_ANGLE"] + ORDERS
raw = []
for i in range(48):
    mother = link("mother")
    aims = [link("aim1"), link("aim2", mode="ZYX")]
    for ob in (mother, *aims):
        place([ob])
    bone = i % 2 == 1
    if bone:
        spec = [{"name": "root"}, {"name": "leaf", "parent": "root", "mode": modes[i // 2 % 8], "connect": i % 4 == 1, "inherit_scale": list(SCALE)[i % 6]}]
        rigs = rig("hero", spec, parent=mother, twins=2)
        place(rigs)
        for name in ("root", "leaf"):
            place([ob.pose.bones[name] for ob in rigs])
        item, twin, name = rigs[0].pose.bones["leaf"], rigs[1], "leaf"
        own = rigs[0]
    else:
        pair = [link("owner", mode=modes[i // 2 % 8], parent=mother if i % 4 else None) for _ in range(2)]
        pair[1].matrix_parent_inverse = pair[0].matrix_parent_inverse
        place(pair)
        d = vec(-1, 1), vec(-1, 1), rotation("QUATERNION"), vec(0.5, 1.5)
        for ob in pair:
            ob.delta_location, ob.delta_rotation_euler, ob.delta_rotation_quaternion, ob.delta_scale = d
        item, twin, name, own = pair[0], pair[1], "", pair[0]
    cons = []
    for k, aim in zip(random.sample(list(RANGES), 2), aims):
        con = item.constraints.new(k)
        if k != "LIMIT_LOCATION":
            con.target = aim
        shuffle(con, RANGES[k])
        con.influence = random.choice([1.0, u(0.2, 0.9)])
        cons.append(con)
    layer.update()
    scene = Scene()
    case = {
        "scene": len(raw), "stack": [settings(c) for c in cons], "owner": scene.target(twin, name),
        "targets": [[scene.target(c.target)] if c.type != "LIMIT_LOCATION" else [] for c in cons],
        "got": flat(own.evaluated_get(layer.depsgraph).pose.bones[name].matrix if name else own.evaluated_get(layer.depsgraph).matrix_world),
        "old": channels(item),
    }
    if not name:
        case["delta"] = channels(item, "delta_")
    layer.objects.active = own
    for ob in bpy.data.objects:
        ob.select_set(ob is own)
    if name:
        bpy.ops.object.mode_set(mode="POSE")
        own.data.bones.active = own.data.bones[name]
        for pb in own.pose.bones:
            pb.select = pb.name == name
    if i % 6 < 3:
        case["apply"] = i // 2 % 2
        assert bpy.ops.constraint.apply(constraint=cons[case["apply"]].name, owner="BONE" if name else "OBJECT") == {"FINISHED"}
    else:
        assert (bpy.ops.pose if name else bpy.ops.object).visual_transform_apply() == {"FINISHED"}
    case["new"] = channels(item)
    if name:
        bpy.ops.object.mode_set(mode="OBJECT")
    raw.append(scene.dump())
    cases.append(case)
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
dump("constraint_apply.json", {"scenes": raw, "cases": cases})
