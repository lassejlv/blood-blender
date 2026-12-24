# SPDX-License-Identifier: GPL-3.0-or-later
"""mathutils.geometry.tessellate_polygon, and bmesh.ops.triangle_fill with and without beauty.
~/blender/blender --background --python pkg/geom/tests/gen/tri_fill.py"""
import math
import os
import sys

import bmesh
import bpy
import mathutils

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fix  # noqa: E402


def ring(r, n, x, y, size, kind):
    turn, out = r.uniform(0, 6.28), []
    for i in range(n):
        a, k = turn + 2 * math.pi * i / n, r.uniform(0.35, 1.0) if kind % 2 else 1.0
        p = [x + math.cos(a) * k * size, y + math.sin(a) * k * size]
        if kind == 2:
            p = [float(round(q * 2)) for q in p]
        out.append(p)
    return out


def lines(r, c):
    """Outlines with holes, islands, points on a grid; in space for odd cases."""
    out = [ring(r, r.randrange(3, 14), 0, 0, 3, c % 4)]
    for k in range(c % 4):
        if r.random() < 0.6:
            out.append(ring(r, r.randrange(3, 8), 0.3 * k, 0.2, 0.9 / (k + 1), 0))
        else:
            out.append(ring(r, r.randrange(3, 8), 7.0 * (k + 1), 0, 2, 1))
    if c % 2:
        m = mathutils.Euler([r.uniform(-3, 3) for _ in range(3)]).to_matrix()
        out = [[m @ mathutils.Vector((*p, 0)) for p in line] for line in out]
    return [[tuple(fix.f32(x) for x in p) for p in line] for line in out]


def main():
    r = fix.rng(31)
    out = fix.Fixture("tri_fill.txt", "Lines and their triangles; edges, faces and what triangle_fill adds to them")
    for c in range(120):
        ls = lines(r, c)
        if c % 20 == 19:
            ls = [[(1.0, 1.0)] * 4]
        if c % 10 == 6:
            ls.insert(1, [])
        out.tag("lines")
        out.ints([len(x) for x in ls])
        flat = [p for x in ls for p in x]
        out.vecs([(*p, 0.0)[:3] for p in flat])
        out.i(len(flat[0]) == 2)
        tris = mathutils.geometry.tessellate_polygon([[mathutils.Vector(p) for p in x] for x in ls])
        out.ints([i for t in tris for i in t])

    for c in range(80):
        ls = lines(r, c)
        verts, edges, faces = [], [], []
        for x in ls:
            b, n = len(verts), len(x)
            verts += [(*p, 0.0)[:3] for p in x]
            edges += [(b + i, b + (i + 1) % n) if r.random() < 0.7 else (b + (i + 1) % n, b + i) for i in range(n)]
        if c % 4 == 1:
            # Faces outside the first line give the fill its side.
            n = len(ls[0])
            for i in range(0, n, 2):
                verts.append(tuple(2 * q for q in verts[i]))
                f = [i, (i + 1) % n, len(verts) - 1]
                faces.append(f[::-1] if c % 8 == 1 else f)
        if c % 4 == 2:
            # A triangle that the fill may make as well, and edges to nowhere.
            faces.append([0, 1, 2])
            verts.append((9.0, 9.0, 1.0))
            edges.append((0, len(verts) - 1))
        if c % 16 == 7:
            edges = [(0, k) for k in range(1, len(ls[0]))] + [(1, k) for k in range(2, len(ls[0]))]
            edges = [e for e in edges if r.random() < 0.8]
        me = bpy.data.meshes.new("m")
        me.from_pydata(verts, edges, faces)
        me.update(calc_edges=True)
        for name, domain, count in (("face", 'FACE', len(me.polygons)), ("edge", 'EDGE', len(me.edges))):
            me.attributes.new(name, 'INT', domain).data.foreach_set("value", list(range(1, count + 1)))
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        out.tag("mesh")
        out.ints([p.loop_start for p in me.polygons] + [len(me.loops)])
        out.ints([l.vertex_index for l in me.loops])
        out.ints([l.edge_index for l in me.loops])
        out.ints([v for e in me.edges for v in e.vertices])
        out.vecs([v.co for v in bm.verts])
        out.vecs([v.normal for v in bm.verts])
        order = [e.index for e in bm.edges if len(e.link_faces) < 2]
        if c % 2:
            r.shuffle(order)
        bm.edges.ensure_lookup_table()
        out.ints(order)
        normal = (0, 0, 0) if c % 5 else tuple(fix.f32(r.uniform(-1, 1)) for _ in range(3))
        beauty = c % 3 != 0
        out.f(*normal)
        out.i(beauty)
        res = bmesh.ops.triangle_fill(bm, edges=[bm.edges[i] for i in order], use_beauty=beauty, normal=normal)
        new = set(res["geom"])
        out.ints([f in new for f in bm.faces])
        out.ints([e in new for e in bm.edges])
        done = bpy.data.meshes.new("d")
        bm.to_mesh(done)
        bm.free()
        out.ints([p.loop_start for p in done.polygons] + [len(done.loops)])
        out.ints([l.vertex_index for l in done.loops])
        out.ints([l.edge_index for l in done.loops])
        out.ints([v for e in done.edges for v in e.vertices])
        out.ints([d.value for d in done.attributes["face"].data])
        out.ints([d.value for d in done.attributes["edge"].data])
    out.save()


main()
