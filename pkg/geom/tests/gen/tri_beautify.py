# SPDX-License-Identifier: GPL-3.0-or-later
"""bmesh.ops.beautify_fill with both methods, on grids, bumpy and flat, with turned-over faces,
faces that are no triangles, edges with three faces, loose edges, tagged vertices, and a part of
the edges and faces only.
~/blender/blender --background --python pkg/geom/tests/gen/tri_beautify.py"""
import os
import sys

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fix  # noqa: E402


def tri_grid(r, n, kind):
    """Triangles with random diagonals over jittered points. kind 0: flat, 1: bumpy, 2: on whole
    numbers, so that costs are equal, 3: a tube, 4: long thin triangles."""
    w, verts = n + 1, []
    for y in range(w):
        for x in range(w):
            j = 0.0 if kind == 2 else 0.35
            p = [x + r.uniform(-j, j), y + r.uniform(-j, j), 0.0]
            if kind in (1, 3):
                p[2] = r.uniform(-0.6, 0.6)
            if kind == 4:
                p[0] *= 8.0
            verts.append(p)
    faces = []
    for y in range(n):
        for x in range(n):
            a = y * w + x
            b = y * w + (x + 1) % (n if kind == 3 else w)
            c, d = b + w, a + w
            if r.random() < 0.5:
                faces += [[a, b, c], [a, c, d]]
            else:
                faces += [[a, b, d], [b, c, d]]
    return verts, faces


def spoil(r, verts, faces, edges):
    """Turns faces over, takes some away, adds an edge with three faces, a quad and loose edges."""
    for f in faces:
        k = r.randrange(3)
        f[:] = f[k:] + f[:k]
        if r.random() < 0.25:
            f.reverse()
    for _ in range(3):
        faces.pop(r.randrange(len(faces)))
    for _ in range(3):
        f = r.choice(faces)
        verts.append([r.uniform(0, 3), r.uniform(0, 3), 1.0])
        faces.append([f[1], f[0], len(verts) - 1])
    n = len(verts)
    verts += [[-1, 0, 0], [-1, -1, 0]]
    faces.append([0, n, n + 1, 1])
    while len(edges) < 6:
        a, b = r.sample(range(n), 2)
        if (a, b) not in edges and (b, a) not in edges:
            edges.append((a, b))


def main():
    r = fix.rng(12)
    out = fix.Fixture("tri_beautify.txt", "Meshes, the edges that may turn, and what bmesh.ops.beautify_fill makes of them")
    for c in range(48):
        verts, faces = tri_grid(r, 2 + c % 5, c % 5 if c % 6 else 0)
        edges = []
        if c % 3 == 0 and len(faces) > 8:
            spoil(r, verts, faces, edges)
        me = bpy.data.meshes.new("m")
        me.from_pydata(verts, edges, faces)
        for name, domain, count in (("face", 'FACE', len(me.polygons)), ("corner", 'CORNER', len(me.loops)),
                                    ("edge", 'EDGE', len(me.edges))):
            me.attributes.new(name, 'INT', domain).data.foreach_set("value", list(range(count)))
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.edges.ensure_lookup_table()
        order = list(range(len(bm.edges)))
        if c % 2:
            r.shuffle(order)
        if c % 4 == 3:
            order = order[:len(order) * 2 // 3]
        some = [c % 7 != 3 or r.random() < 0.8 for _ in bm.faces]
        tags = [r.random() < 0.5 for _ in bm.verts] if c % 5 == 4 else []
        for v, t in zip(bm.verts, tags):
            v.tag = t
        method = (c // 2) % 2
        out.tag("mesh")
        out.ints([p.loop_start for p in me.polygons] + [len(me.loops)])
        out.ints([l.vertex_index for l in me.loops])
        out.ints([l.edge_index for l in me.loops])
        out.ints([v for e in me.edges for v in e.vertices])
        out.vecs([v.co for v in me.vertices])
        out.ints(order)
        out.ints(some)
        out.ints(tags)
        out.i(method)
        res = bmesh.ops.beautify_fill(
            bm, faces=[f for f, s in zip(bm.faces, some) if s], edges=[bm.edges[i] for i in order],
            use_restrict_tag=bool(tags), method=('AREA', 'ANGLE')[method])
        new = set(res["geom"])
        bm.faces.index_update()
        bm.edges.index_update()
        out.ints([f in new for f in bm.faces])
        out.ints([e in new for e in bm.edges])
        done = bpy.data.meshes.new("d")
        bm.to_mesh(done)
        bm.free()
        out.ints([p.loop_start for p in done.polygons] + [len(done.loops)])
        out.ints([l.edge_index for l in done.loops])
        out.ints([v for e in done.edges for v in e.vertices])
        for name in ("face", "corner", "edge"):
            out.ints([d.value for d in done.attributes[name].data])
        out.ints([l.vertex_index for l in done.loops])
    out.save()


main()
