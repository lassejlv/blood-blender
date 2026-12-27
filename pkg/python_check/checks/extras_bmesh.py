# SPDX-License-Identifier: GPL-3.0-or-later
import os

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scene.py"), encoding="utf-8").read())
FRESH = True
SETUP = on("""
import bmesh
from bpy_extras import bmesh_utils as M
b = bmesh.new(); b.from_mesh(grid("M", 4, 3, 7)); b.faces.ensure_lookup_table(); uv = b.loops.layers.uv.active; b.verts.ensure_lookup_table()
""")
CASES = {
    "match_uv": """
[[M.match_uv(f, l.vert, l[uv].uv, uv) for l in f.loops] for f in b.faces]
[[M.match_uv(f, l.vert, l[uv].uv, uv) for l in b.faces[5].loops] for f in b.faces]
M.match_uv(b.faces[0], b.verts[0], Vector((1, 2)), uv)
""",
    "bmesh_linked_uv_islands": """
[[f.index for f in i] for i in M.bmesh_linked_uv_islands(b, uv)]
c = bmesh.new(); c.from_mesh(grid("Q", 3, 3)); [[f.index for f in i] for i in M.bmesh_linked_uv_islands(c, c.loops.layers.uv.active)]
""",
}
