# SPDX-License-Identifier: GPL-3.0-or-later
"""data/hull_2d.txt: mathutils.geometry.convex_hull_2d and box_fit_2d."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fix
from mathutils.geometry import box_fit_2d, convex_hull_2d

r = fix.rng(2)
f = fix.Fixture("hull_2d.txt", "2D hulls: points, indices of the hull, angle of the smallest rectangle")


def case(ps):
    ps = [(fix.f32(x), fix.f32(y)) for x, y in ps]
    f.tag("hull")
    f.vecs(ps)
    f.ints(convex_hull_2d(ps))
    f.f(box_fit_2d(ps))


def dup(ps, n):
    return ps + [r.choice(ps) for _ in range(n)]


def shuffled(ps):
    ps = list(ps)
    r.shuffle(ps)
    return ps


# One, two and three points, equal ones, points on a line.
case([(1.5, -2.0)])
for n in (2, 3, 4, 17, 40):
    case([(0.25, 0.5)] * n)
case([(0, 0), (1, 0)])
case([(1, 0), (0, 0)])
case([(0, 1), (0, 0)])
case([(1, 1), (0, 0)])
case([(0, 0), (1, 0), (0, 1)])
case([(0, 0), (0, 1), (1, 0)])
case([(-0.0, 0.0), (0.0, -0.0), (1, 0.0), (0.0, 1), (-0.0, -0.0)])
for n in (3, 5, 20):
    case([(i, 0) for i in range(n)])
    case([(0, i) for i in range(n)])
    case(shuffled([(i, i) for i in range(n)]))
    case(shuffled([(i * 0.1, i * 0.3) for i in range(n)]))
    case(shuffled([(i * 0.1 + 1000.7, i * -0.3) for i in range(n)]))
    case(dup([(i * 0.7, i * 0.3) for i in range(n)], n))
# Grids: corners on lines and equal coordinates everywhere.
for n in (2, 3, 5):
    g = [(x, y) for x in range(n) for y in range(n)]
    case(g)
    case(shuffled(g))
    case(shuffled(dup(g, 20)))
    a = r.uniform(0, 7)
    case([(x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)) for x, y in shuffled(g)])
# Regular polygons, turned, moved and scaled.
for n in (3, 4, 5, 6, 8, 12, 31):
    for a in (0.0, r.uniform(0, 7)):
        for s, o in ((1.0, 0.0), (300.0, 100.0), (0.01, 1000.0)):
            case(shuffled([(math.cos(i * math.tau / n + a) * s + o, math.sin(i * math.tau / n + a) * s - o) for i in range(n)]))
# The octagon with near duplicates of tests/BLI_convexhull_2d_test.cc and lines that are nearly straight.
for _ in range(20):
    o = [(math.cos(i * math.pi / 4) * 128, math.sin(i * math.pi / 4) * 128) for i in range(8)]
    case(shuffled([(x + r.uniform(-1, 1) * 1e-5 * k, y + r.uniform(-1, 1) * 1e-5 * k) for x, y in o for k in range(3)]))
for _ in range(20):
    a = r.uniform(0, 7)
    case([(math.cos(a) * t + r.uniform(-1e-6, 1e-6), math.sin(a) * t + r.uniform(-1e-6, 1e-6)) for t in (r.uniform(-9, 9) for _ in range(12))])
# Random points, with and without duplicates, at many scales.
for n in (3, 4, 5, 8, 15, 16, 17, 18, 40, 100):
    for s in (1.0, 1e-3, 1e4):
        case([fix.vec(r, s, 2) for _ in range(n)])
        case(shuffled(dup([fix.vec(r, s, 2) for _ in range(n)], n)))
    case([(r.randrange(4), r.randrange(4)) for _ in range(n)])
    case([(r.randrange(20) * 0.1, r.randrange(3) * 0.1) for _ in range(n)])
# Not 1e-22 to 1e-19: the binary flushes the products, which are denormal, to zero, and a program
# with the usual float settings does not. hull_2d.cc has those.
for s in (1e-30, 1e-10, 1e10, 1e18, 1e19, 1e30, 3e38):
    for n in (5, 30):
        case([fix.vec(r, s, 2) for _ in range(n)])
case(shuffled(dup([(r.gauss(0, 1), r.gauss(0, 1)) for _ in range(600)], 300)))
case([(r.randrange(12), r.randrange(12)) for _ in range(900)])
f.save()
