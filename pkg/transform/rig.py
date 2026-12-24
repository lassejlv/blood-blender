# SPDX-License-Identifier: GPL-3.0-or-later
"""blender -b --factory-startup --python-exit-code 1 -P pkg/transform/rig.py"""
import bpy
import json
from pathlib import Path

ctx = bpy.context
area = next(a for a in ctx.screen.areas if a.type == 'VIEW_3D')
region = next(r for r in area.regions if r.type == 'WINDOW')
with ctx.temp_override(area=area, region=region):
    bpy.ops.object.armature_add(enter_editmode=True)
    arm = ctx.object
    bpy.ops.transform.translate(value=(.5, -.25, .75), orient_type='GLOBAL')
    b = arm.data.edit_bones[0]
    fields = [*b.head, *b.tail, b.roll]
    bpy.ops.object.mode_set(mode='POSE')
    bpy.ops.pose.select_all(action='SELECT')
    bpy.ops.transform.translate(value=(-.25, .75, .5), orient_type='GLOBAL')
    bpy.ops.transform.rotate(value=.48, orient_axis='Z', orient_type='GLOBAL')
    bpy.ops.transform.resize(value=(1.25, 1.25, 1.25), orient_type='GLOBAL')
    ctx.view_layer.update()
    p = arm.pose.bones[0]
    fields.extend([*p.location, *p.rotation_quaternion, *p.scale, *p.head, *p.tail])
    Path(__file__).with_suffix(".json").write_text(json.dumps(fields) + "\n")
