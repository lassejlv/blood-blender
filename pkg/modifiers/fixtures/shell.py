# SPDX-License-Identifier: GPL-3.0-or-later
"""~/blender/blender -b --factory-startup -P pkg/modifiers/fixtures/shell.py"""
import json
from pathlib import Path

import bpy

mesh = bpy.data.meshes.new("profile")
mesh.from_pydata([(1, 0, 0), (1, 0, 1)], [(0, 1)], [])
obj = bpy.data.objects.new("profile", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.modifiers.new("screw", "SCREW").steps = 4
obj.modifiers.new("shell", "SOLIDIFY").thickness = 0.25
obj.modifiers.new("triangles", "TRIANGULATE").quad_method = "FIXED"
m = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
result = dict(positions=[v.co[:] for v in m.vertices], edges=[e.vertices[:] for e in m.edges],
              corners=[loop.vertex_index for loop in m.loops],
              corner_edges=[loop.edge_index for loop in m.loops],
              sharp=[not f.use_smooth for f in m.polygons],
              materials=[f.material_index for f in m.polygons])
Path(__file__).with_name("shell.json").write_text(json.dumps(result) + "\n")
