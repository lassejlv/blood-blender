# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare what object.camera_add and world.convert_volume_to_mesh leave in the document. adding.blood does the same."""
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import settings


def owner(ob, writer):
    import items
    return {
        "Object": items.values([*ob.location, *ob.rotation_euler, *ob.scale, ob.select_get(), bpy.context.view_layer.objects.active == ob], writer),
        "Names": items.text([ob.name, ob.data.name, *sorted(c.name for c in ob.users_collection)]),
    }


def check(case, writer):
    import items
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    if case["feature"] == "op.object.camera_add":
        s.cursor.location = (0.5, -0.25, 1.5)
        before = len(bpy.data.objects)
        bpy.ops.object.camera_add(**case.get("props", {}))
        ob = bpy.context.object
        c = ob.data
        out = owner(ob, writer)
        out["Camera"] = items.values([c.lens, c.sensor_width, c.sensor_height, c.clip_start, c.clip_end, c.display_size, c.ortho_scale, c.shift_x, c.shift_y,
                                      c.dof.focus_distance, c.dof.aperture_fstop, c.type == "PERSP", s.camera is None], writer)
        return {"changed": len(bpy.data.objects) > before, "out": out}
    s.world = bpy.data.worlds.new("Haze")
    settings.graph(s.world.node_tree, case["sky"])
    bpy.ops.world.convert_volume_to_mesh()
    ob = bpy.context.object
    m = ob.data.materials[0]
    out = owner(ob, writer)
    out["Material"] = items.values([*m.diffuse_color, *m.specular_color, m.roughness, m.specular_intensity, m.metallic], writer)
    out["Nodes"] = items.text(sorted(f"{n.name} {n.bl_idname}" for n in m.node_tree.nodes))
    out["Links"] = items.text(sorted(f"{l.from_node.name}.{l.from_socket.identifier}>{l.to_node.name}.{l.to_socket.identifier}" for l in m.node_tree.links))
    for name, _, _, given in case["sky"]["nodes"]:
        for key in given if name in m.node_tree.nodes else ():
            v = settings.pick(m.node_tree.nodes[name].inputs, key).default_value
            out[f"{name}/{key}"] = items.values(list(v) if hasattr(v, "__len__") else [v], writer)
    out["Vertices"] = items.values([x for v in ob.data.vertices for x in v.co], writer)
    out["Faces"] = items.values([float(v) for f in ob.data.polygons for v in f.vertices], writer)
    out["World"] = items.text(sorted(f"{l.from_node.name}>{l.to_node.name}.{l.to_socket.identifier}" for l in s.world.node_tree.links))
    return {"changed": True, "out": out}
