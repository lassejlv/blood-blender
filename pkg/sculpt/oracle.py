# SPDX-License-Identifier: GPL-3.0-or-later
"""The Blender 5.3.1 side of the sculpt comparisons."""
import bpy
import items


def toggle(case, writer):
    bpy.ops.mesh.primitive_cube_add()
    before = bpy.context.object.mode
    modes = []
    for _ in range(2):
        bpy.ops.sculpt.sculptmode_toggle()
        modes.append(bpy.context.object.mode)
    return {"out": {"mode": items.text(modes)}, "changed": modes[0] != before}


def scale(case, writer):
    bpy.ops.mesh.primitive_cube_add()
    bpy.ops.sculpt.sculptmode_toggle()
    b = bpy.context.tool_settings.sculpt.brush
    b.use_unified_size = False
    b.size = case["size"]
    b.unprojected_size = case["diameter"]
    before = b.size, b.unprojected_size
    bpy.ops.brush.scale_size(**case["props"])
    after = b.size, b.unprojected_size
    return {"out": {"sizes": items.values(after, writer, 2)}, "changed": before != after}
