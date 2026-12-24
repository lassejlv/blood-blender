# SPDX-License-Identifier: GPL-3.0-or-later
"""Records evaluated poses, conversions between bone and pose space, rotation modes and pose blending."""
import itertools
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from common import dump, flat
from mathutils import Matrix, Vector

random.seed(3)
from armature_rig import *

clear()

ob = new_rig(1)
b = ob.data.bones[0]
spaces = []
for n, (scale, turn, local, parented) in enumerate(itertools.product(INHERIT, (True, False), (True, False), (True, True, False))):
    b.inherit_scale, b.use_inherit_rotation, b.use_local_location = scale, turn, local
    rest, parent, m = matrix(), matrix(), matrix(shear=0.3)
    pose = matrix(shear=0.5) if n % 9 else matrix(0) @ Matrix.Diagonal((1, 0, 1, 1))
    extra = {"parent_matrix": pose, "parent_matrix_local": parent} if parented else {}
    out = b.convert_local_to_pose(m, rest, **extra)
    back = b.convert_local_to_pose(m, rest, invert=True, **extra)
    spaces.append({"scale": INHERIT.index(scale), "turn": turn, "local": local, "parented": parented,
                   "m": flat(m), "rest": flat(rest), "parent": flat(parent), "pose": flat(pose), "out": flat(out), "back": flat(back)})

rigs = []
for n in range(8):
    clear()
    ob = new_rig(12, connect=0.3)
    random_flags(ob.data)
    frames = []
    for f in range(2):
        random_pose(ob, low=0.5 if n % 2 else -1.5)
        got = evaluated(ob)
        frames.append({"channels": [channel(p) for p in ob.pose.bones], "results": [result(p) for p in got.pose.bones]})
    sets = []
    for p in list(ob.pose.bones)[::3]:
        m = matrix(shear=0.2 if n % 3 == 0 else 0)
        bpy.context.view_layer.update()
        p.matrix = m
        sets.append({"at": ob.pose.bones.find(p.name), "m": flat(m), "after": channel(p)})
    rigs.append({"bones": bones(ob.data), "frames": frames, "sets": sets})

clear()
ob = new_rig(3)
p = ob.pose.bones[0]
modes = []
for old, new in itertools.product(range(8), range(8)):
    p.rotation_mode = MODES[old]
    random_pose_values = channel(p)
    p.rotation_quaternion = vec(1, 4)
    p.rotation_euler = vec(4)
    p.rotation_axis_angle = [u(-4, 4)] + (vec() if old + new != 9 else [0.0, 0.0, 0.0])
    before = channel(p)
    p.rotation_mode = MODES[new]
    modes.append({"before": before, "after": channel(p)})

basis = []
for n in range(32):
    p.rotation_mode = MODES[n % 8]
    p.rotation_quaternion, p.rotation_euler, p.rotation_axis_angle = vec(1, 4), vec(4), [u(-4, 4)] + vec()
    p.location, p.scale = vec(2), vec(2)
    before = channel(p)
    m0 = flat(p.matrix_basis)
    m = matrix(shear=0.3)
    if n % 5 == 4:
        m = m @ Matrix.Diagonal((-1, 1, 1, 1))
    p.matrix_basis = m
    basis.append({"before": before, "matrix": m0, "m": flat(m), "after": channel(p)})

held = []
clear()
ob = new_rig(8, connect=0)
random_flags(ob.data)
empty = new_object("empty", None)
empty.parent, empty.parent_type = ob, "BONE"
for i in range(16):
    bone_ = ob.data.bones[i % 8]
    bone_.use_relative_parent = i % 3 == 1
    random_pose(ob)
    empty.parent_bone = bone_.name
    if hasattr(empty, "parent_bone_head_tail_factor"):
        empty.parent_bone_head_tail_factor = u(0, 1)
    along = getattr(empty, "parent_bone_head_tail_factor", 1.0)
    got = evaluated(ob)
    held.append({"at": i % 8, "relative": i % 3 == 1, "along": along, "matrix": flat(got.pose.bones[i % 8].matrix), "chan": flat(got.pose.bones[i % 8].matrix_channel),
                 "length": bone_.length, "world": flat(empty.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world)})

snaps = {"bones": bones(ob.data), "channels": [], "cases": []}
random_pose(ob)
ob.matrix_world = matrix(2.0)
bpy.context.view_layer.objects.active = ob
bpy.ops.object.mode_set(mode="POSE")
for p in ob.pose.bones:
    p.lock_location = [u(0, 1) < 0.4 for _ in range(3)]
snaps["channels"] = [channel(p) for p in ob.pose.bones]
snaps["world"] = flat(ob.matrix_world)
window = bpy.context.window_manager.windows[0]
area = window.screen.areas[0]
area.type = "VIEW_3D"
region = next(r for r in area.regions if r.type == "WINDOW")
for p in ob.pose.bones:
    bpy.context.view_layer.update()
    old = p.location.copy()
    for q in ob.pose.bones:
        q.select = q == p
    cursor = Vector(vec(3))
    bpy.context.scene.cursor.location = cursor
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.view3d.snap_selected_to_cursor(use_offset=False)
    snaps["cases"].append({"cursor": list(cursor), "locks": sum(int(v) << i for i, v in enumerate(p.lock_location)), "loc": list(p.location)})
    p.location = old
bpy.ops.object.mode_set(mode="OBJECT")

blends = []
clear()
ob = new_rig(4, connect=0)
PATHS = [("location", 3), ("scale", 3), ("rotation_quaternion", 4), ("rotation_euler", 3), ("rotation_axis_angle", 4), ("bbone_rollin", 1)]
for n in range(48):
    p = ob.pose.bones[n % 4]
    random_pose(ob)
    p.rotation_mode = MODES[n % 8]
    p.bbone_rollin = u(-1, 1)
    before = channel(p)
    action = bpy.data.actions.new("pose")
    slot = action.slots.new("OBJECT", ob.name)
    strip = action.layers.new("layer").strips.new(type="KEYFRAME")
    curves = strip.channelbag(slot, ensure=True).fcurves
    keys = {}
    rotation = 2 + n // 8 % 3
    for k, (path, size) in enumerate(PATHS):
        keys[path] = []
        for i in range(size):
            value = u(-2, 2)
            use = (k < 2 or k == 5 or k == rotation) and (n % 3 != 2 or u(0, 1) < 0.6)
            keys[path].append([value] if use else [])
            if use:
                full = 'pose.bones["%s"].%s' % (p.name, path)
                curves.new(full, index=i).keyframe_points.insert(1, value)
    factor = 1.0 if n % 5 == 4 else u(0, 1)
    ob.pose.blend_pose_from_action(action, blend_factor=factor, evaluation_time=1)
    blends.append({"before": before, "factor": factor, "after": channel(p), **keys})

dump("pose.json", {"spaces": spaces, "rigs": rigs, "modes": modes, "basis": basis, "held": held, "snaps": snaps, "blends": blends})
