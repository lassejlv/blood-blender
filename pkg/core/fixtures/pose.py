# SPDX-License-Identifier: GPL-3.0-or-later
"""blender -b --factory-startup -P pkg/core/fixtures/pose.py"""
import json
from pathlib import Path
import bpy

scene = bpy.context.scene
child = bpy.context.object
bpy.ops.object.armature_add(enter_editmode=True, location=(1, 0, -1))
rig = bpy.context.object
edit = rig.data.edit_bones
root = edit[0]
root.name = "Thigh"
root.tail = (0.2, 1, 0)
shin = edit.new("Shin")
shin.head = root.tail
shin.tail = (0, 2, 0)
shin.parent = root
shin.use_connect = True
for name, x in (("Goal", 0), ("Copy", 2)):
    b = edit.new(name)
    b.head = (x, 0, 0)
    b.tail = (x, 1, 0)
bpy.ops.object.mode_set(mode='OBJECT')
rig.data.bones["Shin"].bbone_segments = 4
pose = rig.pose.bones
pose["Shin"].bbone_curveinx = .2
ik = pose["Shin"].constraints.new("IK")
ik.target = rig
ik.subtarget = "Goal"
ik.chain_count = 2
copy = pose["Copy"].constraints.new("COPY_LOCATION")
copy.target = rig
copy.subtarget = "Shin"
copy.head_tail = .5
copy.use_bbone_shape = True
copy.influence = .75
child.parent = rig
child.parent_type = "BONE"
child.parent_bone = "Shin"
child.parent_bone_head_tail_factor = .8
driver = child.driver_add("location", 2).driver
var = driver.variables.new()
var.type = "TRANSFORMS"
var.targets[0].id = rig
var.targets[0].bone_target = "Copy"
var.targets[0].transform_type = "LOC_X"
driver.expression = "var * 0.25"
for frame, x in [(1, 0.25), (9, -0.75)]:
    pose["Goal"].location = (x, 1.5, 0)
    pose["Goal"].keyframe_insert("location", frame=frame)
rows = []
for frame in (1, 5, 9, 3):
    scene.frame_set(frame)
    rows.append([[list(r) for r in pose[name].matrix] for name in ("Thigh", "Shin", "Goal", "Copy")] +
                [[list(r) for r in child.matrix_world]])
Path(__file__).with_suffix(".json").write_text(json.dumps(rows) + "\n")

pose["Shin"].constraints.remove(ik)
pose["Copy"].constraints.remove(copy)
pose["Thigh"].scale = (1.5, .9, .8)
pose["Shin"].rotation_mode = "XYZ"
pose["Shin"].rotation_euler.z = .35
rig.data.bones["Shin"].use_relative_parent = True
driver = pose["Copy"].driver_add("location", 1).driver
var = driver.variables.new()
var.type = "TRANSFORMS"
var.targets[0].id = rig
var.targets[0].bone_target = "Shin"
var.targets[0].transform_type = "LOC_Y"
driver.expression = "var * 0.5"
rows = []
for mode in ("FULL", "FIX_SHEAR", "ALIGNED", "AVERAGE", "NONE", "NONE_LEGACY"):
    rig.data.bones["Shin"].inherit_scale = mode
    scene.frame_set(2)
    rows.append([[list(r) for r in m] for m in (pose["Shin"].matrix, pose["Copy"].matrix, child.matrix_world)])
Path(__file__).with_name("inherit.json").write_text(json.dumps(rows) + "\n")
