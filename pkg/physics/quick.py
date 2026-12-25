# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise scripts/startup/bl_operators/object_quick_effects.py."""
import tempfile
import bpy
import drivers
import items


def liquid(case, w):
    bpy.context.scene.frame_set(0)
    bpy.data.batch_remove(list(bpy.data.particles))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-1, 2, 1))
    sources = [bpy.context.object]
    if case.get("pair"):
        bpy.ops.mesh.primitive_cube_add(size=2, location=(3, -2, 0))
        sources.append(bpy.context.object)
        sources[0].select_set(True)
    assert "FINISHED" in bpy.ops.object.quick_liquid(**case.get("props", {}))
    domain = bpy.context.object
    d = domain.modifiers[0].domain_settings
    ps = domain.particle_systems[0]
    mat = domain.active_material
    tree = mat.node_tree
    labels = [domain.name, mat.name, d.domain_type, d.cache_data_format, d.cache_mesh_format, d.color_ramp_field,
              domain.modifiers[1].name, ps.name, ps.settings.name, ps.settings.type]
    values = [*domain.location, *domain.scale, d.use_flip_particles, ps.settings.count, d.use_slice, d.display_thickness,
              *(getattr(d, "use_collision_border_" + s) for s in ("front", "back", "left", "right", "top", "bottom")),
              *(p.use_smooth for p in domain.data.polygons)]
    for node in tree.nodes:
        labels.append(node.bl_idname)
        values.extend(node.location)
    for link in tree.links:
        labels.extend([link.from_node.name, link.from_socket.identifier, link.to_node.name, link.to_socket.identifier])
    values.append(tree.nodes[1].inputs["IOR"].default_value)
    values.extend(tree.nodes[2].inputs["Color"].default_value)
    for src in sources:
        flow = src.modifiers[0].flow_settings
        labels.extend([src.display_type, flow.flow_type, flow.flow_behavior])
        values.append(flow.surface_distance)
    return {"changed": domain not in sources, "out": {"scene": items.text(labels), "settings": items.values(values, w)}}


def smoke(case, w):
    scene = bpy.context.scene
    scene.frame_set(0)
    bpy.ops.mesh.primitive_cube_add(size=1)
    src = bpy.context.object
    bpy.ops.object.quick_smoke(**case["props"])
    domain = bpy.context.object
    settings = domain.modifiers[0].domain_settings
    flow = src.modifiers[0].flow_settings
    mat = domain.active_material
    tree = mat.node_tree
    volume = tree.nodes["Principled Volume"]
    labels = [domain.name, mat.name, *(n.bl_idname for n in tree.nodes), src.display_type, flow.flow_type, flow.flow_behavior]
    values = [*domain.location, *domain.scale, settings.cfl_condition, volume.inputs["Density"].default_value,
              volume.inputs["Blackbody Intensity"].default_value, flow.surface_distance]
    out = {"scene": items.text(labels), "settings": items.values(values, w)}
    settings.cache_directory = tempfile.mkdtemp()
    settings.cache_type = "REPLAY"
    settings.resolution_max = 16
    for frame in range(1, 6):
        scene.frame_set(frame)
    grid = drivers.evaluated(domain).modifiers[0].domain_settings
    for name, width in (("density", 1), ("velocity", 3), ("heat", 1), ("flame", 1), ("color", 4)):
        data = getattr(grid, name + "_grid")[:]
        if data:
            out[name] = items.values(data, w, width)
    return {"changed": domain != src and len(grid.density_grid) > 0, "out": out}
