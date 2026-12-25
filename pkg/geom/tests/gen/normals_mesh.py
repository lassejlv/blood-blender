# SPDX-License-Identifier: GPL-3.0-or-later
"""Meshes with their normals, areas, custom normals, sharp edges, smooth groups and tangents, for
normals/*_tests.blood. Writes normals_mesh.txt, normals_custom.txt, normals_groups.txt,
normals_ops.txt and tangent.txt. The first is also the input of normals_oracle.cc."""
import math
import os
import random
import sys

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fixture, rng, vec  # noqa: E402


def from_bm(fill, name):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    fill(bm)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    return me


def from_data(name, verts, faces, edges=()):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, edges, faces)
    me.shade_smooth()  # New faces are marked sharp, and then no two corners ever share a normal.
    return me


def sphere(name, **size):
    """A UV sphere with its elements sorted: bmesh makes them in an order that changes each run."""
    me = from_bm(lambda bm: bmesh.ops.create_uvsphere(bm, radius=1, **size), name)
    order = sorted(range(len(me.vertices)), key=lambda i: tuple(round(x, 4) for x in me.vertices[i].co))
    new = {old: i for i, old in enumerate(order)}
    faces = []
    for p in me.polygons:
        f = [new[v] for v in p.vertices]
        first = f.index(min(f))
        faces.append(f[first:] + f[:first])
    return from_data(name, [tuple(me.vertices[i].co) for i in order], sorted(faces))


def grid(r, n, height):
    verts = [(x * 0.5, y * 0.5, r.uniform(0, height)) for y in range(n + 1) for x in range(n + 1)]
    w = n + 1
    return verts, [(y * w + x, y * w + x + 1, (y + 1) * w + x + 1, (y + 1) * w + x) for y in range(n) for x in range(n)]


def soup(r, verts_num, faces_num, sizes, flat=False, scale=1.0):
    """Faces between any vertices: edges with many faces, faces wound against each other, vertices
    that join several fans."""
    verts = [vec(r, scale) for _ in range(verts_num)]
    if flat:
        verts = [(round(x), round(y), 0.0) for x, y, _ in verts]
    seen = set()
    faces = []
    while len(faces) < faces_num:
        f = r.sample(range(verts_num), r.choice(sizes))
        if frozenset(f) not in seen:
            seen.add(frozenset(f))
            faces.append(f)
    return verts, faces


def set_sharp(me, r, edges, faces):
    if edges:
        a = me.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
        for i in range(len(me.edges)):
            a.data[i].value = r.random() < edges
    if faces:
        a = me.attributes.new("sharp_face", "BOOLEAN", "FACE")
        for i in range(len(me.polygons)):
            a.data[i].value = r.random() < faces


def set_uv(me, r, kind):
    """Texture coordinates of several kinds; corners that weld and corners that do not."""
    uv = me.uv_layers["UVMap"] if "UVMap" in me.uv_layers else me.uv_layers.new(name="UVMap")
    co = [v.co for v in me.vertices]
    for poly in me.polygons:
        flat = kind == "mixed" and r.random() < 0.2
        mirror = kind == "mirror" and poly.center.x > 0 or kind == "mixed" and r.random() < 0.3
        for c in poly.loop_indices:
            p = co[me.loops[c].vertex_index]
            u, v = p.x * 0.3 + p.z * 0.1, p.y * 0.3 - p.z * 0.05
            if kind == "random":
                u, v = r.random(), r.random()
            if mirror:
                u = -u
            if flat:
                v = u
            if kind == "zero":
                u, v = 0.0, 0.0
            uv.data[c].uv = (u, v)


def ints(me, prop, coll, n=1):
    a = [0] * (len(coll) * n)
    coll.foreach_get(prop, a)
    return a


def floats(coll, prop, n):
    a = [0.0] * (len(coll) * n)
    coll.foreach_get(prop, a)
    return a


def write_floats(fx, values):
    fx.f(*values)


def bools(me, name, coll):
    a = me.attributes.get(name)
    if a is None:
        return []
    out = [False] * len(coll)
    a.data.foreach_get("value", out)
    return [int(x) for x in out]


def offsets(me):
    out = [0]
    for p in me.polygons:
        out.append(out[-1] + p.loop_total)
    return out


def geometry(fx, name, me):
    fx.tag("mesh")
    fx.tag(name)
    fx.i(len(me.vertices))
    write_floats(fx, floats(me.vertices, "co", 3))
    fx.ints(ints(me, "vertices", me.edges, 2))
    fx.ints(offsets(me))
    fx.ints(ints(me, "vertex_index", me.loops))
    fx.ints(ints(me, "edge_index", me.loops))
    fx.ints(bools(me, "sharp_edge", me.edges))
    fx.ints(bools(me, "sharp_face", me.polygons))


def custom_data(me):
    a = me.attributes.get("custom_normal")
    out = [0] * (len(me.loops) * 2)
    a.data.foreach_get("value", out)
    return out


def decode(cx, r, name, me):
    """The normals that random stored values give."""
    corners = len(me.loops)
    copy = me.copy()
    a = copy.attributes.new("custom_normal", "INT16_2D", "CORNER")
    data = [r.choice([0, r.randint(-32768, 32767), r.randint(-5000, 5000)]) for _ in range(corners * 2)]
    a.data.foreach_set("value", data)
    copy.update()  # Writing the attribute does not drop the normals cached before.
    cx.tag("decode")
    cx.tag(name)
    cx.i(*data)
    write_floats(cx, floats(copy.corner_normals, "vector", 3))
    cx.i(int(corners < 200))
    if corners < 200:
        write_floats(cx, floats(copy.vertex_normals, "vector", 3))
        write_floats(cx, floats(copy.polygon_normals, "vector", 3))


def meshes():
    r = rng(1)
    yield "cube", from_bm(lambda bm: bmesh.ops.create_cube(bm, size=2), "cube")
    me = from_bm(lambda bm: bmesh.ops.create_cube(bm, size=2), "cube_faces")
    set_sharp(me, r, 0, 2)
    yield "cube_faces", me
    me = from_bm(lambda bm: bmesh.ops.create_cube(bm, size=2), "cube_mix")
    set_sharp(me, r, 0.4, 0.2)
    yield "cube_mix", me
    yield "grid", from_data("grid", *grid(r, 6, 0.6))
    me = from_data("grid_mix", *grid(r, 8, 0.4))
    set_sharp(me, r, 0.2, 0.1)
    yield "grid_mix", me
    yield "sphere", sphere("sphere", u_segments=12, v_segments=7)
    me = sphere("sphere_pole", u_segments=34, v_segments=3)
    set_sharp(me, r, 0.15, 0)
    yield "sphere_pole", me
    yield "cone", from_bm(lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=9, radius1=1, radius2=0, depth=2), "cone")
    yield "ico", from_bm(lambda bm: bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1), "ico")
    me = from_bm(lambda bm: bmesh.ops.create_monkey(bm), "monkey")
    set_sharp(me, r, 0.06, 0.1)
    yield "monkey", me
    # Three faces on an edge, loose vertices, a loose edge, one at the origin.
    yield "manifold_not", from_data(
        "nm", [(0, 0, 0), (0, 0, 1), (1, 0, 0), (1, 0, 1), (0, 1, 0), (0, 1, 1), (-1, -1, 0), (-1, -1, 1), (3, 4, 0), (0, 0, 0), (0, 2, 2)],
        [(0, 1, 3, 2), (0, 1, 5, 4), (1, 0, 6, 7)], [(8, 10)])
    # Neighbours that wind against each other, two fans that touch at a vertex.
    yield "winding", from_data(
        "w", [(0, 0, 0), (1, 0, 0.1), (1, 1, 0), (0, 1, 0.2), (2, 0, 0), (2, 1, 0.3), (-1, 0, 0), (-1, -1, 0.5), (0, -1, 0)],
        [(0, 1, 2, 3), (1, 2, 5, 4), (0, 6, 7), (0, 7, 8)])
    yield "empty", from_data("e", [], [])
    yield "points", from_data("p", [(1, 2, 3), (0, 0, 0), (1e-20, 0, 0)], [], [(0, 1)])
    # No area: points on a line, points that coincide, very small and very large faces.
    yield "flat", from_data(
        "f", [(0, 0, 0), (1, 0, 0), (2, 0, 0), (3, 0, 0), (0, 0, 0), (0, 0, 0), (0, 1, 0), (1, 1, 0), (1e-19, 0, 0), (0, 1e-19, 0),
              (1e19, 0, 0), (0, 1e19, 0), (1e19, 1e19, 1e18)],
        [(0, 1, 2), (0, 1, 2, 3), (0, 4, 5), (0, 1, 7, 6), (4, 1, 7), (0, 8, 9), (0, 10, 12, 11), (5, 4, 6), (0, 1, 2, 3, 7)])
    nan = float("nan")
    yield "nan", from_data(
        "n", [(0, 0, 0), (1, 0, 0), (1, 1, nan), (0, 1, 0), (2, 0, 0), (2, 1, float("inf"))], [(0, 1, 2, 3), (1, 4, 5, 2), (0, 3, 4)])
    for i in range(24):
        sizes = [[3], [4], [3, 4], [3, 4, 5, 7]][i % 4]
        me = from_data("soup", *soup(r, r.randint(7, 14), r.randint(3, 22), sizes, flat=i % 6 == 5, scale=[1, 0.01, 100][i % 3]))
        set_sharp(me, r, [0, 0.1, 0.3][i % 3], [0, 0, 0.15, 0][i % 4])
        yield "soup%d" % i, me


def check_smooth(name, me):
    """The meshes must not all be flat, or the fans go untested."""
    assert name == "cube_faces" or not me.polygons or not all(bools(me, "sharp_face", me.polygons) or [0]), name


def ops(ox, name, me):
    """Flipped faces, and the centers that Set Origin uses."""
    copy = me.copy()
    copy.flip_normals()
    ox.tag("flip")
    ox.tag(name)
    ox.ints(ints(copy, "vertex_index", copy.loops))
    ox.ints(ints(copy, "edge_index", copy.loops))
    for kind in ("ORIGIN_GEOMETRY", "ORIGIN_CENTER_OF_MASS", "ORIGIN_CENTER_OF_VOLUME"):
        ob = bpy.data.objects.new(name, me.copy())
        bpy.context.scene.collection.objects.link(ob)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.context.view_layer.update()
        bpy.ops.object.origin_set(type=kind, center="MEDIAN")
        ox.f(*ob.location)
        bpy.data.objects.remove(ob)


def main():
    fx = Fixture("normals_mesh.txt", "Meshes: topology, sharp marks, normals, areas and centers of faces")
    cx = Fixture("normals_custom.txt", "Custom normals read and set, on the meshes of normals_mesh.txt")
    gx = Fixture("normals_groups.txt", "Smooth groups and sharp edges by angle, on the meshes of normals_mesh.txt")
    tx = Fixture("tangent.txt", "UV maps and tangents, on the meshes of normals_mesh.txt")
    ox = Fixture("normals_ops.txt", "Flipped faces and centers, on the meshes of normals_mesh.txt")
    r = rng(2)
    for name, me in meshes():
        check_smooth(name, me)
        geometry(fx, name, me)
        fx.tag("normals")
        write_floats(fx, floats(me.vertex_normals, "vector", 3))
        write_floats(fx, floats(me.polygon_normals, "vector", 3))
        write_floats(fx, floats(me.corner_normals, "vector", 3))
        fx.tag("area")
        write_floats(fx, floats(me.polygons, "area", 1))
        write_floats(fx, floats(me.polygons, "center", 3))

        corners = len(me.loops)
        if corners == 0:
            continue
        big = corners > 1000
        if name not in ("flat", "nan"):
            ops(ox, name, me)
        # Tangents, before custom normals change the normals.
        tris_quads = all(p.loop_total <= 4 for p in me.polygons)
        kinds = (["mixed"] if big else ["mixed" if len(me.polygons) % 2 else "random"] if corners > 40 else ["mirror", "mixed", "random", "zero"])
        for kind in kinds if tris_quads else []:
            set_uv(me, r, kind)
            me.calc_tangents(uvmap="UVMap")
            tx.tag("tangent")
            tx.tag(name)
            tx.tag(kind)
            write_floats(tx, floats(me.uv_layers["UVMap"].uv, "vector", 2))
            flat = []
            for loop in me.loops:
                flat.extend(loop.tangent)
                flat.append(loop.bitangent_sign)
            write_floats(tx, flat)
            me.free_tangents()

        # Smooth groups.
        for bits, bound in ((False, False), (True, False), (True, True)):
            groups, total = me.calc_smooth_groups(use_bitflags=bits, use_boundary_vertices_for_bitflags=bound)
            gx.tag("groups")
            gx.tag(name)
            gx.i(int(bits), int(bound), total)
            gx.i(*groups)

        # Sharp edges by angle.
        for angle in (0.0, 0.35, 1.0, math.pi / 2, 3.0, math.pi):
            copy = me.copy()
            copy.set_sharp_from_angle(angle=angle)
            gx.tag("angle")
            gx.tag(name)
            gx.f(angle)
            gx.ints(bools(copy, "sharp_edge", copy.edges))

        # Custom normals: random stored values, then normals asked for by corner and by vertex.
        if not big:
            decode(cx, r, name, me)
        for by_vert in (False,) if big else (False, True):
            copy = me.copy()
            n = len(copy.vertices) if by_vert else corners
            base = [v.vector for v in (copy.vertex_normals if by_vert else copy.corner_normals)]
            want = []
            for i in range(n):
                pick = r.random()
                b = base[i]
                want.append((0.0, 0.0, 0.0) if pick < 0.15 else tuple(b) if pick < 0.4 else
                            tuple(vec(r)) if pick < 0.6 else tuple(x + 0.2 * y for x, y in zip(b, vec(r))))
            # RNA clamps each component, which would turn a longer vector.
            want = [tuple(max(-1.0, min(1.0, x)) for x in w) for w in want]
            if by_vert:
                copy.normals_split_custom_set_from_vertices(want)
            else:
                copy.normals_split_custom_set(want)
            cx.tag("set_verts" if by_vert else "set")
            cx.tag(name)
            for w in want:
                cx.f(*w)
            cx.i(*custom_data(copy))
            cx.i(*bools(copy, "sharp_edge", copy.edges))
    fx.save()
    cx.save()
    gx.save()
    ox.save()
    tx.save()


main()
