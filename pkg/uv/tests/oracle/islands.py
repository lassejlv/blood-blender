# SPDX-License-Identifier: GPL-3.0-or-later
"""Which faces hang together in a UV map (`bm_mesh_calc_uv_islands`). Blender does not show its
islands, but it moves each one as a whole: `uv.pack_islands` without turning or scaling gives every
face of an island the same shift."""
import os
import random
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np

import fix

rng = random.Random(4)
out, names = {}, []
bpy.context.scene.tool_settings.use_uv_select_sync = False


def fan():
    """Three and more faces on one edge, and a face that touches others in a corner only."""
    bm = bmesh.new()
    a, b = bm.verts.new((0, 0, 0)), bm.verts.new((0, 0, 1))
    for i in range(5):
        c, d = bm.verts.new((1, i, 0)), bm.verts.new((1, i, 1))
        bm.faces.new((a, c, d, b) if i % 2 else (b, d, c, a))
    c, d = bm.verts.new((-1, 0, 0)), bm.verts.new((-1, 1, 0))
    bm.faces.new((a, c, d))
    return bm


for name, make in [*fix.MESHES.items(), ("fan", fan)]:
    ob = fix.add(name, make())
    fix.edit(ob)
    with fix.uv_editor():
        if name == "fan":
            bpy.ops.uv.reset()
        else:
            bpy.ops.uv.smart_project(island_margin=0.0)
        # Move some faces away together, which cuts the islands into more.
        bm = bmesh.from_edit_mesh(ob.data)
        layer = bm.loops.layers.uv.active
        shifts = [(0, 0), (0, 0), (0, 0), (1.5, 0.25), (-3.25, 0.5)]
        for f in bm.faces:
            dx, dy = rng.choice(shifts)
            for l in f.loops:
                l[layer].uv = (l[layer].uv[0] + dx, l[layer].uv[1] + dy)
        # Leave some corners out of the selection: their faces must stay where they are.
        for f in bm.faces:
            f.uv_select = True
            for l in f.loops:
                l.uv_select_vert = l.uv_select_edge = True
            if rng.random() < 0.1:
                rng.choice(f.loops).uv_select_vert = False
                f.uv_select = False
        bmesh.update_edit_mesh(ob.data)
        select = [l.uv_select_vert for f in bm.faces for l in f.loops]
        before = np.array([c for f in bm.faces for l in f.loops for c in l[layer].uv], np.float32)
        bpy.ops.uv.pack_islands(rotate=False, scale=False, margin_method="ADD", margin=0.01)
    me = fix.done(ob)
    out.update(fix.mesh(name, me))
    out[name + ".after"] = out[name + ".uvs"]
    out[name + ".uvs"] = before
    out[name + ".select"] = np.array(select, np.uint8)
    names.append(name)
fix.write("islands", out)
