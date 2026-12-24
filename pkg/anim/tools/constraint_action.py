# SPDX-License-Identifier: GPL-3.0-or-later
"""Records the constraints that read something else than a transform: Action, Geometry Attribute and
Transform Cache. An action has two linear keys for each channel, so that the test can sample it
at the time it worked out. The matrix in the cache is what an object without a parent gets."""
import os
import random
import sys
import tempfile

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import dump, flat
from constraint_common import *

random.seed(31)
bpy.ops.wm.read_factory_settings(use_empty=True)
layer = bpy.context.view_layer
KEYS, FRAMES = [1, 11, 21, 31], [2, 13, 25]

mother = link("mother")
free = [link("free", mode="YXZ"), link("free0", mode="YXZ")]
turned = [link("turned", mode="QUATERNION", parent=mother), link("turned0", mode="QUATERNION")]
turned[1].parent, turned[1].matrix_parent_inverse = mother, turned[0].matrix_parent_inverse
hero = rig("hero", [{"name": "root"}, {"name": "leaf", "parent": "root", "mode": "ZXY"}], mode="XZY", parent=mother, twins=2)
other = rig("other", [{"name": "one"}, {"name": "two", "parent": "one"}])[0]
target, custom = link("target", mode="ZYX"), link("custom")
for item in (free, turned, hero, [mother], [other], [target], [custom]):
    animate(item, KEYS)
for name in ("root", "leaf"):
    animate([ob.pose.bones[name] for ob in hero], KEYS, 0.7, (0.7, 1.4))
for b in other.pose.bones:
    animate([b], KEYS, 0.7, (0.7, 1.4))


def make_action(owner, start, end):
    """Two linear keys on the object and its bones, in a new action."""
    keep = owner.animation_data.action, owner.animation_data.action_slot
    action = bpy.data.actions.new("act")
    owner.animation_data.action = action
    out = {}
    for item in [owner] + (list(owner.pose.bones) if owner.pose else []):
        rows = {"rotmode": MODES[item.rotation_mode], "keys": []}
        a, r, b = [vec(-1, 1) for _ in range(2)], [rotation(item.rotation_mode) for _ in range(2)], [vec(0.5, 1.6) for _ in range(2)]
        for i, f in enumerate((start, end)):
            item.location, item.scale = a[i], b[i]
            path = set_rotation(item, r[i])
            for p in ("location", path, "scale"):
                item.keyframe_insert(p, frame=f)
            rows["keys"].append([list(item.location), list(getattr(item, path)), list(item.scale)])
        out["" if item is owner else item.name] = rows
    for c in action.layers[0].strips[0].channelbags[0].fcurves:
        for k in c.keyframe_points:
            k.interpolation = "LINEAR"
    slot = owner.animation_data.action_slot
    owner.animation_data.action, owner.animation_data.action_slot = keep
    return action, slot, out


ranges = [(3, 40), (50, 10), (-5, 5)]
actions = {ob.name: [make_action(ob, min(r), max(r)) for r in ranges] for ob in (free[0], turned[0], hero[0])}

learn_defaults(custom)
scenes, cases, attributes, caches = [], [], [], []


def pose_or_world(ob, name):
    e = ob.evaluated_get(layer.depsgraph)
    return flat(e.pose.bones[name].matrix if name else e.matrix_world)


for n, frame in enumerate(FRAMES):
    bpy.context.scene.frame_set(frame)
    scene = Scene()
    for i in range(72):
        pair, name = [(free, ""), (turned, ""), (hero, "root"), (hero, "leaf")][i % 4]
        item = pair[0].pose.bones[name] if name else pair[0]
        con = item.constraints.new("ACTION")
        k = random.randrange(3)
        con.action, con.action_slot, rows = actions[pair[0].name][k]
        aim = [(target, ""), (other, "two"), (mother, "")][i % 3]
        con.target, con.subtarget = aim
        shuffle(con, {}, ("frame_start", "frame_end"))
        con.use_eval_time = i % 9 == 8
        con.eval_time = u(0, 1)
        con.frame_start, con.frame_end = ranges[k]
        channel = con.transform_channel
        wide = 180 if "ROT" in channel else 3 if "LOC" in channel else 2
        con.min, con.max = (u(-wide, wide), u(-wide, wide)) if "SCALE" not in channel else (u(0, 1), u(1, 2))
        if i % 24 == 5:
            con.max = con.min
        con.owner_space = random.choice(["WORLD", "LOCAL", "CUSTOM"] + (["POSE", "LOCAL_WITH_PARENT"] if name else []))
        con.target_space = random.choice(["WORLD", "LOCAL", "CUSTOM"] + (["POSE", "LOCAL_WITH_PARENT", "LOCAL_OWNER_ORIENT"] if aim[1] else []))
        con.space_object = custom
        if not name:
            con.use_bone_object_action = False
        case = {
            "scene": n, "stack": [settings(con)], "owner": scene.target(pair[1], name), "targets": [[scene.target(*aim)]],
            "space": scene.target(custom), "range": sorted(ranges[k]), "action": rows["" if con.use_bone_object_action else name],
        }
        layer.update()
        assert con.is_valid
        case["got"] = pose_or_world(pair[0], name)
        cases.append(case)
        item.constraints.remove(con)

    if n == 0:
        mesh = bpy.data.meshes.new("cloud")
        mesh.from_pydata([vec(-2, 2) for _ in range(5)], [], [])
        for kind in ("FLOAT_VECTOR", "QUATERNION", "FLOAT4X4"):
            a = mesh.attributes.new(kind.lower(), kind, "POINT")
            for d in a.data:
                if kind == "FLOAT_VECTOR":
                    d.vector = vec(-2, 2)
                elif kind == "QUATERNION":
                    d.value = vec(-1, 1, 4)
                else:
                    d.value = Matrix.LocRotScale(vec(-2, 2), rotation("QUATERNION"), vec(0.5, 1.5)) @ Matrix.Shear("XY", 4, vec(-0.5, 0.5, 2))
        cloud = link("cloud", mesh)
        animate([cloud], KEYS)
        layer.update()
    for i in range(54):
        pair, name = [(free, ""), (turned, ""), (hero, "leaf")][i % 3]
        item = pair[0].pose.bones[name] if name else pair[0]
        con = item.constraints.new("GEOMETRY_ATTRIBUTE")
        con.target = cloud
        shuffle(con, {"sample_index": (-1, 6)}, ("domain",))
        con.data_type = ["VECTOR", "QUATERNION", "FLOAT4X4"][i // 3 % 3]
        con.attribute_name = {"VECTOR": "float_vector", "QUATERNION": "quaternion", "FLOAT4X4": "float4x4"}[con.data_type]
        con.owner_space = random.choice(["WORLD", "LOCAL"])
        if i % 5 == 0:
            con.influence = 0.4
        d = mesh.attributes[con.attribute_name].data[min(max(con.sample_index, 0), 4)]
        sample = list(d.vector) if con.data_type == "VECTOR" else list(d.value) if con.data_type == "QUATERNION" else flat(d.value)
        case = {"scene": n, "stack": [settings(con)], "owner": scene.target(pair[1], name), "targets": [[scene.target(cloud)]], "sample": sample}
        layer.update()
        assert con.is_valid
        case["got"] = pose_or_world(pair[0], name)
        attributes.append(case)
        item.constraints.remove(con)
    scenes.append(scene)

path = os.path.join(tempfile.mkdtemp(), "cache.usdc")
for ob in bpy.data.objects:
    ob.select_set(ob is target)
bpy.context.view_layer.objects.active = target
bpy.ops.wm.usd_export(filepath=path, selected_objects_only=True, export_animation=True, root_prim_path="")
before = set(bpy.data.cache_files)
bpy.ops.wm.usd_import(filepath=path, set_frame_range=False)
cache = (set(bpy.data.cache_files) - before).pop()
prim = [c.object_path for ob in bpy.data.objects for c in ob.constraints if c.type == "TRANSFORM_CACHE"][0]
plain = link("plain")
con = plain.constraints.new("TRANSFORM_CACHE")
con.cache_file, con.object_path = cache, prim
for n, frame in enumerate(FRAMES):
    bpy.context.scene.frame_set(frame)
    scene = scenes[n]
    scene.graph = layer.depsgraph
    for i in range(6):
        pair, name = [(free, ""), (turned, "")][i % 2]
        con = pair[0].constraints.new("TRANSFORM_CACHE")
        con.cache_file, con.object_path = cache, prim
        con.owner_space = ["WORLD", "LOCAL"][i // 2 % 2]
        con.influence = [1.0, 0.7][i // 4]
        layer.update()
        assert con.is_valid
        caches.append({
            "scene": n, "stack": [settings(con)], "owner": scene.target(pair[1], name), "targets": [[]],
            "cached": flat(plain.evaluated_get(layer.depsgraph).matrix_world), "got": pose_or_world(pair[0], name),
        })
        pair[0].constraints.remove(con)
dump("constraint_action.json", {"scenes": [s.dump() for s in scenes], "actions": cases, "attributes": attributes, "caches": caches})
