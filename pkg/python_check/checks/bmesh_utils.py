# SPDX-License-Identifier: GPL-3.0-or-later
import os

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bmesh_types.py"), encoding="utf-8").read().split("NAMES = ")[0])
FRESH = True
SETUP += """
U = bmesh.utils
def after(): b.verts.index_update(); b.edges.index_update(); b.faces.index_update(); return full(b)
"""
CASES = {
    "vert_collapse_edge": """
x, y = U.edge_split(e, e.verts[0], 0.5); r = U.vert_collapse_edge(y, x); after(), ids(r.verts)
U.vert_collapse_edge(v, b.edges[0])
U.vert_collapse_edge(v, v.link_edges[0])
U.vert_collapse_edge(3, 4)
""",
    "vert_collapse_faces": """
x, y = U.edge_split(e, e.verts[0], 0.5); r = U.vert_collapse_faces(y, x, 0.5, False); after(), ids(r.verts)
x, y = U.edge_split(e, e.verts[0], 0.5); r = U.vert_collapse_faces(y, x, 0.5, True); after(), ids(r.verts)
U.vert_collapse_faces(v, v.link_edges[0], 0.5, True)
""",
    "vert_dissolve": """
U.vert_dissolve(v), after()
U.vert_dissolve(b.verts[0]), after()
""",
    "vert_splice": """
x = b.verts.new((5, 5, 5)); U.vert_splice(x, v); after()
U.vert_splice(b.verts[0], b.verts[11]); after()
U.vert_splice(v, v)
U.vert_splice(b.verts[0], b.verts[1])
U.vert_splice(b.verts[0], b.verts[5])
""",
    "vert_separate": """
r = U.vert_separate(v, v.link_edges); ids(r), after()
r = U.vert_separate(v, list(v.link_edges)[:2]); after(), ids(r)
U.vert_separate(v, [v])
""",
    "edge_split": """
x, y = U.edge_split(e, e.verts[0], 0.25); after(), ids(x.verts), y.index, y.co
x, y = U.edge_split(e, e.verts[1], 7); y.co
U.edge_split(e, b.verts[11], 0.5)
""",
    "edge_rotate": """
r = U.edge_rotate(e); after(), ids(r.verts)
r = U.edge_rotate(e, True); after(), ids(r.verts)
U.edge_rotate(b.edges[0])
""",
    "face_split": """
x, y = U.face_split(f, f.verts[0], f.verts[2]); after(), ids(x.verts), y.vert.index
x, y = U.face_split(f, f.verts[0], f.verts[2], coords=[(1, 1, 1), (2, 2, 2)]); after(), ids(x.verts)
x, y = U.face_split(f, f.verts[0], f.verts[1], coords=[(1.5, 0.3, 0)]); after()
U.face_split(f, f.verts[0], f.verts[1])
U.face_split(f, f.verts[0], f.verts[0])
U.face_split(f, f.verts[0], b.verts[11])
""",
    "face_split_edgenet": """
x = b.verts.new((1.5, 0.5, 0.1)); n = [b.edges.new((x, q)) for q in f.verts]; r = U.face_split_edgenet(f, n); after(), ids(r)
x = b.verts.new((1.5, 0.5, 0.1)); n = [b.edges.new((x, q)) for q in list(f.verts)[::2]]; r = U.face_split_edgenet(f, n); after(), ids(r)
U.face_split_edgenet(f, [])
""",
    "face_join": """
r = U.face_join((b.faces[0], b.faces[1])); after(), ids(r.verts)
r = U.face_join(b.faces[:], False); after()
U.face_join((b.faces[0], b.faces[5]))
U.face_join((b.faces[0],))
""",
    "face_vert_separate": """
r = U.face_vert_separate(f, v); after(), r.index
U.face_vert_separate(f, b.verts[11])
""",
    "face_flip": """
U.face_flip(f); after(), f.normal
U.face_flip(v)
""",
    "loop_separate": """
r = U.loop_separate(l); after(), r.index
U.loop_separate(b.faces[0].loops[0])
U.loop_separate(v)
""",
    "uv_select_check": """
b.uv_select_sync_valid = True; U.uv_select_check(b)
b.uv_select_sync_valid = True; l.uv_select_vert = True; U.uv_select_check(b)
b.uv_select_sync_valid = True; U.uv_select_check(b, flush=True, contiguous=True)
every(lambda b, i: (mess(b, i), [U.uv_select_check(b, sync=x, flush=y, contiguous=z) for x in (False, True) for y in (False, True) for z in (False, True)])[1])
every(lambda b, i: (b.uv_select_sync_from_mesh(), [U.uv_select_check(b, sync=x, flush=y, contiguous=z) for x in (False, True) for y in (False, True) for z in (False, True)])[1])
U.uv_select_check(3)
U.uv_select_check(b)
U.uv_select_check(b, sync=7)
U.uv_select_check(c, sync=False, contiguous=True)
""",
}
