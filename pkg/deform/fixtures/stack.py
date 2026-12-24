# SPDX-License-Identifier: GPL-3.0-or-later
"""~/blender/blender -b --factory-startup -P pkg/deform/fixtures/stack.py"""
import json
from pathlib import Path

import bpy

ob = bpy.context.active_object
mesh = ob.data
before = [list(v.co) for v in mesh.vertices]
twist = ob.modifiers.new("Twist", "SIMPLE_DEFORM")
twist.deform_axis = "Z"
twist.angle = 1.2
smooth = ob.modifiers.new("Smooth", "SMOOTH")
smooth.iterations = 2
cast = ob.modifiers.new("Cast", "CAST")
cast.cast_type = "CYLINDER"
cast.use_radius_as_size = False
cast.size = 1.25
evaluated = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
Path(__file__).with_suffix(".json").write_text(json.dumps({
    "positions": before,
    "edges": [list(e.vertices) for e in mesh.edges],
    "result": [list(v.co) for v in evaluated.vertices],
}) + "\n")
