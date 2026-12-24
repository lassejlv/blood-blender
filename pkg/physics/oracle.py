# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise MOD_cloth.cc and MOD_collision.cc on objects built with the normal operators."""

import bpy
import drivers
import items


def drape(case, w):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12)
    ball = bpy.context.object
    bpy.ops.object.modifier_add(type="COLLISION")
    items.set_props(ball.collision, case.get("props", {}))
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=10, y_subdivisions=10, size=3.5, location=(0, 0, 1.2))
    sheet = bpy.context.object
    bpy.ops.object.modifier_add(type="CLOTH")
    out = {}
    for frame in range(1, max(case["read"]) + 1):
        bpy.context.scene.frame_set(frame)
        if frame in case["read"]:
            verts = [v.co[:] for v in drivers.evaluated(sheet).data.vertices]
            out[f"frame {frame}"] = items.values(verts, w, 3)
    return {"changed": max(v[2] for v in verts) - min(v[2] for v in verts) > 0.01, "out": out}
