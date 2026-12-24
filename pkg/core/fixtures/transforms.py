# SPDX-License-Identifier: GPL-3.0-or-later
"""World matrices from the real Blender, for pkg/core/depsgraph_tests.blood.

    ~/blender/blender -b --factory-startup -P pkg/core/fixtures/transforms.py
"""
import json
import os
import random

import bpy

random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
rnd = lambda n, s: [random.uniform(-s, s) for _ in range(n)]
modes = ["QUATERNION", "XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX", "AXIS_ANGLE"]
mesh = bpy.data.meshes.new("tri")
mesh.from_pydata([rnd(3, 2) for _ in range(5)], [], [(0, 1, 2)])
objects = []
for i in range(64):
    o = bpy.data.objects.new("o%02d" % i, mesh)
    bpy.context.scene.collection.objects.link(o)
    o.rotation_mode = modes[i % 8]
    o.location, o.rotation_euler, o.scale = rnd(3, 5), rnd(3, 7), rnd(3, 2)
    o.rotation_quaternion, o.rotation_axis_angle = rnd(4, 1), rnd(4, 3)
    if i % 3 == 0:
        o.delta_location, o.delta_rotation_euler, o.delta_scale = rnd(3, 1), rnd(3, 3), rnd(3, 2)
        o.delta_rotation_quaternion = rnd(4, 1)
    if i >= 8:
        o.parent = objects[random.randrange(i)]
        o.parent_type = ["OBJECT", "OBJECT", "VERTEX", "VERTEX_3"][random.randrange(4)]
        o.parent_vertices = [random.randrange(5), 0, 0] if o.parent_type == "VERTEX" else random.sample(range(5), 3)
    objects.append(o)
bpy.context.view_layer.update()
for o in objects[20:40]:
    o.matrix_parent_inverse = o.parent.matrix_world.inverted_safe()
bpy.context.view_layer.update()

NAMES = ["rotation_mode", "location", "rotation_euler", "rotation_quaternion", "rotation_axis_angle", "scale", "delta_location",
         "delta_rotation_euler", "delta_rotation_quaternion", "delta_scale", "parent_type", "parent_vertices"]
plain = lambda v: v if isinstance(v, str) else [x for x in v]
out = {"positions": [list(v.co) for v in mesh.vertices], "objects": []}
for o in objects:
    item = {n: plain(getattr(o, n)) for n in NAMES}
    item["parent"] = objects.index(o.parent) if o.parent else -1
    item["matrix_parent_inverse"] = [list(r) for r in o.matrix_parent_inverse]
    item["matrix_world"] = [list(r) for r in o.matrix_world]
    # What setting matrix_world to the same matrix again makes of the channels.
    back = o.copy()
    back.parent = None
    back.matrix_basis = o.matrix_basis
    item["applied"] = {n: plain(getattr(back, n)) for n in ("location", "rotation_euler", "rotation_quaternion", "rotation_axis_angle", "scale")}
    out["objects"].append(item)
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "transforms.json")
with open(path, "w") as f:
    json.dump(out, f, separators=(",", ":"))
