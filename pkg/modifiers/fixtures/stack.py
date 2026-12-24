# SPDX-License-Identifier: GPL-3.0-or-later
"""~/blender/blender -b --factory-startup -P pkg/modifiers/fixtures/stack.py"""
import json
from pathlib import Path

import bpy


mesh = bpy.data.meshes.new("profile")
mesh.from_pydata([(0, 0, 0), (1, 0, 0)], [(0, 1)], [])
obj = bpy.data.objects.new("profile", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.vertex_groups.new(name="tip").add([1], 0.5, "REPLACE")
array = obj.modifiers.new("array", "ARRAY")
array.count = 3
array.use_merge_vertices = True
obj.modifiers.new("mirror", "MIRROR")
obj.modifiers.new("build", "BUILD")
rows = []
for frame in (1, 51, 101):
    bpy.context.scene.frame_set(frame)
    result = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    rows.append(dict(frame=frame,
                     x=[v.co.x for v in result.vertices],
                     weights=[sum(g.weight for g in v.groups) for v in result.vertices],
                     edges=[i for edge in result.edges for i in edge.vertices]))
Path(__file__).with_name("stack.json").write_text(json.dumps(rows) + "\n")
