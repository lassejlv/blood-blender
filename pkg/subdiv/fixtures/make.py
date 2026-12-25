# SPDX-License-Identifier: GPL-3.0-or-later
"""Subdivides test meshes with the real Blender and writes what went in and what came out.

    blender --background --python make.py -- OUT_DIR [small|sweep|bench|parity]
    xvfb-run -a blender -t 1 --factory-startup --gpu-backend opengl --python make.py -- OUT_DIR [multires|multires_sweep]

`small` makes the cases in this folder; `sweep` makes several hundred bigger ones that are not kept
in the repository; `bench` makes a few large ones and prints how long Blender takes. The multires
sets go through sculpt mode, which needs a window, and one thread, because Blender's threads race
for points that several faces share. A case is a list of arrays: name length u8, name, kind u8 (0 i32, 1 f32), count
u32, data, all little-endian.
"""
import json
import math
import os
import random
import struct
import sys
import traceback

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


TYPES = {"FLOAT": ("value", 1, "f4"), "FLOAT2": ("vector", 2, "f4"), "FLOAT_VECTOR": ("vector", 3, "f4"),
         "FLOAT_COLOR": ("color", 4, "f4"), "BYTE_COLOR": ("color_srgb", 4, "f4"), "QUATERNION": ("value", 4, "f4"),
         "INT": ("value", 1, "i4"), "INT32_2D": ("value", 2, "i4"), "INT16_2D": ("value", 2, "i4"), "INT8": ("value", 1, "i4"),
         "BOOLEAN": ("value", 1, "i4")}


def add_attributes(me, seed, normals=True):
    """One attribute of every type on every domain, two vertex groups, and custom normals."""
    rnd = random.Random(seed)
    for domain in ("POINT", "EDGE", "FACE", "CORNER"):
        for kind, (prop, width, dtype) in TYPES.items():
            if kind == "FLOAT2" and domain == "CORNER":
                continue  # that is a UV map
            a = me.attributes.new(f"{domain}_{kind}", kind, domain)
            n = len(a.data) * width
            if kind == "BYTE_COLOR":
                data = [rnd.randrange(256) / 255 for _ in range(n)]
            elif kind == "BOOLEAN":
                data = [rnd.random() < .4 for _ in range(n)]
            elif kind == "QUATERNION":
                data = []
                for _ in a.data:
                    q = [rnd.gauss(0, 1) for _ in range(4)]
                    data += [x / math.sqrt(sum(y * y for y in q)) for x in q]
            elif dtype == "i4":
                top = 120 if kind == "INT8" else 30000 if kind == "INT16_2D" else 1000000
                data = [rnd.randint(-top, top) for _ in range(n)]
            else:
                data = [rnd.uniform(-2, 2) for _ in range(n)]
            a.data.foreach_set(prop, data)
    if not normals:
        return me
    normals = []
    for loop in me.loops:
        x, y, z = me.corner_normals[loop.index].vector
        v = (x + rnd.uniform(-.4, .4), y + rnd.uniform(-.4, .4), z + rnd.uniform(-.4, .4))
        k = math.sqrt(sum(c * c for c in v))
        normals.append([c / k for c in v])
    me.normals_split_custom_set(normals)
    return me


def attribute_arrays(me, p):
    out = []
    for a in me.attributes:
        head = a.name.split("_")[0]
        if head in ("POINT", "EDGE", "FACE", "CORNER"):
            prop, width, dtype = TYPES[a.data_type]
            if a.data_type == "BYTE_COLOR":
                out.append((p + a.name, np.round(get(a.data, prop, width, "f4") * 255).astype("i4")))
            elif a.data_type == "BOOLEAN":
                out.append((p + a.name, get(a.data, prop, width, "?").astype("i4")))
            else:
                out.append((p + a.name, get(a.data, prop, width, dtype)))
    return out


def group_arrays(me, p):
    groups = [sorted((g.group, g.weight) for g in v.groups) for v in me.vertices]
    return [(p + "group_offsets", np.append(0, np.cumsum([len(g) for g in groups])).astype("i4")),
            (p + "groups", np.array([i for g in groups for i, _ in g], "i4")),
            (p + "group_weights", np.array([w for g in groups for _, w in g], "f4"))]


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


def run(name, me, level=2, quality=3, limit=True, simple=False, corners=False, uv="PRESERVE_CORNERS_AND_JUNCTIONS", creases=True, attributes=None):
    ob = bpy.data.objects.new("o", me)
    if attributes is not None:
        add_attributes(me, attributes)
        rnd = random.Random(attributes)
        for g in range(3):
            vg = ob.vertex_groups.new(name=f"g{g}")
            for v in range(len(me.vertices)):
                if rnd.random() < .5:
                    vg.add([v], rnd.random(), "REPLACE")
    bpy.context.scene.collection.objects.link(ob)
    m = ob.modifiers.new("s", "SUBSURF")
    m.subdivision_type = "SIMPLE" if simple else "CATMULL_CLARK"
    m.levels, m.quality, m.use_limit_surface, m.use_creases = level, quality, limit, creases
    m.boundary_smooth = "PRESERVE_CORNERS" if corners else "ALL"
    m.uv_smooth = uv
    m.use_custom_normals = attributes is not None
    dg = bpy.context.evaluated_depsgraph_get()
    out = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
    arrays = [("settings", np.array([level, quality, limit, simple, corners, UV.index(uv), creases], "i4"))]
    arrays += topology(me, "") + [("edge_creases", values(me, "crease_edge")), ("vert_creases", values(me, "crease_vert"))]
    arrays += topology(out, "out_")
    for i, layer in enumerate(me.uv_layers):
        arrays += [(f"uv{i}", get(layer.data, "uv", 2, "f4")), (f"out_uv{i}", get(out.uv_layers[layer.name].data, "uv", 2, "f4"))]
    arrays.append(("out_vert_normals", get(out.vertex_normals, "vector", 3, "f4")))
    arrays.append(("out_face_normals", get(out.polygon_normals, "vector", 3, "f4")))
    if attributes is not None:
        arrays += attribute_arrays(me, "") + attribute_arrays(out, "out_") + group_arrays(me, "") + group_arrays(out, "out_")
        arrays += [("corner_normals", get(me.corner_normals, "vector", 3, "f4")), ("out_corner_normals", get(out.corner_normals, "vector", 3, "f4"))]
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
    run("attributes_mixed", SHAPES["mixed"](), attributes=1)
    run("attributes_loose", SHAPES["loose"](), level=1, attributes=2)
    run("attributes_prism", SHAPES["prism5"](), level=1, attributes=3)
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
                attributes=n if k == 7 and len(me.vertices) < 60 else None, simple=rnd.random() < .1, corners=rnd.random() < .4, uv=rnd.choice(UV), creases=rnd.random() < .9)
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
    def time(name, ob, m):
        cast = ob.modifiers.new("c", "CAST")
        ob.modifiers.move(len(ob.modifiers) - 1, 0)
        ob.modifiers.new("t", "TRIANGULATE").min_vertices = 5
        times = []
        for i in range(12):
            cast.factor = .1 + .01 * i
            bpy.context.view_layer.update()
            dg = bpy.context.evaluated_depsgraph_get()
            times.append(ob.evaluated_get(dg).modifiers[m.name].execution_time * 1000)
        faces = len(ob.evaluated_get(dg).data.polygons)
        print(f"{name}: {len(ob.data.polygons)} faces, {faces} out: first {times[0]:.1f} ms, moved {sorted(times[1:])[len(times) // 2 - 1]:.1f} ms")
        ob.modifiers.clear()

    for name, me, level, attributes in [
            ("monkey", add_uv(SHAPES["monkey"](), 1, 0), 5, None), ("torus", torus(256, 256), 2, None),
            ("ico", bm_mesh(lambda bm: bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1)), 2, None),
            ("attributes", torus(128, 128), 2, 1)]:
        run(name, me, level=1, attributes=attributes)
        ob = bpy.data.objects.new("o", me)
        bpy.context.scene.collection.objects.link(ob)
        if attributes is not None:
            for g in range(3):
                ob.vertex_groups.new(name=f"g{g}")
        m = ob.modifiers.new("s", "SUBSURF")
        m.levels = level
        time(name, ob, m)

    me = torus(64, 64)
    ob = bpy.data.objects.new("o", me)
    bpy.context.scene.collection.objects.link(ob)
    activate(ob)
    m = ob.modifiers.new("M", "MULTIRES")
    for _ in range(4):
        bpy.ops.object.multires_subdivide(modifier="M", mode="CATMULL_CLARK")
    smooth = shape_of(ob, 4)
    reshape(ob, 4, smooth + np.random.default_rng(1).uniform(-.02, .02, smooth.size).astype("f4"))
    arrays = [("settings", np.array([4, 4, 1, 0, 0, 2, 1], "i4"))] + topology(me, "")
    activate(ob)
    dump(os.path.join(OUT, "multires.bin"), arrays + [("disps", grids(twin(ob)))])
    m.levels = 4
    time("multires", ob, m)


def evaluated(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    return bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)


def shape_of(ob, level):
    """The mesh the multires modifier makes at a level."""
    ob.modifiers["M"].levels = level
    me = evaluated(ob)
    co = get(me.vertices, "co", 3, "f4")
    bpy.data.meshes.remove(me)
    return co


def activate(ob):
    bpy.context.view_layer.update()
    for o in bpy.context.scene.objects:
        o.select_set(o == ob)
    bpy.context.view_layer.objects.active = ob


def twin(ob):
    """A copy to work on, displacement included."""
    new = ob.copy()
    new.data = ob.data.copy()
    bpy.context.scene.collection.objects.link(new)
    activate(new)
    return new


def grids(ob):
    """The displacement grids of a multires object, by way of an external file. Spoils the object."""
    path = os.path.join(OUT, "grids.btx")
    activate(ob)
    bpy.ops.object.multires_external_save(filepath=path, modifier="M")
    with open(path, "rb") as f:
        data = f.read()
    os.remove(path)
    corners = len(ob.data.loops)
    area = (2 ** (ob.modifiers["M"].total_levels - 1) + 1) ** 2
    return np.frombuffer(data[-corners * area * 12:], "<f4").copy()


def reshape(ob, level, co):
    """Moves the vertices a level has to `co`."""
    ob.modifiers["M"].levels = level
    other = bpy.data.objects.new("t", evaluated(ob))
    other.data.vertices.foreach_set("co", co)
    bpy.context.scene.collection.objects.link(other)
    activate(ob)
    other.select_set(True)
    bpy.ops.object.multires_reshape(modifier="M")
    bpy.data.objects.remove(other)


def run_multires(name, me, seed, top=3, quality=3, corners=False, creases=True):
    noise = np.random.default_rng(seed)
    ob = bpy.data.objects.new("o", me)
    bpy.context.scene.collection.objects.link(ob)
    activate(ob)
    m = ob.modifiers.new("M", "MULTIRES")
    m.quality, m.use_creases = quality, creases
    m.boundary_smooth = "PRESERVE_CORNERS" if corners else "ALL"
    low = max(top - 1, 1)
    arrays = [("settings", np.array([top, quality, 1, 0, corners, 2, creases], "i4")), ("low", np.array([low], "i4"))]
    arrays += topology(me, "") + [("edge_creases", values(me, "crease_edge")), ("vert_creases", values(me, "crease_vert"))]

    # From nothing to one level, straight and smooth.
    for mode in ("SIMPLE", "LINEAR"):
        t = twin(ob)
        bpy.ops.object.multires_subdivide(modifier="M", mode=mode)
        arrays.append((f"first_{mode.lower()}", grids(t)))
        bpy.data.objects.remove(t)
    activate(ob)
    for _ in range(top):
        bpy.ops.object.multires_subdivide(modifier="M", mode="CATMULL_CLARK")

    # Random displacement, and the meshes it gives.
    smooth = shape_of(ob, top)
    size = np.abs(get(me.vertices, "co", 3, "f4")).max()
    target = smooth + noise.uniform(-.03, .03, smooth.size).astype("f4") * size
    reshape(ob, top, target)
    arrays += [("target", target), ("disps", grids(twin(ob)))]
    arrays += [(f"out{level}", shape_of(ob, level)) for level in range(1, top + 1)]

    # Sculpt mode turns the grids into a mesh and back; Inflate moves along the normals of the grids.
    for level in {low, top}:
        t = twin(ob)
        before = shape_of(t, level)
        t.modifiers["M"].sculpt_levels = level
        bpy.ops.object.mode_set(mode="SCULPT")
        bpy.ops.sculpt.mesh_filter(type="INFLATE", strength=.25, iteration_count=1)
        bpy.ops.object.mode_set(mode="OBJECT")
        after = shape_of(t, level)
        arrays += [(f"inflate{level}", (after - before) * 4), (f"inflated{level}", after), (f"inflated_disps{level}", grids(t))]
        bpy.data.objects.remove(t)

    # New positions for a lower level carry the details of the levels above along.
    t = twin(ob)
    lower = shape_of(t, low) + noise.uniform(-.1, .1, len(shape_of(t, low))).astype("f4") * size
    reshape(t, low, lower)
    arrays += [("lower", lower), ("lower_disps", grids(t))]
    bpy.data.objects.remove(t)

    for mode in ("CATMULL_CLARK", "SIMPLE", "LINEAR"):
        t = twin(ob)
        bpy.ops.object.multires_subdivide(modifier="M", mode=mode)
        arrays.append((f"finer_{mode.lower()}", grids(t)))
        bpy.data.objects.remove(t)

    for refit in (False, True):
        t = twin(ob)
        t.modifiers["M"].levels = top
        bpy.ops.object.multires_base_apply(modifier="M", apply_heuristic=refit)
        arrays.append((f"base{int(refit)}", get(t.data.vertices, "co", 3, "f4")))
        arrays.append((f"base{int(refit)}_disps", grids(t)))
        bpy.data.objects.remove(t)
    dump(os.path.join(OUT, name + ".bin"), arrays)
    bpy.data.objects.remove(ob)


def multires():
    run_multires("multires_cube", CUBE(), 1, top=2)
    run_multires("multires_mixed", crease(SHAPES["mixed"](), 3), 2, top=2)
    run_multires("multires_prism", SHAPES["prism5"](), 3, top=1)
    run_multires("multires_loose", SHAPES["loose"](), 4, top=2, corners=True)
    run_multires("multires_fins", SHAPES["fins3"](), 5, top=2)


def multires_sweep():
    rnd = random.Random(7)
    makers = [x for x in SHAPES.items() if x[0] not in ("wire", "monkey")] + [(f"blob{i}", lambda i=i: blob(i)) for i in range(4)]
    for n, (name, make) in enumerate(makers):
        for k in range(3):
            me = make()
            if k:
                crease(me, n * 3 + k, .4, .3)
            run_multires(f"{name}_{k}", me, n * 3 + k, top=rnd.choice([1, 2, 3, 4]) if len(me.polygons) < 40 else rnd.choice([1, 2]),
                         quality=rnd.choice([1, 2, 3, 3, 4, 6]), corners=rnd.random() < .4, creases=k < 2 or rnd.random() < .5)


def parity():
    """The input meshes of ../parity.json. Only the shapes and random values come from here."""
    for name, me, attributes in [("mixed", crease(SHAPES["mixed"](), 1), 1), ("loose", crease(SHAPES["loose"](), 2), 2),
                                 ("fins", crease(SHAPES["fins3"](), 3), None), ("soup", crease(soup(4), 4), None),
                                 ("flipped", SHAPES["flipped"](), None)]:
        add_uv(me, 3, .4)
        if attributes is not None:
            add_attributes(me, attributes, normals=False)
        data = {k: a.tolist() for k, a in topology(me, "")}
        data["attributes"] = {}
        for a in me.attributes:
            head = a.name.split("_")[0]
            if head not in ("POINT", "EDGE", "FACE", "CORNER", "crease", "UVMap"):
                continue
            prop, width, dtype = TYPES[a.data_type]
            values = get(a.data, "color" if a.data_type == "BYTE_COLOR" else prop, width, "?" if a.data_type == "BOOLEAN" else dtype)
            data["attributes"][a.name] = {"domain": a.domain.lower(), "size": width, "type": a.data_type,
                                          "data": [int(x) if values.dtype.kind in "ib" else round(float(x), 9) for x in values]}
        with open(os.path.join(OUT, name + ".json"), "w") as f:
            json.dump(data, f, separators=(",", ":"))
            f.write("\n")


def in_window(work):
    """Runs `work` with the context the operators need, once Blender has its window."""
    def go():
        code = 1
        try:
            window = bpy.context.window_manager.windows[0]
            area = next(a for a in window.screen.areas if a.type == "VIEW_3D")
            with bpy.context.temp_override(window=window, area=area, region=next(r for r in area.regions if r.type == "WINDOW")):
                for ob in list(bpy.data.objects):
                    bpy.data.objects.remove(ob)
                work()
            print("cases written to", OUT)
            code = 0
        except Exception:
            traceback.print_exc()
        sys.stdout.flush()
        os._exit(code)
    bpy.app.timers.register(go, first_interval=.5)


OUT = os.path.abspath(OUT)
os.makedirs(OUT, exist_ok=True)
if SET.startswith("multires"):
    in_window({"multires": multires, "multires_sweep": multires_sweep}[SET])
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    {"small": small, "sweep": sweep, "bench": bench, "parity": parity}[SET]()
    print("cases written to", OUT)
