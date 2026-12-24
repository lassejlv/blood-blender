# SPDX-License-Identifier: GPL-3.0-or-later
"""Lightmap pack, on quads, triangles, faces with many sides, and a mix of all."""
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np

import fix


def triangles():
    """Hills cut into triangles: pairs of all shapes."""
    bm = fix.hills(n=9, seed=3)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    return bm


def equal_triangles():
    """A flat sheet cut into triangles, where every pair is as good as any other."""
    bm = fix.hills(n=7, height=0.0)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    return bm


def polygons():
    """The dual of a ball: five and six sides, all directions, one of them straight down."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    out = bmesh.new()
    bm.verts.ensure_lookup_table()
    bm.faces.index_update()
    middle = [out.verts.new(f.calc_center_median()) for f in bm.faces]
    for v in bm.verts:
        loop = v.link_loops[0]
        ring = []
        while len(ring) < len(v.link_loops):
            ring.append(middle[loop.face.index])
            loop = loop.link_loop_prev.link_loop_radial_next
        out.faces.new(ring)
    bm.free()
    return out


MESHES = {
    "torus": lambda: fix.torus(12, 8),
    "monkey": fix.monkey,
    "star": fix.star,
    "cylinder": fix.cylinder,
    "triangles": triangles,
    "equal": equal_triangles,
    "polygons": polygons,
}
OPTIONS = {"a": {}, "b": {"PREF_BOX_DIV": 3, "PREF_MARGIN_DIV": 0.5}}

out = {}
for name, make in MESHES.items():
    ob = fix.add(name, make())
    out |= fix.mesh(name, ob.data)
    for key, options in OPTIONS.items():
        ob.data.uv_layers.active.uv.foreach_set("vector", np.zeros(len(ob.data.loops) * 2, np.float32))
        assert bpy.ops.uv.lightmap_pack(**options) == {"FINISHED"}
        out[f"{name}.{key}"] = fix.uvs(ob.data)
fix.write("lightmap", out)
