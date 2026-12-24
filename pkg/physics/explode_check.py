# SPDX-License-Identifier: GPL-3.0-or-later
"""Mesh, age UVs and particle assignment from MOD_explode.cc."""
import bpy
import drivers
import items


def explode(case, w):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=5, y_subdivisions=4)
    ob = bpy.context.object
    bpy.ops.object.particle_system_add()
    settings = ob.particle_systems[0].settings
    settings.frame_end, settings.count = 3, 8
    settings.lifetime, settings.factor_random = 5, 0.4
    mod = ob.modifiers.new("Explode", "EXPLODE")
    items.set_props(mod, case.get("props", {}))
    refresh = case["feature"] == "op.object.explode_refresh"
    if refresh:
        group = ob.vertex_groups.new(name="Keep")
        mod.vertex_group = group.name
    out = {}
    changed = False
    for t in range(1, max(case["read"]) + 1):
        bpy.context.scene.frame_set(t)
        if t in case["read"]:
            me = drivers.evaluated(ob).data
            out[f"frame {t}"] = items.mesh(me, w)
            before = [v.co[:] for v in me.vertices]
            changed |= before != [v.co[:] for v in ob.data.vertices]
    if refresh:
        group.add(list(range(12)), 1, "REPLACE")
        assert "FINISHED" in bpy.ops.object.explode_refresh(modifier=mod.name)
        me = drivers.evaluated(ob).data
        changed = before != [v.co[:] for v in me.vertices]
        out["refreshed"] = items.mesh(me, w)
    return {"changed": changed, "out": out}
