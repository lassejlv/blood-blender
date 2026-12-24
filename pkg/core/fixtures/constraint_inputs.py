# SPDX-License-Identifier: GPL-3.0-or-later
"""blender -b --factory-startup --python-exit-code 1 -P pkg/core/fixtures/constraint_inputs.py"""
import json
from pathlib import Path
import bpy


def create(name, data=None):
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    return ob


mesh = bpy.data.meshes.new("Triangle")
mesh.from_pydata([(-3, -3, .25), (3, -3, .25), (0, 3, .25)], [], [(0, 1, 2)])
surface = create("Surface", mesh)
wrap = create("Wrap")
wrap.location = (.2, .3, 1)
c = wrap.constraints.new('SHRINKWRAP')
c.target = surface
c.distance = .1
attribute = create("Attr")
c = attribute.constraints.new('GEOMETRY_ATTRIBUTE')
c.target = surface
c.attribute_name = "position"
c.sample_index = 1
source = create("Controller")
source.location.x = .25
for frame, x in [(1, .5), (9, 2.5)]:
    source.location.z = x
    source.keyframe_insert("location", index=2, frame=frame)
acted = create("Acted")
c = acted.constraints.new('ACTION')
c.action = source.animation_data.action
c.action_slot = source.animation_data.action_slot
c.target = source
c.transform_channel = 'LOCATION_X'
c.min, c.max = 0, 1
c.frame_start, c.frame_end = 1, 9
bpy.ops.object.armature_add()
arm = bpy.context.object
arm.pose.bones[0].location = (.3, -.25, .45)
driven = create("Driven")
driven.location = (1, .25, .5)
t = driven.constraints.new("ARMATURE").targets.new()
t.target = arm
t.subtarget = "Bone"
rows = []
for x in (.25, .75):
    source.location.x = x
    surface.location.z = x
    arm.pose.bones[0].location.x = x
    bpy.context.view_layer.update()
    rows.append([[list(r) for r in o.matrix_world] for o in (wrap, attribute, acted, driven)])
Path(__file__).with_suffix(".json").write_text(json.dumps(rows) + "\n")
