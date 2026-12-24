# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise scripts/startup/bl_operators/object_quick_effects.py: QuickSmoke."""
import tempfile
import bpy
import drivers
import items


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
