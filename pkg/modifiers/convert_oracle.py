# SPDX-License-Identifier: GPL-3.0-or-later
"""Grow real parent/child hair caches, then convert with Blender's stack operator."""
import bpy
import drivers
import items


def convert(case, writer):
    ob = drivers.add_object("Emitter", items.make_mesh(case["mesh"]))
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    md = ob.modifiers.new("Paths", "PARTICLE_SYSTEM")
    system = ob.particle_systems[-1]
    system.seed = case.get("seed", 1)
    p = system.settings
    p.type = "HAIR"
    p.render_type = "PATH"
    p.count = case.get("count", 8)
    p.display_step = 3
    p.hair_step = 4
    p.normal_factor = 0.12
    p.factor_random = 0.05
    if case.get("children"):
        p.child_type = "SIMPLE"
        p.child_percent = case["children"]
        p.use_parent_particles = case.get("parents", False)
    bpy.context.scene.frame_set(1)
    bpy.ops.object.modifier_convert(modifier=md.name)
    active = bpy.context.object
    return {"out": {"mesh": items.mesh(active.data, writer),
                    "roots": items.values([v.select for v in active.data.vertices], writer)},
            "changed": active != ob}
