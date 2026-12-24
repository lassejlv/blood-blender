# SPDX-License-Identifier: GPL-3.0-or-later
"""Records the Armature constraint on objects and bones: linear and dual quaternion blending,
envelopes, the current or the rest location, B-Bones with both vertex mappings."""
import os
import random
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import dump, flat
from constraint_common import *

random.seed(5)
bpy.ops.wm.read_factory_settings(use_empty=True)
KEYS, FRAMES = [1, 11, 21, 31], [3, 14, 27]

mother = link("mother")
owner = [link("owner", mode="ZXY"), link("owner0", mode="ZXY")]
hero = rig("hero", [{"name": "root"}, {"name": "leaf", "parent": "root"}, {"name": "tied", "parent": "root", "connect": True}], parent=mother, twins=2)
BENDS = [2, 3, 5, 8, 17, 32]
bones = [{"name": "one"}, {"name": "two", "parent": "one"}, {"name": "far", "use_envelope_multiply": True}]
for i, n in enumerate(BENDS):
    bones.append({
        "name": "bend" + str(n), "bbone_segments": n, "bbone_mapping_mode": "STRAIGHT" if i % 3 == 2 else "CURVED",
        "bbone_curveinx": u(-0.6, 0.6), "bbone_curveoutx": u(-0.6, 0.6), "bbone_curveinz": u(-0.6, 0.6), "bbone_curveoutz": u(-0.6, 0.6),
        "bbone_rollin": u(-1, 1), "bbone_rollout": u(-1, 1), "use_envelope_multiply": i % 2 == 1,
    })
aim = [rig("aim", bones)[0], rig("aid", [{"name": "arm"}], mode="YZX", parent=mother)[0]]
NAMES = [(aim[0], b["name"]) for b in bones] + [(aim[1], "arm")]

animate([mother], KEYS)
animate(owner, KEYS, 1.5)
animate(hero, KEYS, 1.0)
for name in ("root", "leaf", "tied"):
    animate([ob.pose.bones[name] for ob in hero], KEYS, 0.5, (0.7, 1.4))
for ob in aim:
    animate([ob], KEYS, 0.7, (0.7, 1.4))
    for b in ob.pose.bones:
        animate([b], KEYS, 0.6, (0.6, 1.5))
for b in aim[0].pose.bones:
    if b.name.startswith("bend"):
        b.bbone_curveinx, b.bbone_curveoutz, b.bbone_rollout = u(-0.6, 0.6), u(-0.6, 0.6), u(-1, 1)

learn_defaults(mother)
layer = bpy.context.view_layer
scenes, cases = [], []
for n, frame in enumerate(FRAMES):
    bpy.context.scene.frame_set(frame)
    scene = Scene()
    for i in range(64):
        name = ["", "root", "leaf", "tied"][i % 4]
        item = hero[0].pose.bones[name] if name else owner[0]
        con = item.constraints.new("ARMATURE")
        con.use_deform_preserve_volume = i // 4 % 2 == 1
        con.use_bone_envelopes = i // 8 % 2 == 1
        con.use_current_location = i // 16 % 2 == 1
        con.owner_space = random.choice(["WORLD", "WORLD", "LOCAL"])
        aims = []
        for ob, bone in random.sample(NAMES, random.choice([1, 2, 3])) if i % 8 < 4 or i >= 32 else [NAMES[3 + (i + n) % 6]]:
            t = con.targets.new()
            t.target, t.subtarget, t.weight = ob, bone, random.choice([0.0, 1.0, u(0, 1), u(0, 1)])
            aims.append(scene.target(ob, bone, t.weight))
        case = {"scene": n, "stack": [settings(con)], "owner": scene.target(hero[1], name) if name else scene.target(owner[1]), "targets": [aims]}
        layer.update()
        assert con.is_valid
        case["got"] = flat(hero[0].evaluated_get(layer.depsgraph).pose.bones[name].matrix if name else owner[0].evaluated_get(layer.depsgraph).matrix_world)
        cases.append(case)
        item.constraints.remove(con)
    scenes.append(scene.dump())
dump("constraint_armature.json", {"scenes": scenes, "cases": cases})
