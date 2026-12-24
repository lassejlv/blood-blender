# SPDX-License-Identifier: GPL-3.0-or-later
"""blender -b --factory-startup -P pkg/rig/tools/step.py"""
import json
from pathlib import Path
import bpy

scene = bpy.context.scene
bpy.ops.object.armature_add(enter_editmode=True)
rig = bpy.context.object
edit = rig.data.edit_bones
edit[0].use_deform = False
scene.cursor.location = (.42, -.16, 0)
scene.cursor.rotation_euler.z = 2.92
bpy.ops.armature.bone_primitive_add(name="Leg", align="3D_CURSOR", length=.78)
edit.active = edit["Leg"]
scene.cursor.location = (.42, -1.67, 0)
bpy.ops.armature.click_extrude()
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, location=(0, 0, 0))
leg = bpy.context.object
for v in leg.data.vertices:
    x, y, z = v.co
    v.co = (.33 + .15 * x, -.92 + .87 * y, .15 * z)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
leg.select_set(False)
bpy.ops.object.posemode_toggle()
rig.pose.bones["Bone"].select = True
rig.pose.bones["Leg.001"].select = True
rig.data.bones.active = rig.data.bones["Leg.001"]
bpy.ops.pose.ik_add()
for frame, goal in [(1, (.42, 0, 1.67)), (13, (1.25, 0, .84))]:
    b = rig.pose.bones["Bone"]
    b.location = goal
    b.keyframe_insert("location", frame=frame)
rows = []
for frame in (1, 7, 13, 1):
    scene.frame_set(frame)
    mesh = leg.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    rows.append({"tail": list(rig.pose.bones["Leg.001"].tail),
                 "points": [list(mesh.vertices[i].co) for i in range(0, len(mesh.vertices), 41)]})
Path(__file__).with_suffix(".json").write_text(json.dumps(rows) + "\n")
