# SPDX-License-Identifier: GPL-3.0-or-later
"""Mesh, age UVs and particle assignment from MOD_explode.cc."""
import bpy
import drivers
import items


def quick(case, w):
    bpy.context.scene.frame_set(0)
    bpy.data.batch_remove(list(bpy.data.particles))
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=3)
    first = bpy.context.object
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=3, location=(2, 0, 0))
    active = bpy.context.object
    first.select_set(True)
    assert "FINISHED" in bpy.ops.object.quick_explode(**case["props"])
    out, labels, values = {}, [], []
    for ob in (active, first):
        ps = ob.particle_systems[0]
        s = ps.settings
        mod = ob.modifiers[-1]
        labels.extend([s.name, s.render_type, s.physics_type, s.rotation_mode, mod.name, mod.particle_uv])
        values.extend([s.count, s.frame_start, s.frame_end, s.lifetime, s.normal_factor, s.factor_random,
                       s.angular_velocity_factor, s.use_emit_random, mod.use_edge_cut, mod.show_unborn,
                       mod.show_alive, mod.show_dead, len(ps.targets), ps.active_particle_target_index])
        for t in ps.targets:
            values.extend([0 if not t.object else (1 if t.object == first else 2), t.system])
        if mod.particle_uv:
            mat = ob.active_material
            tree = mat.node_tree
            labels.extend([mat.name, tree.nodes[6].uv_map])
            for node in tree.nodes:
                labels.append(node.bl_idname)
                values.extend(node.location)
            for link in tree.links:
                labels.extend([link.from_node.name, link.from_socket.identifier, link.to_node.name, link.to_socket.identifier])
            for e in tree.nodes[4].color_ramp.elements:
                values.extend([e.position, *e.color])
    if case["props"]["style"] == "EXPLODE":
        for t in range(1, 5):
            bpy.context.scene.frame_set(t)
        out["mesh"] = items.mesh(drivers.evaluated(active).data, w)
    out["settings"] = items.values(values, w)
    out["scene"] = items.text(labels)
    return {"changed": all(len(o.particle_systems) == 1 for o in (first, active)), "out": out}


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
