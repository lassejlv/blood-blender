# SPDX-License-Identifier: GPL-3.0-or-later
"""Records meshes deformed by armatures over a few frames, their crazy-space matrices, and bone envelopes."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from common import dump, flat
from mathutils import Matrix, Vector

random.seed(5)
from armature_rig import *

COUNT = 40
cases = []
for n in range(20):
    clear()
    rig = new_rig(8, connect=0.6, root=0.1)
    arm = rig.data
    if n % 4 == 3:
        random_flags(arm)
    for b in arm.bones:
        b.use_deform = u(0, 1) > 0.12
        b.use_envelope_multiply = n % 5 == 2 and u(0, 1) < 0.6
        if n % 2:
            b.bbone_segments = random.choice([1, 3, 6])
            b.bbone_mapping_mode = random.choice(["CURVED", "STRAIGHT"])
            b.bbone_curveinx = u(-0.2, 0.2)
    mesh = bpy.data.meshes.new("points")
    where = []
    for i in range(COUNT):
        b = random.choice(arm.bones)
        where.append(b.head_local.lerp(b.tail_local, u(-0.1, 1.1)) + Vector(vec(0.25)))
    mesh.from_pydata(where, [], [])
    ob = new_object("points", mesh)
    if n % 3 == 1:
        ob.matrix_world, rig.matrix_world = matrix(1), matrix(1)
        inverse = ob.matrix_world.inverted() @ rig.matrix_world
        for v in mesh.vertices:
            v.co = inverse @ v.co
    names = [b.name for b in arm.bones] + ["other", "mask"]
    random.shuffle(names)
    groups = [ob.vertex_groups.new(name=name) for name in names]
    for i in range(COUNT):
        if n % 5 == 1 and i % 3 == 0:
            continue
        for g in random.sample(groups, random.choice([1, 2, 3, 5])):
            if g.name != "mask":
                g.add([i], u(0, 1) if i % 7 else 0.0, "REPLACE")
        if u(0, 1) < 0.8:
            ob.vertex_groups["mask"].add([i], random.choice([0.0, 1.0, u(0, 1)]), "REPLACE")
    mods = []
    for k in range(2 if n >= 14 else 1):
        mod = ob.modifiers.new("armature", "ARMATURE")
        mod.object = rig
        mod.use_deform_preserve_volume = (n // 2 + k) % 2 == 1
        mod.use_vertex_groups = n % 10 != 6
        mod.use_bone_envelopes = n % 5 in (1, 2) or n % 10 == 6
        if n % 4 == 2 or k == 1:
            mod.vertex_group = "mask"
            mod.invert_vertex_group = n % 8 == 2 or n % 3 == 0
        mod.use_multi_modifier = k == 1
        mods.append(mod)
    frames = []
    for f in range(2):
        random_pose(rig, loc=0.2, low=0.6 if n % 3 else 1.0, high=1.5 if n % 3 else 1.0)
        got = evaluated(ob)
        frame = {"channels": [channel(p) for p in rig.pose.bones], "co": [x for v in got.data.vertices for x in v.co], "turns": []}
        if len(mods) == 1:
            ob.crazyspace_eval(bpy.context.evaluated_depsgraph_get(), bpy.context.scene)
            for i in range(0, COUNT, 2):
                for a in range(3):
                    frame["turns"] += list(ob.crazyspace_displacement_to_deformed(vertex_index=i, displacement=Matrix.Identity(3)[a]))
            ob.crazyspace_eval_clear()
        frames.append(frame)
    offsets, group_list, weights = [0], [], []
    for v in mesh.vertices:
        for g in v.groups:
            group_list.append(g.group)
            weights.append(g.weight)
        offsets.append(len(weights))
    cases.append({"bones": bones(arm), "names": names, "co": [x for v in mesh.vertices for x in v.co], "offsets": offsets, "groups": group_list, "weights": weights,
                  "mods": [{"volume": m.use_deform_preserve_volume, "groups": m.use_vertex_groups, "envelopes": m.use_bone_envelopes,
                            "mask": names.index("mask") if m.vertex_group else -1, "invert": m.invert_vertex_group, "multi": m.use_multi_modifier} for m in mods],
                  "rig_world": flat(rig.matrix_world), "world": flat(ob.matrix_world), "frames": frames})

clear()
rig = new_rig(12)
envelopes = []
for i in range(120):
    b = rig.data.bones[i % 12]
    p = b.head_local.lerp(b.tail_local, u(-0.5, 1.5)) + Vector(vec(0.6))
    if i % 24 == 23:
        b.envelope_distance = 0
    envelopes.append({"p": list(p), "head": list(b.head_local), "tail": list(b.tail_local), "r": [b.head_radius, b.tail_radius, b.envelope_distance],
                      "factor": b.evaluate_envelope(p)})
dump("deform.json", {"cases": cases, "envelopes": envelopes})
