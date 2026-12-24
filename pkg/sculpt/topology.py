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
        if case["feature"] == "op.sculpt.sample_detail_size":
            mode = case["props"]["mode"]
            if mode == "DYNTOPO":
                bpy.ops.sculpt.dynamic_topology_toggle()
            region = bpy.context.region
            xy = (region.x + region.width // 2, region.y + region.height // 2)

            def read_detail():
                return settings.constant_detail_resolution if mode == "DYNTOPO" else mesh.remesh_voxel_size

            before = read_detail()
            if bpy.ops.sculpt.sample_detail_size(mode=mode, location=xy) != {"FINISHED"}:
                raise RuntimeError("Blender could not sample detail")
            after = read_detail()
            return {"out": {"detail": items.values([after], writer)}, "changed": before != after}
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
        simplify = case["feature"] == "brush.sculpt.SIMPLIFY"
        if flood:
            bpy.ops.sculpt.detail_flood_fill()
        elif simplify:
            brush = settings.brush
            brush.sculpt_brush_type = "SIMPLIFY"
            brush.use_unified_size = False
            brush.use_locked_size = "SCENE"
            brush.unprojected_size = 4.0
            region = bpy.context.region
            mouse = (region.width / 2, region.height / 2)
            status = bpy.ops.sculpt.brush_stroke(stroke=[dict(
                name="", mouse=mouse, mouse_event=mouse, location=(0, 0, 0),
                pressure=1, time=0, is_start=True, size=70, x_tilt=0, y_tilt=0)])
            if status != {"FINISHED"}:
                raise RuntimeError(str(status))
        bpy.ops.sculpt.dynamic_topology_toggle()
        states.append(int(ob.use_dynamic_topology_sculpting))
        output = {"mesh": items.mesh(mesh, writer, set(mesh.attributes.keys())),
                  "enabled": items.values(states, writer)}
        return {"out": output, "changed": len(mesh.vertices) != before if flood or simplify else states[0] != states[1]}
