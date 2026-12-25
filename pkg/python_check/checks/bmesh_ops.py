# SPDX-License-Identifier: GPL-3.0-or-later
"""Every operator of bmesh.ops: what it answers and the whole mesh after it."""
FRESH = True
SETUP = """
import bpy, bmesh, math
from mathutils import Matrix, Vector
O = bmesh.ops

def noise(i, k):
    x = math.sin(i * 12.9898 + k * 78.233) * 43758.5453
    return x - math.floor(x)

def fill(b, bump=0.15):
    b.verts.index_update(); b.edges.index_update(); b.faces.index_update()
    uv = b.loops.layers.uv.new("UV"); col = b.loops.layers.color.new("Col"); fcol = b.loops.layers.float_color.new("Colf"); w = b.verts.layers.float.new("w"); k = b.edges.layers.float.new("k"); t = b.faces.layers.int.new("t")
    for v in b.verts:
        v.co += Vector((noise(v.index, 1) - .5, noise(v.index, 2) - .5, noise(v.index, 3) - .5)) * bump
        v[w] = noise(v.index, 4)
    for e in b.edges:
        e[k] = noise(e.index, 5); e.seam = e.index % 5 == 0; e.smooth = e.index % 7 != 0
    n = 0
    for f in b.faces:
        f[t] = f.index * 3; f.material_index = f.index % 3; f.smooth = f.index % 2 == 0
        for l in f.loops:
            l[uv].uv = (noise(n, 6), noise(n, 7)); l[col] = [round(noise(n, 8 + i) * 255) / 255 for i in range(4)]; l[fcol] = [noise(n, 12 + i) for i in range(4)]; n += 1
    look(b); b.normal_update(); return b

def look(b):
    for s in (b.verts, b.edges, b.faces): s.index_update(); s.ensure_lookup_table()

def make(verts, edges, faces, bump=0.15):
    b = bmesh.new(); vs = [b.verts.new(v) for v in verts]; b.verts.index_update()
    for e in edges: b.edges.new([vs[i] for i in e])
    for f in faces: b.faces.new([vs[i] for i in f])
    return fill(b, bump)

def grid(n=4, m=4, bump=0.15):
    return make([(x, y, 0) for y in range(m) for x in range(n)], [], [(y * n + x, y * n + x + 1, y * n + n + x + 1, y * n + n + x) for y in range(m - 1) for x in range(n - 1)], bump)

def cube(bump=0.15):
    return make([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], [], [(0, 1, 3, 2), (2, 3, 7, 6), (6, 7, 5, 4), (4, 5, 1, 0), (2, 6, 4, 0), (7, 3, 1, 5)], bump)

def ngon(n=7, bump=0.0, dent=True):
    return make([((1 if i % 2 or not dent else .45) * math.cos(i * math.tau / n), (1 if i % 2 or not dent else .45) * math.sin(i * math.tau / n), 0) for i in range(n)], [], [tuple(range(n))], bump)

def rings(n=6, k=2, m=None, bump=0.1):
    at, es = [], []
    for j in range(k):
        q = m if m and j else n
        s = len(at); at += [(math.cos(i * math.tau / q), math.sin(i * math.tau / q), j) for i in range(q)]; es += [(s + i, s + (i + 1) % q) for i in range(q)]
    return make(at, es, [], bump)

def tube(n=6, k=3, bump=0.1):
    return make([(math.cos(i * math.tau / n), math.sin(i * math.tau / n), j) for j in range(k) for i in range(n)], [], [(j * n + i, j * n + (i + 1) % n, j * n + n + (i + 1) % n, j * n + n + i) for j in range(k - 1) for i in range(n)], bump)

def tris(n=4, m=4, bump=0.15):
    f = []
    for y in range(m - 1):
        for x in range(n - 1):
            a = y * n + x; f += [(a, a + 1, a + n + 1), (a, a + n + 1, a + n)] if (x + y) % 2 else [(a, a + 1, a + n), (a + 1, a + n + 1, a + n)]
    return make([(x, y, 0) for y in range(m) for x in range(n)], [], f, bump)

def name(x):
    if x is None: return None
    if not x.is_valid: return "gone"
    return type(x).__name__[2].lower() + str(x.index)

def state(b):
    uv = b.loops.layers.uv; col = b.loops.layers.color; fcol = b.loops.layers.float_color; w = b.verts.layers.float; k = b.edges.layers.float; t = b.faces.layers.int
    out = [(len(b.verts), len(b.edges), len(b.faces)), [tuple(v.co) for v in b.verts], [tuple(v.normal) for v in b.verts], [(tuple(v.index for v in e.verts), e.seam, e.smooth, e.select) for e in b.edges], [(tuple(v.index for v in f.verts), f.material_index, f.smooth, f.select) for f in b.faces], [tuple(f.normal) for f in b.faces], [v.select for v in b.verts], [name(x) for x in b.select_history]]
    if w: out.append([v[w[0]] for v in b.verts])
    if k: out.append([e[k[0]] for e in b.edges])
    if t: out.append([f[t[0]] for f in b.faces])
    if uv: out.append([tuple(l[uv[0]].uv) for f in b.faces for l in f.loops])
    if col: out.append([tuple(l[col[0]]) for f in b.faces for l in f.loops])
    if fcol: out.append([tuple(l[fcol[0]]) for f in b.faces for l in f.loops])
    return out

# These make edges in the order of a table by memory address, so Blender numbers them differently each time.
UNORDERED = {"extrude_edge_only", "extrude_face_region", "solidify", "spin", "create_uvsphere"}

def tidy(b):
    look(b); vs = sorted(b.verts, key=lambda v: [round(x, 4) for x in v.co])
    for i, v in enumerate(vs): v.index = i
    b.verts.sort()
    for i, e in enumerate(sorted(b.edges, key=lambda e: sorted(v.index for v in e.verts))): e.index = i
    b.edges.sort()
    for i, f in enumerate(sorted(b.faces, key=lambda f: sorted(v.index for v in f.verts))): f.index = i
    b.faces.sort()

def turned(f):
    i = min(range(len(f.loops)), key=lambda i: f.loops[i].vert.index); return f.loops[i:] + f.loops[:i]

def do(op, b, **kw):
    r = getattr(O, op)(b, **kw)
    if op in UNORDERED: return do_unordered(r, b)
    for s in (b.verts, b.edges, b.faces): s.index_update()
    if r is not None:
        r = {k: sorted((name(x), name(y) if hasattr(y, "index") else y) for x, y in v.items()) if isinstance(v, dict) else [name(x) for x in v] if isinstance(v, list) else name(v) for k, v in r.items()}
    return r, state(b)

def do_unordered(r, b):
    r = {k: [(type(x), tuple(x.co) if hasattr(x, "co") else tuple(sorted(tuple(v.co) for v in x.verts))) for x in v] for k, v in r.items()}
    tidy(b); s = state(b); uv = b.loops.layers.uv; col = b.loops.layers.color
    at = {**{(bmesh.types.BMVert, tuple(v.co)): name(v) for v in b.verts}, **{(type(x), tuple(sorted(tuple(v.co) for v in x.verts))): name(x) for q in (b.edges, b.faces) for x in q}}
    out = [s[0], s[1], s[2], [(tuple(sorted(e[0])),) + e[1:] for e in s[3]], [([l.vert.index for l in turned(f)], f.material_index, f.smooth, f.select, tuple(f.normal)) for f in b.faces], s[6], s[7]]
    if uv: out += [[tuple(l[uv[0]].uv) for f in b.faces for l in turned(f)], [tuple(l[col[0]]) for f in b.faces for l in turned(f)]] if col else []
    return {k: sorted(at.get(x, "gone") for x in v) for k, v in r.items()}, out

def some(s, *at): return [s[i] for i in at]
def every(b): return b.verts[:] + b.edges[:] + b.faces[:]
def around(b, *at):
    f = some(b.faces, *at); e = list(dict.fromkeys(e for x in f for e in x.edges)); v = list(dict.fromkeys(v for x in f for v in x.verts))
    return v + e + f
def row(b, *at): return [e for e in b.edges if all(v.index in at for v in e.verts)]
def pick(b, *at):
    for i in at: b.faces[i].select_set(True)
    b.select_history.add(b.faces[at[0]]); b.select_history.add(b.faces[at[0]].verts[0]); return b
TURN = Matrix.Rotation(.7, 4, Vector((1, 2, 3))) @ Matrix.Translation((.3, -.2, .5))
"""
CASES = {
    "smooth_vert": """
b = grid(); do("smooth_vert", b, verts=b.verts, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
b = grid(); do("smooth_vert", b, verts=some(b.verts, 5, 2, 9), factor=.8, use_axis_x=True, use_axis_z=True, mirror_clip_x=True, mirror_clip_z=True, clip_dist=.2)
""",
    "smooth_laplacian_vert": """
b = cube(); do("smooth_laplacian_vert", b, verts=b.verts, lambda_factor=.5, lambda_border=.1, use_x=True, use_y=True, use_z=True, preserve_volume=True)
b = grid(); do("smooth_laplacian_vert", b, verts=b.verts, lambda_factor=.2, lambda_border=.3, use_x=True, use_y=True, use_z=True)
b = grid(); do("smooth_laplacian_vert", b, verts=some(b.verts, 5, 6, 9), lambda_factor=1, use_z=True, use_y=True)
""",
    "recalc_face_normals": """
b = cube(); b.faces[2].normal_flip(); b.faces[4].normal_flip(); do("recalc_face_normals", b, faces=b.faces)
b = grid(); b.faces[2].normal_flip(); do("recalc_face_normals", b, faces=some(b.faces, 1, 2, 4))
""",
    "relax_edge_loops": """
b = tube(8, 4); do("relax_edge_loops", b, geom=row(b, *range(8, 16)), iterations=2, interpolation='CUBIC', even_spacing=True)
b = grid(6, 4); do("relax_edge_loops", b, geom=row(b, *range(6, 12)), iterations=1, interpolation='LINEAR')
""",
    "planar_faces": """
b = grid(); do("planar_faces", b, faces=b.faces, iterations=3, factor=.5)
b = cube(); do("planar_faces", b, faces=some(b.faces, 3, 1), iterations=1, factor=1)
""",
    "region_extend": """
b = grid(5, 5); do("region_extend", b, geom=around(b, 5))
b = grid(5, 5); do("region_extend", b, geom=around(b, 5), use_face_step=True)
b = grid(5, 5); do("region_extend", b, geom=around(b, 5, 6), use_faces=True)
b = grid(5, 5); do("region_extend", b, geom=around(b, 5), use_faces=True, use_face_step=True)
b = grid(5, 5); do("region_extend", b, geom=around(b, 5, 6, 9, 10, 4), use_contract=True)
b = grid(5, 5); do("region_extend", b, geom=around(b, 5, 6, 9, 10, 4), use_contract=True, use_face_step=True)
b = grid(5, 5); do("region_extend", b, geom=around(b, 5, 6, 9, 10, 4, 1, 2, 8), use_contract=True, use_faces=True)
b = grid(5, 5); do("region_extend", b, geom=around(b, 5, 6, 9, 10, 4, 1, 2, 8), use_contract=True, use_faces=True, use_face_step=True)
""",
    "rotate_edges": """
b = tris(); do("rotate_edges", b, edges=some(b.edges, 2, 7, 12), use_ccw=False)
b = grid(); do("rotate_edges", b, edges=[e for e in b.edges if not e.is_boundary][:4], use_ccw=True)
""",
    "reverse_faces": """
b = grid(); do("reverse_faces", b, faces=some(b.faces, 1, 5))
b = cube(); do("reverse_faces", b, faces=b.faces, flip_multires=True)
""",
    "flip_quad_tessellation": """
b = grid(); do("flip_quad_tessellation", b, faces=some(b.faces, 1, 5, 2))
""",
    "bisect_edges": """
b = grid(); do("bisect_edges", b, edges=some(b.edges, 3, 0, 7), cuts=2)
b = cube(); do("bisect_edges", b, edges=some(b.edges, 3, 0, 7), cuts=1, edge_percents={b.edges[0]: .2, b.edges[7]: .9})
""",
    "mirror": """
b = grid(); do("mirror", b, geom=every(b), axis='X', merge_dist=.2)
b = grid(); do("mirror", b, geom=around(b, 0, 1), matrix=TURN, axis='Y', merge_dist=.01, mirror_u=True, mirror_v=True)
b = cube(); do("mirror", b, geom=every(b), axis='Z', mirror_u=True, mirror_udim=True)
""",
    "find_doubles": """
b = grid(bump=.9); do("find_doubles", b, verts=b.verts, dist=.8)
b = grid(bump=.9); do("find_doubles", b, verts=b.verts[:12], keep_verts=some(b.verts, 1, 5, 9), dist=.9)
b = grid(bump=.9); do("find_doubles", b, verts=b.verts, use_connected=True, dist=.8)
b = grid(bump=.9); do("find_doubles", b, verts=b.verts[::-1], keep_verts=some(b.verts, 1, 5, 9), use_connected=True, dist=.8)
""",
    "remove_doubles": """
b = grid(bump=.9); do("remove_doubles", b, verts=b.verts, dist=.6)
b = grid(bump=.9); do("remove_doubles", b, verts=b.verts[:10], dist=.8, use_connected=True)
b = cube(); do("remove_doubles", b, verts=b.verts, dist=.001)
""",
    "circularize": """
b = grid(5, 5); do("circularize", b, geom=around(b, 5, 6, 9, 10), factor=1, custom_radius=0, fit_method=0, flatten=1, regular=True)
b = grid(5, 5, bump=.9); do("circularize", b, geom=around(b, 5, 6, 9, 10), factor=.6, fit_method=1, flatten=.3, angle=.4, lock_y=True)
b = tube(8, 4); do("circularize", b, geom=row(b, *range(8, 16)), factor=1, custom_radius=2, flatten=1)
""",
    "flatten": """
b = grid(5, 5); do("flatten", b, geom=around(b, 5, 6, 9, 10), factor=1, method=0)
b = grid(5, 5, bump=.9); do("flatten", b, geom=around(b, 5, 6, 9, 10), factor=.7, method=1, lock_x=True)
b = grid(5, 5, bump=.9); do("flatten", b, geom=around(b, 5, 6, 9, 10), factor=1, method=2, view_normal=(0, .6, .8))
b = cube(); do("flatten", b, geom=b.edges[:5], factor=1, method=0)
""",
    "collapse": """
b = grid(); do("collapse", b, edges=some(b.edges, 5, 6, 20), uvs=True)
b = cube(); do("collapse", b, edges=some(b.edges, 0))
""",
    "pointmerge_facedata": """
b = grid(); do("pointmerge_facedata", b, verts=some(b.verts, 5, 6, 9), vert_target=b.verts[6])
""",
    "average_vert_facedata": """
b = grid(); do("average_vert_facedata", b, verts=some(b.verts, 5, 6, 9))
""",
    "pointmerge": """
b = grid(); do("pointmerge", b, verts=some(b.verts, 5, 6, 9), merge_co=(1, 2, 3))
b = grid(); do("pointmerge", b, verts=some(b.verts, 5, 6), merge_co=(1, 2, 3), vert_target=b.verts[6])
""",
    "collapse_uvs": """
b = grid(); do("collapse_uvs", b, edges=some(b.edges, 5, 6, 20))
""",
    "weld_verts": """
b = grid(); do("weld_verts", b, targetmap={b.verts[5]: b.verts[6], b.verts[0]: b.verts[1]})
b = pick(grid(), 0, 4); do("weld_verts", b, targetmap={b.verts[5]: b.verts[6], b.verts[9]: b.verts[6]}, use_centroid=True)
b = grid(); do("weld_verts", b, targetmap={b.verts[0]: b.verts[5]}, average_vert_data=True)
""",
    "create_vert": """
b = cube(); do("create_vert", b, co=(1, 2, 3))
""",
    "curve_edge_loops_between_selected": """
b = grid(7, 4); do("curve_edge_loops_between_selected", b, geom=some(b.verts, 7, 10, 13), factor=1, regular=True)
b = grid(7, 4); do("curve_edge_loops_between_selected", b, geom=some(b.verts, 8, 10, 12), factor=.6, extend_loop=True, interpolation='LINEAR', lock_x=True)
""",
    "join_triangles": """
b = tris(5, 5); do("join_triangles", b, faces=b.faces, angle_face_threshold=3, angle_shape_threshold=3)
b = tris(5, 5); do("join_triangles", b, faces=b.faces[:20], angle_face_threshold=3, angle_shape_threshold=3, topology_influence=1.2, cmp_seam=True, cmp_sharp=True, cmp_materials=True)
""",
    "contextual_create": """
b = rings(5, 1); do("contextual_create", b, geom=b.edges, mat_nr=2, use_smooth=True)
b = rings(5, 1); do("contextual_create", b, geom=b.verts[:3])
b = rings(5, 1); do("contextual_create", b, geom=some(b.verts, 0, 2))
b = grid(); do("contextual_create", b, geom=around(b, 0, 1, 3))
""",
    "bridge_loops": """
b = rings(6, 2); do("bridge_loops", b, edges=b.edges)
b = rings(6, 2, 8); do("bridge_loops", b, edges=b.edges, twist_offset=1)
b = rings(6, 3); do("bridge_loops", b, edges=b.edges, use_cyclic=True)
b = rings(6, 4); do("bridge_loops", b, edges=b.edges, use_pairs=True)
b = rings(6, 2); do("bridge_loops", b, edges=b.edges, use_merge=True, merge_factor=.3)
b = rings(6, 1); do("bridge_loops", b, edges=b.edges)
""",
    "grid_fill": """
b = rings(12, 1); do("grid_fill", b, edges=some(b.edges, 0, 1, 2, 6, 7, 8), mat_nr=1, use_smooth=True)
b = rings(12, 1); do("grid_fill", b, edges=some(b.edges, 0, 1, 2, 6, 7, 8), use_interp_simple=True)
b = rings(6, 2); do("grid_fill", b, edges=b.edges)
""",
    "holes_fill": """
b = cube(); b.faces.remove(b.faces[2]); do("holes_fill", b, edges=b.edges, sides=4)
b = tube(6, 3); do("holes_fill", b, edges=b.edges, sides=5)
b = tube(6, 3); do("holes_fill", b, edges=b.edges)
""",
    "face_attribute_fill": """
b = grid(); do("face_attribute_fill", b, faces=some(b.faces, 1, 4), use_normals=True, use_data=True)
b = grid(); b.faces[4].normal_flip(); do("face_attribute_fill", b, faces=some(b.faces, 4), use_normals=True)
""",
    "edgeloop_fill": """
b = rings(6, 2); do("edgeloop_fill", b, edges=b.edges, mat_nr=1, use_smooth=True)
""",
    "edgenet_fill": """
b = make([(0, 0, 0), (1, 0, 0), (2, 0, 0), (0, 1, 0), (1, 1, 0), (2, 1, 0)], [(0, 1), (1, 2), (3, 4), (4, 5), (0, 3), (1, 4), (2, 5)], []); do("edgenet_fill", b, edges=b.edges, mat_nr=1, use_smooth=True, sides=0)
b = make([(0, 0, 0), (1, 0, 0), (2, 0, 0), (0, 1, 0), (1, 1, 0), (2, 1, 0)], [(0, 1), (1, 2), (3, 4), (4, 5), (0, 3), (1, 4), (2, 5)], []); do("edgenet_fill", b, edges=some(b.edges, 0, 2, 4, 5))
""",
    "edgenet_prepare": """
b = make([(0, 0, 0), (1, 0, 0), (2, 0, 0), (0, 1, 0), (1, 1, 0), (2, 1, 0)], [(0, 1), (1, 2), (3, 4), (4, 5)], []); do("edgenet_prepare", b, edges=b.edges)
b = make([(0, 0, 0), (1, 0, 0), (2, 1, 0), (0, 1, 0)], [(0, 1), (1, 2), (2, 3)], []); do("edgenet_prepare", b, edges=b.edges)
""",
    "rotate": """
b = cube(); do("rotate", b, cent=(1, 0, .5), matrix=Matrix.Rotation(.6, 3, 'Y'), verts=b.verts[:5])
b = cube(); do("rotate", b, cent=(1, 0, .5), matrix=Matrix.Rotation(.6, 4, 'Z'), verts=b.verts, space=TURN)
""",
    "translate": """
b = cube(); do("translate", b, vec=(1, 0, .5), verts=b.verts[:5])
b = cube(); do("translate", b, vec=(1, 0, .5), verts=b.verts, space=TURN)
""",
    "scale": """
b = cube(); do("scale", b, vec=(1, 0, .5), verts=b.verts[:5])
b = cube(); do("scale", b, vec=(1, 2, .5), verts=b.verts, space=TURN)
""",
    "transform": """
b = cube(); do("transform", b, matrix=TURN, verts=b.verts[:5])
b = cube(); do("transform", b, matrix=Matrix.Diagonal((1, 2, 3, 1)), verts=b.verts, space=TURN)
b = cube(); do("transform", b, verts=b.verts)
""",
    "fit_edge_loops_to_annotation": """
b = cube(); do("fit_edge_loops_to_annotation", b, geom=b.edges[:3], strokes=3)
b = tube(8, 4); do("fit_edge_loops_to_annotation", b, geom=row(b, *range(8, 15)), factor=.8, method='SPREAD')
b = grid(6, 4, bump=.9); do("fit_edge_loops_to_annotation", b, geom=row(b, *range(6, 12)), factor=1, method='SPREAD_EVENLY', lock_x=True)
b = grid(6, 4, bump=.9); do("fit_edge_loops_to_annotation", b, geom=row(b, *range(6, 12)), factor=1, method='PROJECT')
""",
    "object_load_bmesh": """
import bpy; m = bpy.data.meshes.new("m"); o = bpy.data.objects.new("o", m); b = cube(); O.object_load_bmesh(b, scene=bpy.context.scene, object=o); len(m.vertices), [tuple(e.vertices) for e in m.edges], [tuple(p.vertices) for p in m.polygons], [tuple(v.co) for v in m.vertices]
O.object_load_bmesh(cube(), object=3)
""",
    "bmesh_to_mesh": """
import bpy; m = bpy.data.meshes.new("m"); b = cube(); r = O.bmesh_to_mesh(b, mesh=m); r, len(m.vertices), [tuple(e.vertices) for e in m.edges], [tuple(p.vertices) for p in m.polygons], [tuple(v.co) for v in m.vertices], [a.name for a in m.attributes]
""",
    "mesh_to_bmesh": """
import bpy; m = bpy.data.meshes.new("m"); m.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, .5)], [], [(0, 1, 2, 3)]); b = bmesh.new(); do("mesh_to_bmesh", b, mesh=m)
import bpy; m = bpy.data.meshes.new("m"); m.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, .5)], [], [(0, 1, 2, 3)]); o = bpy.data.objects.new("o", m); b = cube(); do("mesh_to_bmesh", b, mesh=m, object=o, use_shapekey=True)
""",
    "extrude_discrete_faces": """
b = pick(grid(), 1, 4); do("extrude_discrete_faces", b, faces=some(b.faces, 1, 4, 0), use_select_history=True)
b = cube(); do("extrude_discrete_faces", b, faces=b.faces, use_normal_flip=True)
""",
    "extrude_edge_only": """
b = grid(); do("extrude_edge_only", b, edges=[e for e in b.edges if e.is_boundary][:5])
b = pick(grid(), 1); do("extrude_edge_only", b, edges=some(b.edges, 5, 6), use_normal_flip=True, use_select_history=True)
""",
    "extrude_vert_indiv": """
b = pick(cube(), 1); do("extrude_vert_indiv", b, verts=some(b.verts, 1, 5, 2), use_select_history=True)
""",
    "connect_verts": """
b = grid(); do("connect_verts", b, verts=some(b.verts, 0, 5, 10, 6, 9))
b = grid(); do("connect_verts", b, verts=some(b.verts, 0, 5, 10, 6, 9), faces_exclude=some(b.faces, 0), check_degenerate=True)
b = ngon(8); do("connect_verts", b, verts=some(b.verts, 1, 3, 6), check_degenerate=True)
""",
    "connect_verts_concave": """
b = ngon(8); do("connect_verts_concave", b, faces=b.faces)
b = ngon(11); do("connect_verts_concave", b, faces=b.faces)
""",
    "connect_verts_nonplanar": """
b = grid(bump=.5); do("connect_verts_nonplanar", b, faces=b.faces, angle_limit=.1)
b = ngon(9, .4); do("connect_verts_nonplanar", b, faces=b.faces, angle_limit=.2)
""",
    "connect_vert_pair": """
b = grid(5, 5, .02); do("connect_vert_pair", b, verts=some(b.verts, 0, 17))
b = grid(5, 5, .02); do("connect_vert_pair", b, verts=some(b.verts, 1, 17), faces_exclude=some(b.faces, 5), verts_exclude=some(b.verts, 7))
b = grid(5, 5, .02); do("connect_vert_pair", b, verts=some(b.verts, 1, 17, 3))
""",
    "extrude_face_region": """
b = pick(grid(), 1, 4); do("extrude_face_region", b, geom=around(b, 1, 4), use_select_history=True)
b = cube(); do("extrude_face_region", b, geom=around(b, 0, 1), edges_exclude={b.edges[0]}, use_normal_flip=True)
b = rings(5, 1); do("extrude_face_region", b, geom=b.edges[:3] + b.verts[:4], edges_exclude={b.edges[1]})
b = cube(); do("extrude_face_region", b, geom=around(b, 0), axis=0)
b = cube(); do("extrude_face_region", b, geom=around(b, 0), use_keep_orig=True, use_normal_from_adjacent=True)
b = cube(0); do("extrude_face_region", b, geom=b.faces[:1], use_dissolve_ortho_edges=True, skip_input_flip=True)
b = cube(); do("extrude_face_region", b, geom=around(b, 0), use_dissolve_ortho_edges=True)
b = rings(5, 1); do("extrude_face_region", b, geom=b.edges[:3] + b.verts[:4])
""",
    "dissolve_verts": """
b = grid(); do("dissolve_verts", b, verts=some(b.verts, 5, 2))
b = grid(); do("dissolve_verts", b, verts=some(b.verts, 5, 2, 10), use_face_split=True, use_boundary_tear=True)
""",
    "dissolve_edges": """
b = grid(); do("dissolve_edges", b, edges=some(b.edges, 5, 6, 12), use_verts=True, angle_threshold=math.pi)
b = grid(); do("dissolve_edges", b, edges=some(b.edges, 5, 6, 12), use_verts=True, use_face_split=True, angle_threshold=.2)
b = tris(); do("dissolve_edges", b, edges=some(b.edges, 2, 7, 11), use_verts=True, angle_threshold=math.pi, use_preserve_quads=True)
b = grid(); do("dissolve_edges", b, edges=some(b.edges, 5, 6, 12))
""",
    "dissolve_faces": """
b = grid(); do("dissolve_faces", b, faces=some(b.faces, 0, 1, 8, 5))
b = grid(); do("dissolve_faces", b, faces=some(b.faces, 0, 1, 3, 4), use_verts=True)
""",
    "dissolve_limit": """
b = grid(6, 5, .1); do("dissolve_limit", b, angle_limit=.2, verts=b.verts, edges=b.edges)
b = grid(6, 5, .1); do("dissolve_limit", b, angle_limit=.6, verts=b.verts, edges=b.edges, use_dissolve_boundaries=True, delimit={'NORMAL', 'MATERIAL'})
b = grid(6, 5, .1); do("dissolve_limit", b, angle_limit=3, verts=b.verts, edges=b.edges, delimit={'SEAM', 'SHARP'})
""",
    "dissolve_degenerate": """
b = grid(bump=.9); do("dissolve_degenerate", b, edges=b.edges, dist=.5)
b = make([(0, 0, 0), (1, 0, 0), (2, 0, 0), (1, 1, 0), (1, -1, 0)], [], [(0, 1, 2), (0, 2, 3), (1, 0, 4), (2, 1, 4)], 0); do("dissolve_degenerate", b, edges=b.edges, dist=.01)
""",
    "triangulate": """
b = grid(); do("triangulate", b, faces=b.faces)
b = cube(); do("triangulate", b, faces=some(b.faces, 4, 0, 2), quad_method='SHORT_EDGE')
b = ngon(9); do("triangulate", b, faces=b.faces, quad_method='FIXED', ngon_method='EAR_CLIP')
b = ngon(9); do("triangulate", b, faces=b.faces)
b = grid(); do("triangulate", b, faces=b.faces, quad_method='ALTERNATE')
b = grid(); do("triangulate", b, faces=b.faces, quad_method='LONG_EDGE')
""",
    "unsubdivide": """
b = grid(7, 7); do("unsubdivide", b, verts=b.verts, iterations=2)
b = grid(7, 7); do("unsubdivide", b, verts=b.verts[:24], iterations=1)
""",
    "subdivide_edges": """
b = grid(); do("subdivide_edges", b, edges=b.edges, cuts=1, use_grid_fill=True)
b = cube(); do("subdivide_edges", b, edges=b.edges, cuts=3, use_grid_fill=True, smooth=1, smooth_falloff='SMOOTH', use_smooth_even=True)
b = grid(); do("subdivide_edges", b, edges=some(b.edges, 5, 6, 9), cuts=2, quad_corner_type='INNER_VERT', use_single_edge=True)
b = grid(); do("subdivide_edges", b, edges=some(b.edges, 5, 6, 9), cuts=2, quad_corner_type='PATH', fractal=.4, along_normal=.3, seed=7)
b = tris(); do("subdivide_edges", b, edges=b.edges, cuts=2, use_grid_fill=True)
b = tris(); do("subdivide_edges", b, edges=b.edges[:9], cuts=2, use_only_quads=True, quad_corner_type='FAN')
b = cube(); do("subdivide_edges", b, edges=some(b.edges, 0, 3, 5), cuts=1, edge_percents={b.edges[0]: .2, b.edges[5]: .7}, quad_corner_type='FAN')
b = cube(); do("subdivide_edges", b, edges=some(b.edges, 0, 3, 5), cuts=2, custom_patterns={b.faces[0]: 3})
""",
    "subdivide_edgering": """
b = tube(6, 2); do("subdivide_edgering", b, edges=[e for e in b.edges if not e.is_boundary], cuts=3, interp_mode='PATH', smooth=1, profile_shape='SMOOTH', profile_shape_factor=.3)
b = tube(6, 2); do("subdivide_edgering", b, edges=[e for e in b.edges if not e.is_boundary], cuts=2)
b = tube(6, 2); do("subdivide_edgering", b, edges=[e for e in b.edges if not e.is_boundary], cuts=2, interp_mode='SURFACE', smooth=.7, profile_shape='SPHERE', profile_shape_factor=-.2)
b = tube(6, 2); do("subdivide_edgering", b, edges=b.edges[:1], cuts=2)
""",
    "bisect_plane": """
b = cube(); do("bisect_plane", b, geom=every(b), plane_co=(.1, 0, 0), plane_no=(1, .3, .2), dist=.001)
b = cube(); do("bisect_plane", b, geom=every(b), plane_co=(.1, 0, 0), plane_no=(1, .3, .2), clear_outer=True)
b = grid(); do("bisect_plane", b, geom=around(b, 0, 1, 4, 5), plane_co=(1.1, .5, 0), plane_no=(1, .3, .2), dist=.2, use_snap_center=True, clear_inner=True)
b = cube(); do("bisect_plane", b, geom=every(b))
""",
    "delete": """
b = grid(); do("delete", b, geom=some(b.verts, 5, 0))
b = grid(); do("delete", b, geom=some(b.edges, 5, 0), context='EDGES')
b = grid(); do("delete", b, geom=some(b.faces, 5, 0), context='FACES_ONLY')
b = grid(); do("delete", b, geom=some(b.edges, 5, 0), context='EDGES_FACES')
b = grid(); do("delete", b, geom=some(b.faces, 5, 0, 1), context='FACES')
b = grid(); do("delete", b, geom=some(b.faces, 5, 0, 1), context='FACES_KEEP_BOUNDARY')
b = grid(); do("delete", b, geom=around(b, 4), context='TAGGED_ONLY')
""",
    "duplicate": """
b = pick(grid(), 1, 4); do("duplicate", b, geom=around(b, 1, 4), use_select_history=True)
b = cube(); do("duplicate", b, geom=some(b.verts, 1) + some(b.edges, 6, 7), use_edge_flip_from_face=True)
b = cube(); c = bmesh.new(); r = O.duplicate(b, geom=around(b, 1), dest=c); look(c); {k: len(v) for k, v in r.items()}, state(c), state(b)
""",
    "split": """
b = grid(); do("split", b, geom=around(b, 1, 4))
b = grid(); do("split", b, geom=around(b, 1, 4), use_only_faces=True)
b = cube(); c = bmesh.new(); r = O.split(b, geom=around(b, 1), dest=c); look(b); look(c); {k: len(v) for k, v in r.items()}, state(c), state(b)
""",
    "spin": """
b = rings(5, 1); do("spin", b, geom=b.edges[:3] + b.verts[:4], cent=(2, 0, 0), axis=(0, 1, .2), angle=1.2, steps=3, dvec=(.1, .2, 0))
b = grid(); do("spin", b, geom=around(b, 1), cent=(2, 0, 0), axis=(0, 1, .2), angle=1.2, steps=2, use_duplicate=True, space=TURN)
b = rings(5, 1); do("spin", b, geom=b.edges[:3] + b.verts[:4], cent=(0, 0, 3), axis=(0, 1, 0), angle=math.tau, steps=5, use_merge=True, use_normal_flip=True)
""",
    "rotate_uvs": """
b = grid(); do("rotate_uvs", b, faces=some(b.faces, 1, 5))
b = grid(); do("rotate_uvs", b, faces=some(b.faces, 1, 5), use_ccw=True)
""",
    "reverse_uvs": """
b = grid(); do("reverse_uvs", b, faces=some(b.faces, 1, 5))
""",
    "rotate_colors": """
b = grid(); do("rotate_colors", b, faces=some(b.faces, 1, 5))
b = grid(); do("rotate_colors", b, faces=some(b.faces, 1, 5), use_ccw=True, color_index=1)
b = grid(); do("rotate_colors", b, faces=some(b.faces, 1, 5), use_ccw=True, color_index=2)
""",
    "reverse_colors": """
b = grid(); do("reverse_colors", b, faces=some(b.faces, 1, 5))
b = grid(); do("reverse_colors", b, faces=some(b.faces, 1, 5), color_index=1)
""",
    "split_edges": """
b = grid(); do("split_edges", b, edges=some(b.edges, 5, 6, 9, 12))
b = cube(); do("split_edges", b, edges=b.edges[:7], verts=some(b.verts, 0, 1, 2), use_verts=True)
""",
    "create_grid": """
b = grid(3, 3); do("create_grid", b, x_segments=3, y_segments=2, size=1.5, matrix=TURN, calc_uvs=True)
b = bmesh.new(); do("create_grid", b, x_segments=2, y_segments=4, size=1)
""",
    "create_uvsphere": """
b = bmesh.new(); do("create_uvsphere", b, u_segments=6, v_segments=4, radius=1.5)
b = cube(); do("create_uvsphere", b, u_segments=5, v_segments=5, radius=1.5, matrix=TURN, calc_uvs=True)
""",
    "create_quadsphere": """
b = bmesh.new(); do("create_quadsphere", b, segments=3, radius=1.5, matrix=TURN)
b = cube(); do("create_quadsphere", b, segments=4, radius=1.5, matrix=TURN, method='EVEN_ANGLE', calc_uvs=True)
""",
    "create_icosphere": """
b = bmesh.new(); do("create_icosphere", b, subdivisions=1, radius=1.5, matrix=TURN)
b = cube(); do("create_icosphere", b, subdivisions=3, radius=1.5, matrix=TURN, calc_uvs=True)
""",
    "create_monkey": """
b = bmesh.new(); do("create_monkey", b, matrix=TURN)
b = cube(); do("create_monkey", b, matrix=TURN, calc_uvs=True)
""",
    "create_cone": """
b = bmesh.new(); do("create_cone", b, segments=6, radius1=1, radius2=.5, depth=2, matrix=TURN)
b = cube(); do("create_cone", b, segments=6, radius1=1, radius2=.5, depth=2, matrix=TURN, cap_ends=True, calc_uvs=True)
b = cube(); do("create_cone", b, segments=6, radius1=1, radius2=0, depth=2, matrix=TURN, cap_ends=True, cap_tris=True, calc_uvs=True)
b = cube(); do("create_cone", b)
""",
    "create_circle": """
b = bmesh.new(); do("create_circle", b, segments=6, radius=1, matrix=TURN)
b = cube(); do("create_circle", b, segments=6, radius=1, matrix=TURN, cap_ends=True, calc_uvs=True)
b = cube(); do("create_circle", b, segments=5, radius=1, matrix=TURN, cap_ends=True, cap_tris=True, calc_uvs=True)
""",
    "create_cube": """
b = bmesh.new(); do("create_cube", b, size=2)
b = grid(); do("create_cube", b, matrix=TURN, calc_uvs=True)
""",
    "bevel": """
b = cube(); do("bevel", b, geom=b.edges, offset=.2, segments=1, profile=.5, affect='EDGES', loop_slide=True, material=-1)
b = cube(); do("bevel", b, geom=b.edges, offset=.2, segments=3, profile=.7, affect='EDGES', offset_type='WIDTH', clamp_overlap=True, material=1, mark_seam=True, mark_sharp=True)
b = cube(); do("bevel", b, geom=b.verts[:3], offset=.2, segments=2, profile=.5, affect='VERTICES', material=-1)
b = cube(); do("bevel", b, geom=some(b.edges, 0, 1, 5), offset=20, segments=2, profile=.5, affect='EDGES', offset_type='PERCENT', miter_outer='ARC', miter_inner='ARC', spread=.1, material=-1)
b = cube(); do("bevel", b, geom=b.edges, offset=.2, segments=2, profile=.5, affect='EDGES', vmesh_method='CUTOFF', harden_normals=True, face_strength_mode='ALL', material=-1)
b = cube(); O.bevel(b, geom=b.edges, offset=.2, segments=2, profile=.5, affect='EDGES', harden_normals=True, material=-1); m = bpy.data.meshes.new("m"); b.to_mesh(m); [tuple(c.vector) for c in m.corner_normals], [tuple(x.value) for x in m.attributes["custom_normal"].data], [e.use_edge_sharp for e in m.edges]
b = cube(); do("bevel", b, geom=b.edges, offset=.2, custom_profile=3)
""",
    "beautify_fill": """
b = tris(5, 5, .4); do("beautify_fill", b, faces=b.faces, edges=b.edges)
b = tris(5, 5, .4); do("beautify_fill", b, faces=b.faces[:14], edges=[e for e in b.edges if not e.is_boundary], method='ANGLE')
""",
    "triangle_fill": """
b = rings(7, 1); do("triangle_fill", b, edges=b.edges, use_beauty=True)
b = rings(7, 1); do("triangle_fill", b, edges=b.edges, normal=(0, 0, -1))
b = rings(7, 1); do("triangle_fill", b, edges=b.edges, use_dissolve=True)
""",
    "solidify": """
b = grid(); do("solidify", b, geom=b.faces, thickness=.2)
b = cube(); do("solidify", b, geom=around(b, 0, 1), thickness=-.3)
""",
    "inset_individual": """
b = grid(); do("inset_individual", b, faces=some(b.faces, 1, 4), thickness=.1, depth=.2, use_even_offset=True, use_interpolate=True)
b = grid(); do("inset_individual", b, faces=some(b.faces, 1, 4), thickness=.1, use_relative_offset=True)
""",
    "inset_region": """
b = grid(); do("inset_region", b, faces=some(b.faces, 1, 4), thickness=.1, depth=.2, use_even_offset=True, use_interpolate=True, use_boundary=True)
b = grid(5, 5); do("inset_region", b, faces=some(b.faces, 5, 6, 9), faces_exclude=some(b.faces, 1), thickness=.1, use_outset=True, use_relative_offset=True)
b = grid(5, 5); do("inset_region", b, faces=some(b.faces, 5, 6, 9), thickness=.1, use_edge_rail=True, use_interpolate=True)
""",
    "offset_edgeloops": """
b = grid(5, 5); do("offset_edgeloops", b, edges=row(b, 6, 7, 8))
b = grid(5, 5); do("offset_edgeloops", b, edges=row(b, 6, 7, 8), use_cap_endpoint=True)
""",
    "wireframe": """
b = cube(); do("wireframe", b, faces=b.faces, thickness=.2, offset=.1, use_replace=True, use_even_offset=True)
b = grid(); do("wireframe", b, faces=b.faces, thickness=.1, use_boundary=True, use_relative_offset=True, use_crease=True, crease_weight=.7, material_offset=1)
""",
    "poke": """
b = grid(); do("poke", b, faces=some(b.faces, 1, 4), offset=.2)
b = grid(); do("poke", b, faces=some(b.faces, 1, 4), offset=.2, center_mode='MEAN', use_relative_offset=True)
b = ngon(7); do("poke", b, faces=b.faces, center_mode='BOUNDS')
""",
    "convex_hull": """
b = cube(.5); b.faces.remove(b.faces[0]); look(b); do("convex_hull", b, input=every(b))
b = cube(0); do("convex_hull", b, input=every(b), use_existing_faces=True)
b = tris(); do("convex_hull", b, input=b.verts)
b = cube(); do("convex_hull", b, input=b.verts[:2])
""",
    "space_edge_loops_evenly": """
b = tube(8, 4); do("space_edge_loops_evenly", b, geom=row(b, *range(8, 16)), factor=1, interpolation='CUBIC')
b = grid(6, 4); do("space_edge_loops_evenly", b, geom=row(b, *range(6, 12)), factor=.5, interpolation='LINEAR', lock_y=True)
""",
    "symmetrize": """
b = cube(); do("symmetrize", b, input=every(b), direction='X', dist=.01)
b = cube(); do("symmetrize", b, input=every(b), direction='-Y')
b = grid(); do("transform", b, matrix=Matrix.Translation((-1.4, -1.6, 0)), verts=b.verts); do("symmetrize", b, input=every(b), direction='Z', dist=.05, use_shapekey=True)
""",
}
