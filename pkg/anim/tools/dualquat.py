# SPDX-License-Identifier: GPL-3.0-or-later
"""Records vertices moved by an armature modifier with Preserve Volume, which blends the bones as
dual quaternions. Two bones, with and without scale, shear and mirroring."""
import os
import random
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import dump, flat
from mathutils import Matrix, Vector

random.seed(3)
u = random.uniform

cases = []
for n in range(40):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    arm = bpy.data.armatures.new("arm")
    rig = bpy.data.objects.new("rig", arm)
    scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name in ("a", "b"):
        b = arm.edit_bones.new(name)
        b.head = [u(-2, 2) for _ in range(3)]
        b.tail = b.head + Vector([u(-1, 1) for _ in range(3)])
        b.roll = u(-3, 3)
    bpy.ops.object.mode_set(mode="OBJECT")
    points = [[u(-3, 3) for _ in range(3)] for _ in range(6)]
    weights = [[1.0, 0.0], [1.0, 0.0], [0.3, 0.7], [0.3, 0.7], [u(0.1, 1), u(0.1, 1)], [u(0.1, 1), u(0.1, 1)]]
    mesh = bpy.data.meshes.new("points")
    mesh.from_pydata(points, [], [])
    ob = bpy.data.objects.new("points", mesh)
    scene.collection.objects.link(ob)
    for i, name in enumerate(("a", "b")):
        group = ob.vertex_groups.new(name=name)
        for v in range(6):
            if weights[v][i]:
                group.add([v], weights[v][i], "REPLACE")
    mod = ob.modifiers.new("arm", "ARMATURE")
    mod.object = rig
    mod.use_deform_preserve_volume = True
    for i, pb in enumerate(rig.pose.bones):
        m = Matrix.LocRotScale([u(-2, 2) for _ in range(3)], Matrix.Rotation(u(-3, 3), 3, Vector([u(-1, 1) for _ in range(3)])), None)
        kind = n % 5 if i == 0 else n // 5 % 4
        if kind == 1:
            m = m @ Matrix.Diagonal([u(0.3, 2) for _ in range(3)] + [1])
        elif kind == 2:
            m = m @ Matrix.Diagonal([-u(0.5, 2), u(0.5, 2), u(0.5, 2), 1])
        elif kind == 3:
            m = m @ Matrix.Shear("XY", 4, [u(-1, 1), u(-1, 1)])
        pb.rotation_mode = "QUATERNION"
        pb.matrix_basis = m
    graph = bpy.context.evaluated_depsgraph_get()
    pose = rig.evaluated_get(graph).pose.bones
    moved = ob.evaluated_get(graph).data.vertices
    cases.append({
        "rest": [flat(b.bone.matrix_local) for b in pose],
        "deform": [flat(b.matrix_channel) for b in pose],
        "points": points, "weights": weights, "moved": [list(v.co) for v in moved],
    })
dump("dualquat.json", cases)
