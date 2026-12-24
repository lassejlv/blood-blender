# SPDX-License-Identifier: GPL-3.0-or-later
"""Run uv.stitch on islands from Blender's smart projection, in a real UV editor context."""
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import bpy
import bmesh
import numpy as np

import fix


out = {}
for name, make in [("box", fix.cube), ("star", fix.star), ("tube", fix.cylinder),
                   ("patch", lambda: fix.hills(6, height=0.6))]:
    ob = fix.add(name, make())
    fix.edit(ob)
    bpy.ops.uv.smart_project(angle_limit=0.65, island_margin=0.01)
    me = fix.done(ob)
    out |= fix.mesh(name, me)
    for i, (snap, mid, limit, static, partial) in enumerate([
        (True, False, None, 0, False), (True, True, None, 1, False),
        (False, False, 0.6, 2, False), (False, True, None, 0, False),
        (True, False, 0.02, 1, True), (True, True, 0.55, 2, True),
        (True, False, None, 1, True),
    ]):
        for mode in ["VERTEX", "EDGE"]:
            key = f"{name}.{mode}.{i}"
            me.uv_layers.active.uv.foreach_set("vector", out[name + ".uvs"])
            me.edges.foreach_set("use_seam", out[name + ".seams"])
            bpy.context.scene.tool_settings.uv_select_mode = mode
            corners = np.ones(len(me.loops), bool)
            if partial:
                corners = np.arange(len(me.loops)) % 7 < 3
            edge = np.roll(corners, -1) & corners
            for face in me.polygons:
                a, b = face.loop_start, face.loop_start + face.loop_total - 1
                edge[b] = corners[a] and corners[b]
            bpy.ops.object.mode_set(mode="EDIT")
            with fix.uv_editor():
                bm = bmesh.from_edit_mesh(me)
                for c, loop in enumerate(loop for face in bm.faces for loop in face.loops):
                    loop.uv_select_vert = bool(corners[c])
                    loop.uv_select_edge = bool(edge[c])
                assert bpy.ops.uv.stitch(mode=mode, snap_islands=snap, midpoint_snap=mid,
                                         static_island=static, use_limit=limit is not None,
                                         limit=limit or 0.01, clear_seams=i != 1) == {"FINISHED"}
            fix.done(ob)
            out[key] = fix.uvs(me)
            out[key + ".seams"] = fix.get(me.edges, "use_seam", 1, bool)
    me.uv_layers.active.uv.foreach_set("vector", out[name + ".uvs"])
    me.edges.foreach_set("use_seam", out[name + ".seams"])
    bpy.context.scene.tool_settings.uv_select_mode = "VERTEX"
    fix.edit(ob)
    bpy.ops.uv.unwrap(method="CONFORMAL", use_original_bounds=True, fill_holes=False)
    out[name + ".bounds"] = fix.uvs(fix.done(ob))
fix.write("stitch", out)
