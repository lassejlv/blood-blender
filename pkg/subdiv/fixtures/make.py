# SPDX-License-Identifier: GPL-3.0-or-later
"""Subdivides test meshes with the real Blender and writes what went in and what came out.

    blender --background --python make.py -- OUT_DIR [small|sweep|bench]

`small` makes the cases in this folder; `sweep` makes several hundred bigger ones that are not kept
in the repository; `bench` makes a few large ones and prints how long Blender takes. A case is a list of arrays: name length u8, name, kind u8 (0 i32, 1 f32), count
u32, data, all little-endian.
"""
import math
import os
import random
import struct
import sys

import bmesh
import bpy
import numpy as np

OUT, SET = (sys.argv[sys.argv.index("--") + 1:] + ["small"])[:2]
UV = ["NONE", "PRESERVE_CORNERS", "PRESERVE_CORNERS_AND_JUNCTIONS",
      "PRESERVE_CORNERS_JUNCTIONS_AND_CONCAVE", "PRESERVE_BOUNDARIES", "SMOOTH_ALL"]


def mesh_of(verts, faces, edges=()):
    me = bpy.data.meshes.new("m")
    me.from_pydata(verts, edges, faces)
    me.update(calc_edges=True)
    return me


def bm_mesh(fill):
    bm = bmesh.new()
    fill(bm)
    me = bpy.data.meshes.new("m")
    bm.to_mesh(me)
    bm.free()
    return me


def grid(n, m, bend=0.3):
    verts = [(x, y, bend * math.sin(x * 1.3 + y)) for y in range(m + 1) for x in range(n + 1)]
    faces = [(y * (n + 1) + x, y * (n + 1) + x + 1, (y + 1) * (n + 1) + x + 1, (y + 1) * (n + 1) + x)
             for y in range(m) for x in range(n)]
    return verts, faces


def fan(n):
    verts = [(0, 0, .4)] + [(math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n), .1 * (i % 3)) for i in range(n)]
    return mesh_of(verts, [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)])


def quad_star(n):
    verts = [(0, 0, .5)]
    for i in range(n):
        a = 2 * math.pi * i / n
        b = a + math.pi / n
        verts += [(math.cos(a), math.sin(a), 0), (1.4 * math.cos(b), 1.4 * math.sin(b), -.3)]
    return mesh_of(verts, [(0, 1 + 2 * i, 2 + 2 * i, 1 + 2 * ((i + 1) % n)) for i in range(n)])


def prism(n):
    lo = [(math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n), 0) for i in range(n)]
    hi = [(x * .7, y * .7, 1) for x, y, _ in lo]
    return mesh_of(lo + hi, [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
                   + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)])


def bent_grid(n, m):
    return mesh_of(*grid(n, m))


def fins(k):
    verts = [(0, 0, 0), (0, 0, 1)]
    faces = []
    for i in range(k):
        a = 2 * math.pi * i / k
        verts += [(math.cos(a), math.sin(a), 0), (math.cos(a), math.sin(a), 1.2)]
        faces.append((0, 2 + 2 * i, 3 + 2 * i, 1))
    return mesh_of(verts, faces)


def long_fins(k):
    """Fins of two quads each along one line: the middle vertex is a non-manifold crease."""
    verts = [(0, 0, 0), (0, .1, 1), (0, 0, 2)]
    faces = []
    for i in range(k):
        a = 2 * math.pi * i / k
        b = len(verts)
        verts += [(math.cos(a), math.sin(a), z) for z in (0, 1, 2)]
        faces += [(0, b, b + 1, 1), (1, b + 1, b + 2, 2)]
    return mesh_of(verts, faces)


def bowtie():
    return mesh_of([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, .2), (-1, 0, 0), (-1, -1, .3), (0, -1, 0)],
                   [(0, 1, 2, 3), (0, 4, 5, 6)])


def cubes_at_vertex():
    def fill(bm):
        bmesh.ops.create_cube(bm, size=1)
        g = bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.translate(bm, verts=g["verts"], vec=(1, 1, 1))
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.001)
    return bm_mesh(fill)


def cubes_at_edge():
    def fill(bm):
        bmesh.ops.create_cube(bm, size=1)
        g = bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.translate(bm, verts=g["verts"], vec=(1, 1, 0))
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.001)
    return bm_mesh(fill)


def flipped_grid():
    v, f = grid(3, 3)
    f[4] = f[4][::-1]
    f[1] = f[1][::-1]
    return mesh_of(v, f)


def mixed():
    """Triangles, quads and a pentagon with an open border."""
    return mesh_of([(0, 0, 0), (1, 0, .2), (2, 0, 0), (0, 1, .1), (1, 1, .5), (2, 1, 0), (0, 2, 0), (1, 2, .3), (2.5, 2, 0), (3, .5, -.2)],
                   [(0, 1, 4, 3), (1, 2, 4), (2, 5, 4), (3, 4, 7, 6), (4, 5, 9, 8, 7), (5, 2, 9)])


def loose():
    v, f = grid(2, 2)
    v = [(9, 9, 9)] + v + [(4, 0, 0), (5, 1, 0), (6, 0, 1), (7, 1, 1), (3, 3, 3), (6, -1, 0)]
    f = [tuple(i + 1 for i in q) for q in f]
    n = 10
    return mesh_of(v, f, [(n, n + 1), (n + 1, n + 2), (n + 2, n + 3), (9, n), (n + 2, n + 5)])


def wire():
    return mesh_of([(0, 0, 0), (1, 1, 0), (2, 0, 1), (3, 1, 1), (4, 4, 4)], [], [(0, 1), (1, 2), (3, 2)])


def primitive(op, **kw):
    return lambda: bm_mesh(lambda bm: getattr(bmesh.ops, op)(bm, **kw))


def blob(seed):
    """A closed mesh of mixed faces: an icosphere with random edges dissolved and faces poked."""
    rnd = random.Random(seed)

    def fill(bm):
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1)
        es = [e for e in bm.edges if rnd.random() < .35]
        bmesh.ops.dissolve_edges(bm, edges=es, use_verts=False)
        for v in bm.verts:
            v.co *= rnd.uniform(.8, 1.3)
        if seed % 2:
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if rnd.random() < .12], context="FACES")
    return bm_mesh(fill)


def soup(seed):
    """Random faces over few vertices: non-manifold nearly everywhere."""
    rnd = random.Random(seed)
    n = 9
    verts = [(rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1)) for _ in range(n)]
    faces, seen = [], set()
    for _ in range(9):
        f = tuple(rnd.sample(range(n), rnd.choice([3, 4, 4, 4, 5])))
        if frozenset(f) not in seen:
            seen.add(frozenset(f))
            faces.append(f)
    return mesh_of(verts, faces)


def crease(me, seed, edges=.4, verts=.15):
    rnd = random.Random(seed)
    pick = [.2, .35, .5, .6, .8, 1.0, 1.0]
    a = me.attributes.new("crease_edge", "FLOAT", "EDGE")
    a.data.foreach_set("value", [rnd.choice(pick) if rnd.random() < edges else 0. for _ in me.edges])
    b = me.attributes.new("crease_vert", "FLOAT", "POINT")
    b.data.foreach_set("value", [rnd.choice(pick) if rnd.random() < verts else 0. for _ in me.vertices])
    return me


def add_uv(me, seed, cut=.3, name="UVMap"):
    """A UV map from positions, with random faces moved away so that seams, darts and islands appear."""
    rnd = random.Random(seed)
    uv = me.uv_layers.new(name=name, do_init=False)
    for p in me.polygons:
        k = rnd.randrange(1, 4) if rnd.random() < cut else 0
        for li in p.loop_indices:
            x, y, z = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (x * .5 + z * .21 + k * 2, y * .5 + z * .13 + k)
    return me


def comeback():
    """A UV that comes back twice around a vertex, beside a semi-sharp edge."""
    me = quad_star(6)
    a = me.attributes.new("crease_edge", "FLOAT", "EDGE")
    a.data.foreach_set("value", [.2 if set(e.vertices) == {0, 7} else 0. for e in me.edges])
    uv = me.uv_layers.new(name="UVMap", do_init=False)
    for p, k in zip(me.polygons, (0, 1, 0, 0, 1, 1)):
        for li in p.loop_indices:
            x, y, z = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (x + 3 * k, y + .3 * z)
    return me


def dump(path, arrays):
    with open(path, "wb") as f:
        for name, data in arrays:
            data = np.asarray(data)
            kind = 1 if data.dtype.kind == "f" else 0
            data = data.astype("<f4" if kind else "<i4").ravel()
            f.write(struct.pack("<B", len(name)) + name.encode() + struct.pack("<BI", kind, len(data)) + data.tobytes())


def get(coll, prop, n, dtype):
    a = np.empty(len(coll) * n, dtype)
    if len(coll):
        coll.foreach_get(prop, a)
    return a


def topology(me, p):
    off = np.append(get(me.polygons, "loop_start", 1, "i4"), len(me.loops)).astype("i4")
    return [(p + "positions", get(me.vertices, "co", 3, "f4")), (p + "edges", get(me.edges, "vertices", 2, "i4")),
            (p + "face_offsets", off), (p + "corner_verts", get(me.loops, "vertex_index", 1, "i4")),
            (p + "corner_edges", get(me.loops, "edge_index", 1, "i4"))]


def values(me, name):
    a = me.attributes.get(name)
    return get(a.data, "value", 1, "f4") if a else np.zeros(0, "f4")


def run(name, me, level=2, quality=3, limit=True, simple=False, corners=False, uv="PRESERVE_CORNERS_AND_JUNCTIONS", creases=True):
    ob = bpy.data.objects.new("o", me)
    bpy.context.scene.collection.objects.link(ob)
    m = ob.modifiers.new("s", "SUBSURF")
    m.subdivision_type = "SIMPLE" if simple else "CATMULL_CLARK"
    m.levels, m.quality, m.use_limit_surface, m.use_creases = level, quality, limit, creases
    m.boundary_smooth = "PRESERVE_CORNERS" if corners else "ALL"
    m.uv_smooth = uv
    dg = bpy.context.evaluated_depsgraph_get()
    out = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
    arrays = [("settings", np.array([level, quality, limit, simple, corners, UV.index(uv), creases], "i4"))]
    arrays += topology(me, "") + [("edge_creases", values(me, "crease_edge")), ("vert_creases", values(me, "crease_vert"))]
    arrays += topology(out, "out_")
    for i, layer in enumerate(me.uv_layers):
        arrays += [(f"uv{i}", get(layer.data, "uv", 2, "f4")), (f"out_uv{i}", get(out.uv_layers[layer.name].data, "uv", 2, "f4"))]
    dump(os.path.join(OUT, name + ".bin"), arrays)
    bpy.data.meshes.remove(out)
    bpy.data.objects.remove(ob)


CUBE = primitive("create_cube", size=2)
SHAPES = {
    "cube": CUBE, "tetra": lambda: fan(3), "fan7": lambda: fan(7), "star3": lambda: quad_star(3), "star5": lambda: quad_star(5),
    "star8": lambda: quad_star(8), "prism5": lambda: prism(5), "prism3": lambda: prism(3), "grid": lambda: bent_grid(4, 3),
    "quad": lambda: bent_grid(1, 1), "tri": lambda: mesh_of([(0, 0, 0), (1, 0, 0), (0, 1, .5)], [(0, 1, 2)]),
    "ngon": lambda: mesh_of([(0, 0, 0), (2, 0, 0), (3, 1, .3), (2, 2, 0), (.5, 2, .4), (-1, 1, 0)], [(0, 1, 2, 3, 4, 5)]),
    "fins3": lambda: fins(3), "fins4": lambda: fins(4), "long_fins": lambda: long_fins(3), "bowtie": bowtie,
    "cubes_vertex": cubes_at_vertex, "cubes_edge": cubes_at_edge, "flipped": flipped_grid, "mixed": mixed, "loose": loose, "wire": wire,
    "monkey": primitive("create_monkey"), "ico": primitive("create_icosphere", subdivisions=2, radius=1),
    "sphere": primitive("create_uvsphere", u_segments=12, v_segments=7, radius=1),
}


def small():
    for name in ["cube", "tetra", "star5", "prism5", "grid", "quad", "tri", "ngon", "fins3", "long_fins", "bowtie", "cubes_vertex", "cubes_edge", "flipped", "mixed", "loose", "wire"]:
        run(name, SHAPES[name]())
    for level in range(1, 6):
        run(f"mixed_level{level}", add_uv(SHAPES["mixed"](), 3), level=level)
    for q in (1, 2, 5):
        run(f"star5_quality{q}", SHAPES["star5"](), quality=q)
    for i in range(6):
        run(f"uv{i}", add_uv(crease(SHAPES["mixed"](), i), i, .5), uv=UV[i])
        run(f"uv{i}_cube", add_uv(crease(CUBE(), i + 6), i + 6, .3), uv=UV[i], corners=i % 2 == 0)
    for i in range(4):
        run(f"crease{i}", crease(SHAPES[["cube", "grid", "prism5", "mixed"][i]](), i), corners=i % 2 == 1)
    run("simple", add_uv(SHAPES["mixed"](), 5), simple=True)
    run("recursive1", add_uv(crease(SHAPES["mixed"](), 5), 5), limit=False, level=1)
    run("recursive3", add_uv(crease(CUBE(), 5), 5), limit=False, level=3)
    run("soup", add_uv(soup(4), 4))
    run("comeback", comeback(), uv="SMOOTH_ALL")


def sweep():
    rnd = random.Random(1)
    n = 0
    makers = list(SHAPES.items()) + [(f"blob{i}", lambda i=i: blob(i)) for i in range(12)] + [(f"soup{i}", lambda i=i: soup(i)) for i in range(40)]
    for name, make in makers:
        for k in range(8):
            me = make()
            if k % 4 != 0:
                crease(me, n, rnd.choice([.1, .4, .9]), rnd.choice([0, .15, .5]))
            if k > 1 and len(me.polygons):
                add_uv(me, n, rnd.choice([0, .2, .5]))
                if k == 5:
                    add_uv(me, n + 1, .3, "Second")
            level = rnd.choice([1, 2, 2, 3, 3, 4, 5]) if len(me.polygons) < 60 else rnd.choice([1, 2, 3])
            run(f"{name}_{k}", me, level=level, quality=rnd.choice([1, 2, 3, 3, 3, 4, 5, 6]), limit=rnd.random() < .8,
                simple=rnd.random() < .1, corners=rnd.random() < .4, uv=rnd.choice(UV), creases=rnd.random() < .9)
            n += 1


def torus(n, m):
    verts = [((3 + math.cos(2 * math.pi * j / m)) * math.cos(2 * math.pi * i / n),
              (3 + math.cos(2 * math.pi * j / m)) * math.sin(2 * math.pi * i / n), math.sin(2 * math.pi * j / m))
             for i in range(n) for j in range(m)]
    return mesh_of(verts, [(i * m + j, ((i + 1) % n) * m + j, ((i + 1) % n) * m + (j + 1) % m, i * m + (j + 1) % m)
                           for i in range(n) for j in range(m)])


def bench():
    """Times the modifier alone. A Triangulate that skips quads keeps it from being the last one,
    which Blender would put off, and a Cast in front moves the vertices without a new topology."""
    for name, me, level in [("monkey", add_uv(SHAPES["monkey"](), 1, 0), 5), ("torus", torus(256, 256), 2),
                            ("ico", bm_mesh(lambda bm: bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1)), 2)]:
        run(name, me, level=1)
        ob = bpy.data.objects.new("o", me)
        bpy.context.scene.collection.objects.link(ob)
        cast = ob.modifiers.new("c", "CAST")
        m = ob.modifiers.new("s", "SUBSURF")
        m.levels = level
        ob.modifiers.new("t", "TRIANGULATE").min_vertices = 5
        times = []
        for i in range(12):
            cast.factor = .1 + .01 * i
            bpy.context.view_layer.update()
            dg = bpy.context.evaluated_depsgraph_get()
            times.append(ob.evaluated_get(dg).modifiers["s"].execution_time * 1000)
        faces = len(ob.evaluated_get(dg).data.polygons)
        print(f"{name}: {len(me.polygons)} faces, level {level}, {faces} out: first {times[0]:.1f} ms, moved {sorted(times[1:])[len(times) // 2 - 1]:.1f} ms")
        ob.modifiers.clear()


bpy.ops.wm.read_factory_settings(use_empty=True)
os.makedirs(OUT, exist_ok=True)
{"small": small, "sweep": sweep, "bench": bench}[SET]()
print("cases written to", OUT)
