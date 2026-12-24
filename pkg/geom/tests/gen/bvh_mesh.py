# SPDX-License-Identifier: GPL-3.0-or-later
"""~/blender/blender --background --python pkg/geom/tests/gen/bvh_mesh.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from fix import Fixture, f32, rng, vec
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

w = Fixture("bvh_mesh.txt", "mathutils.bvhtree on triangle meshes: ray_cast, find_nearest, find_nearest_range, overlap")
r = rng(3)


def tris(make):
    bm = bmesh.new()
    make(bm)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.verts.index_update()
    v = [tuple(x.co) for x in bm.verts]
    t = [tuple(l.index for l in f.verts) for f in bm.faces]
    bm.free()
    return v, t


def soup(n, size):
    v, t = [], []
    for i in range(n):
        c = vec(r)
        v += [tuple(f32(a + b) for a, b in zip(c, vec(r, size))) for _ in range(3)]
        t.append((3 * i, 3 * i + 1, 3 * i + 2))
    return v, t


meshes = [
    tris(lambda bm: bmesh.ops.create_cube(bm, size=1.0)),
    tris(lambda bm: bmesh.ops.create_monkey(bm)),
    tris(lambda bm: bmesh.ops.create_grid(bm, x_segments=7, y_segments=7, size=1.0)),
    soup(1, 0.4), soup(150, 0.3), soup(1300, 0.08),
    ([(0, 0, 0), (0, 0, 0), (1, 0, 0), (0.5, 0, 0)], [(0, 1, 2), (0, 2, 3), (0, 1, 1)]),  # no area
]
trees = [BVHTree.FromPolygons(v, t, all_triangles=True) for v, t in meshes]


def hit(h, with_co=True):
    co, no, index, dist = h
    if index is None:
        w.i(-1)
        return
    w.i(index)
    w.f(*co, *no, dist)


for (v, t), tree in zip(meshes, trees):
    w.tag("mesh")
    w.vecs(v)
    w.i(len(t))
    for x in t:
        w.i(*x)
    w.i(40)
    for k in range(40):
        co = vec(r, 1.6)
        d = Vector(vec(r))
        if k % 4 == 1:  # along an axis, through vertices and edges
            co = tuple(f32(a) for a in (v[r.randrange(len(v))][0], v[r.randrange(len(v))][1], 3.0))
            d = Vector((0, 0, -1))
        if k % 4 == 2:  # at a vertex
            d = Vector(v[r.randrange(len(v))]) - Vector(co)
        if d.length == 0:
            d = Vector((1, 0, 0))
        w.f(*co, *d)
        hit(tree.ray_cast(co, d))
        hit(tree.ray_cast(co, d, 1.0))
        hit(tree.find_nearest(co))
        hit(tree.find_nearest(co, 0.3))
        near = tree.find_nearest_range(co, 0.7) if k < 6 else []
        w.i(len(near))
        for h in near[:12]:
            hit(h)
for a, b in [(1, 1), (1, 0), (1, 4), (4, 4), (4, 5), (5, 5), (5, 1), (2, 2), (0, 0), (6, 6)]:
    w.tag("overlap")
    pairs = trees[a].overlap(trees[b])
    w.i(a, b, len(pairs))
    # Python makes them unique and keeps the order.
    w.i(*[x for p in pairs[:1500] for x in p])
w.tag("end")
w.save()
