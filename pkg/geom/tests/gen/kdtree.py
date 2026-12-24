# SPDX-License-Identifier: GPL-3.0-or-later
"""~/blender/blender --background --python pkg/geom/tests/gen/kdtree.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fixture, f32, rng, vec
from mathutils import kdtree

w = Fixture("kdtree.txt", "mathutils.kdtree in 3D and 2D: find, find with a filter, find_n, find_range")
r = rng(1)


def cloud(kind, n, dims):
    if kind == "random":
        return [vec(r, 1.0, dims) for _ in range(n)]
    if kind == "grid":  # many ties
        return [tuple(float(r.randrange(5)) for _ in range(dims)) for _ in range(n)]
    if kind == "same":
        return [(0.5,) * dims] * n
    if kind == "line":
        return [(float(i % 7),) + (0.0,) * (dims - 1) for i in range(n)]


for kind, n, dims in [
    ("random", 1, 3), ("random", 2, 3), ("random", 3, 3), ("random", 200, 3), ("grid", 150, 3), ("same", 40, 3),
    ("line", 60, 3), ("random", 200, 2), ("grid", 80, 2), ("same", 9, 2), ("random", 0, 3),
]:
    pts = cloud(kind, n, dims)
    t = kdtree.KDTree(n, dimensions=dims) if dims == 2 else kdtree.KDTree(n)
    for i, p in enumerate(pts):
        t.insert(p, i)
    t.balance()
    w.tag("tree")
    w.i(dims)
    w.vecs(pts)
    queries = [vec(r, 1.5, dims) for _ in range(8)] + (pts[:6] if pts else [])
    if kind in ("grid", "line"):
        queries += [tuple(f32(r.randrange(9) / 2) for _ in range(dims)) for _ in range(12)]
    w.i(len(queries))
    for q in queries:
        w.f(*q)

        def one(hit):
            if hit[1] is None:
                w.i(-1)
            else:
                w.i(hit[1])
                w.f(hit[2])
        one(t.find(q))
        one(t.find(q, filter=lambda i: i % 3 == 0))
        for k in (1, 7, 60):
            found = t.find_n(q, k)
            w.i(k, len(found))
            for co, i, d in found:
                w.i(i)
                w.f(d)
        for radius in (0.0, 0.5, 1.0, 2.0):
            found = t.find_range(q, radius)
            w.f(radius)
            w.i(len(found))
            for co, i, d in found:
                w.i(i)
                w.f(d)
w.tag("end")
w.save()
