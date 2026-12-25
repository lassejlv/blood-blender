# SPDX-License-Identifier: GPL-3.0-or-later
FRESH = True
# uv_select_flush_shared is asked without a seam in the map: Blender 5.3.1 gives its True or False on as the place where
# the UVs are, and so compares something else than the UVs.
SETUP = """
import bpy, bmesh, math
from mathutils import Matrix, Vector
T = bmesh.types
def grid(n=3, m=2):
    b = bmesh.new()
    v = [b.verts.new((x, y, 0.1 * x * y)) for y in range(m + 1) for x in range(n + 1)]
    for y in range(m):
        for x in range(n):
            a = y * (n + 1) + x
            b.faces.new((v[a], v[a + 1], v[a + n + 2], v[a + n + 1]))
    b.verts.index_update(); b.edges.index_update(); b.faces.index_update()
    b.verts.ensure_lookup_table(); b.edges.ensure_lookup_table(); b.faces.ensure_lookup_table(); b.normal_update()
    return b
def cube():
    b = bmesh.new()
    v = [b.verts.new((x, y, z)) for z in (-1, 1) for y in (-1, 1) for x in (-1, 1.5)]
    for f in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)): b.faces.new([v[i] for i in f])
    b.verts.index_update(); b.edges.index_update(); b.faces.index_update()
    b.verts.ensure_lookup_table(); b.edges.ensure_lookup_table(); b.faces.ensure_lookup_table(); b.normal_update()
    return b
def ids(s): return [x.index for x in s]
def full(b): return [tuple(v.co) for v in b.verts], [[v.index for v in e.verts] for e in b.edges], [[v.index for v in f.verts] for f in b.faces]
b = grid(); c = cube()
# A new layer makes Blender forget the elements that scripts hold, so they come after.
uv = b.loops.layers.uv.new("UV"); w = b.verts.layers.float.new("w")
b.verts.ensure_lookup_table(); b.edges.ensure_lookup_table(); b.faces.ensure_lookup_table()
v = b.verts[5]; e = b.edges[4]; f = b.faces[1]; l = f.loops[2]
def noise(i, k): x = math.sin(i * 12.9898 + k * 78.233) * 43758.5453; return x - math.floor(x)
def uvs(modes, seed, much=0.4, gap=3):
    # A grid with two islands of UVs, a hidden face and some of it selected.
    b = grid(4, 3); u = b.loops.layers.uv.new("UV"); look(b)
    for f in b.faces:
        for l in f.loops: l[u].uv = (l.vert.co.x + (gap if f.index % 4 > 1 else 0), l.vert.co.y)
    b.select_mode = modes; b.faces[6].hide_set(seed % 2 == 0)
    s = b.verts if "VERT" in modes else b.edges if "EDGE" in modes else b.faces
    for x in s:
        if not x.hide and noise(x.index, seed) < much: x.select_set(True)
    b.select_flush_mode(); b.uv_select_sync_valid = True
    return b
def look(b):
    for s in (b.verts, b.edges, b.faces): s.index_update(); s.ensure_lookup_table()
def some(s, seed, much=0.3): return [x for i, x in enumerate(s) if noise(i, seed + 50) < much]
def corners(b): return [l for f in b.faces for l in f.loops]
def bits(s): return "".join("01"[bool(x)] for x in s)
def flags(b): return bits(l.uv_select_vert for l in corners(b)), bits(l.uv_select_edge for l in corners(b)), bits(f.uv_select for f in b.faces), bits(v.select for v in b.verts), bits(e.select for e in b.edges), bits(f.select for f in b.faces)
def mess(b, seed):
    for i, l in enumerate(corners(b)): l.uv_select_vert = noise(i, seed + 1) < .6; l.uv_select_edge = noise(i, seed + 2) < .5
    for i, f in enumerate(b.faces): f.uv_select = noise(i, seed + 3) < .4
    return b
def every(do, much=0.4, gap=3): return [(sorted(m), seed, do(uvs(m, seed, much, gap), seed)) for m in ({'VERT'}, {'EDGE'}, {'FACE'}, {'VERT', 'EDGE'}, {'EDGE', 'FACE'}) for seed in range(6)]
def then(b, x): return flags(b)
HOW = ('SHARED_LOCATION', 'DISABLED', 'SHARED_VERTEX')
"""
NAMES = 'sorted(n for n in dir(T.%s) if n[0] != "_")'
CASES = {
    "BMesh": NAMES % "BMesh" + """
len(b.verts), len(b.edges), len(b.faces), b.is_valid, b.is_wrapped, b.select_mode, b.uv_select_sync_valid
full(b)
c.calc_volume(), c.calc_volume(signed=True), b.calc_volume(signed=True)
[[x.index for x in t] for t in c.calc_loop_triangles()]
k = b.copy(); k.verts[0].co = (9, 9, 9)
k = b.copy(); full(k), k.loops.layers.uv.keys(), k.verts.layers.float.keys()
k = b.copy(); k.clear(); len(k.verts), len(k.faces), k.is_valid
k = b.copy(); k.free(); k.is_valid, repr(k).split(" at")[0]
k = b.copy(); k.free(); k.verts
b.transform(Matrix.Translation((1, 2, 3)) @ Matrix.Rotation(0.5, 4, 'X')); full(b)[0]
v.select = True; b.transform(Matrix.Scale(2, 4), filter={'SELECT'}); full(b)[0]
b.transform(3)
b.transform(Matrix.Identity(3))
b.transform(Matrix(), filter={'X'})
m = bpy.data.meshes.new("M"); b.to_mesh(m); len(m.vertices), len(m.edges), len(m.polygons), [tuple(q.co) for q in m.vertices], [tuple(q.vertices) for q in m.polygons], m.uv_layers.keys(), sorted((a.name, a.data_type, a.domain) for a in m.attributes if a.name[0] != ".")
m = bpy.data.meshes.new("M"); b.to_mesh(m); k = bmesh.new(); k.from_mesh(m); full(k), k.loops.layers.uv.keys(), k.verts.layers.float.keys()
m = bpy.data.meshes.new("M"); b.to_mesh(m); k = cube(); k.from_mesh(m); len(k.verts), len(k.faces), [x.index for x in k.verts][-3:]
o = bpy.data.objects.new("O", bpy.data.meshes.new("M")); c.to_mesh(o.data); bpy.context.collection.objects.link(o); s = o.modifiers.new("S", 'SUBSURF'); s.levels = 1; k = bmesh.new(); k.from_object(o, bpy.context.evaluated_depsgraph_get()); len(k.verts), len(k.faces)
b.to_mesh(3)
b.select_mode = {'FACE', 'EDGE'}; b.select_mode
b.select_mode = set()
b.select_mode = {'X'}
b.select_mode = 'VERT'
f.select = True; b.select_flush_mode(); ids(x for x in b.verts if x.select), ids(x for x in b.edges if x.select)
[setattr(x, "select", True) for x in b.verts]; b.select_flush(True); all(x.select for x in b.faces), all(x.select for x in b.edges)
T.BMesh()
every(lambda b, i: [then(b, b.uv_select_sync_from_mesh(sticky_select_mode=h)) for h in HOW])
every(lambda b, i: [then(b, (mess(b, i), b.uv_select_flush_mode(flush_down=d))) for d in (False, True)])
every(lambda b, i: [then(b, (mess(b, i), b.uv_select_flush(d))) for d in (False, True)])
every(lambda b, i: then(b, (mess(b, i), b.uv_select_flush_shared(False))), gap=0)
every(lambda b, i: then(b, (mess(b, i), b.uv_select_flush_mode(flush_down=True), b.uv_select_sync_to_mesh())))
every(lambda b, i: [then(b, (b.uv_select_sync_from_mesh(), b.uv_select_foreach_set(d, loop_verts=some(corners(b), i), loop_edges=some(corners(b), i + 9), faces=some(b.faces, i)))) for d in (True, False)], .6)
every(lambda b, i: [then(b, (b.uv_select_sync_from_mesh(), b.uv_select_foreach_set(d, loop_edges=some(corners(b), i + 9)))) for d in (True, False)], .6)
every(lambda b, i: [then(b, (b.uv_select_sync_from_mesh(), b.uv_select_foreach_set_from_mesh(d, verts=some(b.verts, i) if 'VERT' in b.select_mode else (), edges=some(b.edges, i + 9) if 'FACE' not in b.select_mode else (), faces=some(b.faces, i)))) for d in (True, False)], .6)
every(lambda b, i: [then(b, (b.uv_select_sync_from_mesh(), b.uv_select_foreach_set_from_mesh(d, faces=some(b.faces, i), sticky_select_mode='DISABLED'))) for d in (True, False)], .6)
b.uv_select_flush(True)
b.uv_select_flush(3)
b.uv_select_flush_shared(True)
b.uv_select_flush_mode(flush_down=3)
b.uv_select_sync_to_mesh()
c.uv_select_sync_from_mesh()
b.uv_select_sync_from_mesh(sticky_select_mode='X')
b.uv_select_foreach_set(True, faces=b.faces)
c.uv_select_sync_valid = True; c.uv_select_foreach_set(True, faces=c.faces)
b.uv_select_sync_valid = True; b.uv_select_foreach_set(True, faces=[v])
b.uv_select_sync_valid = True; b.uv_select_foreach_set(True, faces=list(c.faces))
bmesh.new(use_operators=3)
""",
    "BMVert": NAMES % "BMVert" + """
v.co, v.normal, v.index, v.select, v.hide, v.tag, v.is_valid, v.is_manifold, v.is_wire, v.is_boundary
ids(v.link_edges), ids(v.link_faces), len(v.link_loops), len(v.link_edges)
[(x.is_manifold, x.is_boundary, x.is_wire) for x in b.verts]
v.co = (1, 2, 3); v.co, v.co.x
v.co.x = 7; v.co += Vector((1, 1, 1)); v.co
v.co = (1, 2)
v.co = "abc"
v.normal = (0, 1, 0); v.normal
c.verts[0].normal, c.verts[7].normal
v.normal_update(); v.normal
v.calc_shell_factor(), c.verts[0].calc_shell_factor()
b.verts[0].calc_edge_angle(), v.calc_edge_angle(None)
v.calc_edge_angle()
v.select = True; v.select, v.select_set(False), v.select, v.hide_set(True), v.hide, [x.hide for x in b.faces]
v.select = 2
v.select_set("a")
v.tag = True; v.tag, setattr(v, "index", 99), v.index
v.index = "a"
v[w] = 2.5; v[w], b.verts[0][w]
v[w] = 2.5; b.verts[0].copy_from(v); b.verts[0][w], b.verts[0].co
v.copy_from(e)
b.verts[0][w] = 1; b.verts[1][w] = 3; v.copy_from_vert_interp((b.verts[0], b.verts[1]), 0.25); v[w]
v.copy_from_face_interp(f); v[w]
v.copy_from_vert_interp((b.verts[0],), 0.25)
x = v; b.verts.remove(x); x.is_valid, len(b.verts), len(b.faces), len(b.edges)
x = v; b.verts.remove(x); x.co
x = v; b.verts.remove(x); repr(x).split(" at")[0]
v is b.verts[5], v == b.verts[5], v == b.verts[4], hash(v) == hash(b.verts[5]), len({v, b.verts[5]}), v in b.verts, c.verts[0] in b.verts
v[3]
v[uv]
v.foo = 1
T.BMVert()
""",
    "BMEdge": NAMES % "BMEdge" + """
ids(e.verts), ids(e.link_faces), len(e.link_loops), e.seam, e.smooth, e.is_manifold, e.is_contiguous, e.is_convex, e.is_wire, e.is_boundary
[(ids(x.verts), x.is_manifold, x.is_convex, x.is_boundary) for x in c.edges]
e.calc_length(), [x.calc_length() for x in b.edges]
[x.calc_face_angle() for x in c.edges], [x.calc_face_angle_signed() for x in c.edges]
b.edges[0].calc_face_angle(3), b.edges[0].calc_face_angle(None)
b.edges[0].calc_face_angle()
b.edges[0].calc_face_angle_signed()
e.calc_tangent(e.link_loops[0])
e.calc_tangent(v)
e.other_vert(e.verts[0]).index, e.other_vert(b.verts[11])
e.other_vert(f)
e.seam = True; e.smooth = False; e.seam, e.smooth
e.select = True; ids(x for x in b.verts if x.select)
e.normal_update(); e.verts[0].normal
x = e; b.edges.remove(x); x.is_valid, len(b.edges), len(b.faces)
""",
    "BMFace": NAMES % "BMFace" + """
ids(f.verts), ids(f.edges), len(f.loops), f.normal, f.material_index, f.smooth, f.index, f.select, f.hide
f.calc_area(), f.calc_perimeter(), f.calc_center_median(), f.calc_center_median_weighted(), f.calc_center_bounds()
f.calc_tangent_edge(), f.calc_tangent_edge_pair(), f.calc_tangent_edge_diagonal(), f.calc_tangent_vert_diagonal()
f.normal_flip(); ids(f.verts), f.normal
f.material_index = 3; f.material_index
f.material_index = -1
f.material_index = 1.5
f.smooth = True; f.smooth
g = f.copy(); len(b.verts), len(b.edges), len(b.faces), [tuple(x.co) for x in g.verts]
g = f.copy(verts=False, edges=False); len(b.verts), len(b.edges), len(b.faces), ids(g.verts)
g = f.copy(verts=False); len(b.verts), len(b.edges), len(b.faces)
f.select_set(True); ids(x for x in b.verts if x.select), ids(x for x in b.edges if x.select)
f.hide_set(True); [x.hide for x in b.verts], [x.hide for x in b.edges], [x.hide for x in b.faces]

[setattr(q[uv], "uv", q.vert.co.xy) for q in f.loops]; g = b.faces[2]; g.copy_from_face_interp(f); [tuple(q[uv].uv) for q in g.loops]
f.normal = (1, 0, 0); f.normal_update(); f.normal
b.faces.active, setattr(b.faces, "active", f), b.faces.active.index
""",
    "BMLoop": NAMES % "BMLoop" + """
l.vert.index, l.edge.index, l.face.index, l.link_loop_next.vert.index, l.link_loop_prev.vert.index, l.link_loop_radial_next.vert.index, l.link_loop_radial_prev.face.index, len(l.link_loops), l.is_convex, l.index
l.calc_angle(), l.calc_normal(), l.calc_tangent()
l[uv].uv = (0.5, 0.25); l[uv].uv, l.link_loop_next[uv].uv
l[uv].uv.x = 3; l[uv].uv
l.tag = True; l.tag, l.is_valid
l.uv_select_vert = True; l.uv_select_vert, l.uv_select_edge
l.uv_select_edge_set(True); flags(b)
l.uv_select_vert_set(True); flags(b)
f.uv_select_set(True); flags(b)
l.co
b.faces.remove(f); l.is_valid
b.faces.remove(f); l.vert
""",
    "BMVertSeq": NAMES % "BMVertSeq" + """
b.verts[0].index, b.verts[-1].index, ids(b.verts[2:5]), len(b.verts), bool(b.verts)
b.verts[99]
b.verts["a"]
b.verts[::2]
b.verts.new((1, 2, 3)); b.verts[0]
x = b.verts.new(); x.co, x.index, x.normal, len(b.verts)
v[w] = 4; x = b.verts.new((1, 2, 3), v); x[w], x.co
b.verts.new((1, 2))
b.verts.new((1, 2, 3), 5)
b.verts.sort(key=lambda x: -x.co.x); [tuple(x.co) for x in b.verts], ids(b.verts), v.co, [[q.co.x for q in g.verts] for g in b.faces]
b.verts.sort(key=lambda x: x.co.y, reverse=True); b.verts.index_update(); full(b)
[setattr(x, "index", 50 - i) for i, x in enumerate(b.verts)]; b.verts.sort(); [tuple(x.co) for x in b.verts]
b.verts.sort(key=3)
b.verts.sort(key=lambda x: "a")
b.verts.remove(c.verts[0])
""",
    "BMEdgeSeq": NAMES % "BMEdgeSeq" + """
x = b.edges.new((b.verts[0], b.verts[6])); ids(x.verts), x.is_wire, len(b.edges)
b.edges.new((b.verts[0], b.verts[1]))
b.edges.new((b.verts[0],))
b.edges.new((b.verts[0], b.verts[0]))
b.edges.new((b.verts[0], c.verts[1]))
b.edges.new((b.verts[0], f))
b.edges.new(5)
b.edges.get((b.verts[0], b.verts[1])).index, b.edges.get((b.verts[0], b.verts[6])), b.edges.get((b.verts[0], b.verts[6]), 4)
b.edges.sort(key=lambda x: x.calc_length()); b.edges.index_update(); full(b)[1], ids(f.edges), ids(v.link_edges)
""",
    "BMFaceSeq": NAMES % "BMFaceSeq" + """
x = b.faces.new((b.verts[0], b.verts[5], b.verts[10])); ids(x.verts), len(b.faces), len(b.edges), x.normal, x.smooth, x.material_index
b.faces.new((b.verts[0], b.verts[1]))
b.faces.new([b.verts[0], b.verts[1], b.verts[5], b.verts[4]])
b.faces.new([b.verts[0], b.verts[1], b.verts[1]])
f.material_index = 2; f.smooth = True; x = b.faces.new((b.verts[0], b.verts[5], b.verts[10]), f); x.material_index, x.smooth, x.normal
b.faces.get([b.verts[0], b.verts[1], b.verts[5], b.verts[4]]).index, b.faces.get([b.verts[0], b.verts[1], b.verts[2]])
b.faces.sort(key=lambda x: -x.index); b.faces.index_update(); full(b)[2]
b.faces.active = v
b.faces.active = f; b.faces.remove(f); b.faces.active
""",
    "BMLoopSeq": NAMES % "BMLoopSeq" + """
type(b.loops.layers).__name__, b.loops.layers.uv.keys()
""",
    "BMElemSeq": NAMES % "BMElemSeq" + """
len(v.link_edges), v.link_edges[0].index, v.link_edges[-1].index, ids(v.link_edges[1:3]), type(v.link_edges).__name__, e in v.link_edges, bool(b.verts[0].link_loops)
v.link_edges[9]
v.link_edges[::2]
f.verts.index_update(); ids(f.verts), ids(b.verts)
ids(sorted(f.verts, key=lambda x: x.co.x))
""",
    "BMIter": NAMES % "BMIter" + """
i = iter(b.verts); type(i).__name__, next(i).index, next(i).index, len(list(i)), iter(i) is i
i = iter(f.verts); type(i).__name__, ids(i)
[x.index for x in b.faces for y in x.verts if y.index == 5]
""",
    "BMLayerAccessVert": NAMES % "BMLayerAccessVert" + """
b.verts.layers.float.keys(), b.verts.layers.int.keys(), b.verts.layers.shape.keys(), b.verts.layers.skin.keys(), type(b.verts.layers).__name__
""",
    "BMLayerAccessEdge": NAMES % "BMLayerAccessEdge" + """
q = b.edges.layers.int.new("n"); b.edges.ensure_lookup_table(); e = b.edges[4]; e[q] = 5; e[q], b.edges[0][q], b.edges.layers.int.keys()
""",
    "BMLayerAccessFace": NAMES % "BMLayerAccessFace" + """
q = b.faces.layers.float_vector.new("n"); b.faces.ensure_lookup_table(); f = b.faces[1]; f[q] = (1, 2, 3); f[q].x = 9; f[q], b.faces[0][q]
""",
    "BMLayerAccessLoop": NAMES % "BMLayerAccessLoop" + """
q = b.loops.layers.color.new("n"); b.faces.ensure_lookup_table(); f = b.faces[1]; l = f.loops[2]; l[q] = (1, 0.5, 0, 0.25); l[q], f.loops[0][q]
q = b.loops.layers.float_color.new("n"); b.faces.ensure_lookup_table(); f = b.faces[1]; l = f.loops[2]; l[q] = (1, 0.5, 0, 0.25); l[q], f.loops[0][q]
""",
    "BMLayerCollection": NAMES % "BMLayerCollection" + """
u = b.loops.layers.uv; u.keys(), len(u), "UV" in u, "q" in u, u.active.name, u["UV"].name, u[0].name, u.get("q", 3), u.is_singleton, [x.name for x in u.values()], [(k, x.name) for k, x in u.items()], [type(x).__name__ for x in u]
u = b.loops.layers.uv; u.new("UV").name, u.new().name, u.keys(), u.verify().name
u = b.loops.layers.uv; u["q"]
u = b.loops.layers.uv; u[7]
u = b.loops.layers.uv; u.remove(uv); u.keys(), u.active
u = b.loops.layers.uv; u.remove(w)
d = b.verts.layers.deform; d.is_singleton, d.active, d.verify().name, len(d)
d = b.verts.layers.deform; d.verify(); d.new()
[getattr(b.verts.layers, t).new().name for t in ("bool", "int", "float", "float_vector", "float_color", "color", "string")]
q = b.verts.layers.string.new("s"); b.verts.ensure_lookup_table(); v = b.verts[5]; v[q] = b"hey"; v[q], b.verts[0][q]
q = b.verts.layers.string.new("s"); b.verts.ensure_lookup_table(); v = b.verts[5]; v[q] = "hey"
q = b.verts.layers.bool.new("s"); b.verts.ensure_lookup_table(); v = b.verts[5]; v[q] = True; v[q], b.verts[0][q]
q = b.verts.layers.int.new("s"); b.verts.ensure_lookup_table(); v = b.verts[5]; v[q] = 1.5
v[w] = "a"
""",
    "BMLayerItem": NAMES % "BMLayerItem" + """
w.name, uv.name
v[w] = 3; q = b.verts.layers.float.new("x"); w = b.verts.layers.float["w"]; q.copy_from(w); b.verts.ensure_lookup_table(); b.verts[5][q], b.verts[0][q]
w.copy_from(uv)
w.copy_from(3)
w == b.verts.layers.float["w"]
""",
    "BMDeformVert": NAMES % "BMDeformVert" + """
d = b.verts.layers.deform.verify(); b.verts.ensure_lookup_table(); v = b.verts[5]; v[d][3] = 0.5; v[d][1] = 2; dict(v[d].items()), sorted(v[d].keys()), len(v[d]), 3 in v[d], 2 in v[d], v[d].get(3), v[d].get(9), v[d].get(9, 7), v[d][3]
d = b.verts.layers.deform.verify(); b.verts.ensure_lookup_table(); v = b.verts[5]; v[d][3]
d = b.verts.layers.deform.verify(); b.verts.ensure_lookup_table(); v = b.verts[5]; v[d][-1] = 1
d = b.verts.layers.deform.verify(); b.verts.ensure_lookup_table(); v = b.verts[5]; v[d]["a"] = 1
d = b.verts.layers.deform.verify(); b.verts.ensure_lookup_table(); v = b.verts[5]; v[d][3] = 0.5; del v[d][3]; len(v[d])
d = b.verts.layers.deform.verify(); b.verts.ensure_lookup_table(); v = b.verts[5]; del v[d][3]
d = b.verts.layers.deform.verify(); b.verts.ensure_lookup_table(); v = b.verts[5]; v[d][3] = 0.5; b.verts[0][d] = v[d]; b.verts[0][d].items(), v[d].clear(), v[d].items()
""",
    "BMLoopUV": NAMES % "BMLoopUV" + """
l[uv].uv, l[uv].pin_uv
l[uv].pin_uv = True; l[uv].pin_uv, f.loops[0][uv].pin_uv
l[uv].uv = (1, 2, 3)
l[uv].uv = (1, 2); f.loops[0][uv] = l[uv]; f.loops[0][uv].uv
l[uv] = 5
""",
    "BMVertSkin": NAMES % "BMVertSkin" + """
s = b.verts.layers.skin.verify(); b.verts.ensure_lookup_table(); v = b.verts[5]; v[s].radius, v[s].use_root, v[s].use_loose
s = b.verts.layers.skin.verify(); b.verts.ensure_lookup_table(); v = b.verts[5]; v[s].radius = (1, 2); v[s].use_root = True; v[s].use_loose = True; v[s].radius, v[s].use_root, v[s].use_loose
""",
    "BMEditSelSeq": NAMES % "BMEditSelSeq" + """
h = b.select_history; len(h), h.active, h.add(v), h.add(e), h.add(f), len(h), h.active.index, [type(x).__name__ for x in h], v in h, h[0].index, h[-1] is f
h = b.select_history; h.add(v); h.add(e); h.remove(v); len(h), h.discard(v), h.clear(), len(h)
h = b.select_history; h.remove(v)
h = b.select_history; h.add(3)
h = b.select_history; h.add(v); h.validate(); len(h)
b.select_history = [v, e]; len(b.select_history)
b.select_history[4]
""",
    "BMEditSelIter": NAMES % "BMEditSelIter" + """
b.select_history.add(v); i = iter(b.select_history); type(i).__name__, next(i).index, list(i)
""",
}
