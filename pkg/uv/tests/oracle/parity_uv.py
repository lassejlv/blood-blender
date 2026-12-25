# SPDX-License-Identifier: GPL-3.0-or-later
"""UV operators need a UV selection, active face, or camera as well as mesh selection."""
import contextlib
import bmesh
import bpy
import drivers
import items
import numpy as np


def run(case, writer):
    me = items.make_mesh(case["mesh"])
    ob = drivers.add_object("subject", me)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    name = case["feature"].split(".")[-1]
    props = case.get("props", {})
    bpy.context.scene.tool_settings.use_uv_select_sync = False
    bpy.context.scene.tool_settings.uv_select_mode = "VERTEX"
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    with drivers.window_override("UV"):
        bpy.ops.uv.select_all(action="SELECT")
    bm = bmesh.from_edit_mesh(me)
    bm.faces.ensure_lookup_table()
    bm.faces.active = bm.faces[case.get("active_face", 0)]
    layer = bm.loops.layers.uv.active
    loops = [loop for face in bm.faces for loop in face.loops]
    for i in case.get("pins", []):
        loops[i][layer].pin_uv = True
    before = np.array([tuple(loop[layer].uv) for loop in loops], np.float32)
    context = contextlib.nullcontext()
    if name in {"pack_islands", "stitch", "average_islands_scale", "minimize_stretch"}:
        context = drivers.window_override("UV")
    if name == "project_from_view":
        context = drivers.window_override("VIEW_3D")
    with context:
        if name == "project_from_view":
            camera = drivers.add_object("projection", bpy.data.cameras.new("projection"))
            camera.location.z = case["distance"]
            bpy.context.scene.camera = camera
            bpy.context.space_data.camera = camera
            bpy.context.space_data.region_3d.view_perspective = "CAMERA"
            bpy.context.view_layer.update()
        if name == "pack_islands":
            bpy.context.space_data.image = None
            bpy.context.space_data.uv_editor.tile_grid_shape = (3, 2)
            bpy.context.space_data.cursor_location = (2.4, 1.3)
        assert getattr(bpy.ops.uv, name)("EXEC_DEFAULT", **props) == {"FINISHED"}
    bpy.ops.object.mode_set(mode="OBJECT")
    after = np.array([tuple(x.vector) for x in me.uv_layers.active.uv], np.float32)
    return {"changed": bool(np.any(before != after)), "out": {"mesh": items.mesh(me, writer)}}
