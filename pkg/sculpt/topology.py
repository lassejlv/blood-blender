# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare dynamic topology after flushing Blender's sculpt BMesh to the mesh."""
import bpy
import drivers
import items


def run(case, writer):
    with drivers.window_override():
        n = case["segments"]
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=n, y_subdivisions=n)
        ob = bpy.context.object
        mesh = ob.data
        mesh.uv_layers.remove(mesh.uv_layers.active)
        for face in mesh.polygons:
            face.use_smooth = True
        for elements in (mesh.vertices, mesh.edges, mesh.polygons):
            for element in elements:
                element.select = False
        bpy.ops.ed.undo_push(message="Initialize sculpt undo")
        bpy.ops.sculpt.sculptmode_toggle()
        settings = bpy.context.tool_settings.sculpt
        if case["feature"] == "op.sculpt.symmetrize":
            mesh.vertices[0].co.z = 0.375
            mesh.update()
            before = sorted(tuple(v.co) for v in mesh.vertices)
            bpy.ops.sculpt.symmetrize(**case.get("props", {}))
            return {"out": {"mesh": items.mesh(mesh, writer, set(mesh.attributes.keys()))},
                    "changed": before != sorted(tuple(v.co) for v in mesh.vertices)}
        settings.detail_type_method = "CONSTANT"
        settings.constant_detail_resolution = case["resolution"]
        before = len(mesh.vertices)
        bpy.ops.sculpt.dynamic_topology_toggle()
        states = [int(ob.use_dynamic_topology_sculpting)]
        flood = case["feature"] == "op.sculpt.detail_flood_fill"
        if flood:
            bpy.ops.sculpt.detail_flood_fill()
        bpy.ops.sculpt.dynamic_topology_toggle()
        states.append(int(ob.use_dynamic_topology_sculpting))
        output = {"mesh": items.mesh(mesh, writer, set(mesh.attributes.keys())),
                  "enabled": items.values(states, writer)}
        return {"out": output, "changed": len(mesh.vertices) != before if flood else states[0] != states[1]}
