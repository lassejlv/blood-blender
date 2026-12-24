# SPDX-License-Identifier: GPL-3.0-or-later
"""Convex hulls (`BLI_convexhull_2d`) and the angle that fits points best to the axes
(`BLI_convexhull_aabb_fit_points_2d`), both through `mathutils.geometry`."""
import math
import os
import random
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from mathutils import geometry

import fix

rng = random.Random(3)


def cloud(n, w=1.0, h=1.0):
    return [(rng.uniform(-w, w), rng.uniform(-h, h)) for _ in range(n)]


def ring(n, noise=0.0, size=1.0):
    return [(size * math.cos(a) + rng.uniform(-noise, noise), size * math.sin(a) + rng.uniform(-noise, noise))
            for a in (2 * math.pi * i / n for i in range(n))]


def turned(points, a):
    c, s = math.cos(a), math.sin(a)
    return [(c * x - s * y, s * x + c * y) for x, y in points]


def grid(a, b):
    return [(i / a, j / b) for i in range(a + 1) for j in range(b + 1)]


def case(i):
    k = i % 10
    n = rng.randint(3, 40)
    if k == 0:
        return cloud(n)
    if k == 1:
        return cloud(n, 1.0, rng.choice([1e-1, 1e-3, 1e-5]))
    if k == 2:
        return ring(n)
    if k == 3:
        return turned(ring(rng.choice([3, 4, 6, 8])), rng.uniform(0, 7))
    if k == 4:
        return grid(rng.randint(1, 5), rng.randint(1, 5))
    if k == 5:
        return turned(grid(rng.randint(1, 5), rng.randint(1, 5)), rng.uniform(0, 7))
    if k == 6:  # Many points almost on top of each other.
        return [(x + rng.uniform(-1e-6, 1e-6), y + rng.uniform(-1e-6, 1e-6)) for x, y in ring(rng.randint(3, 8)) * 4]
    if k == 7:  # Far from the origin, where a float has few digits left.
        return [(x + 300, y - 200) for x, y in ring(n, 1e-4)]
    if k == 8:  # On a line, or nearly.
        d = rng.uniform(0, 7)
        return [(t * math.cos(d), t * math.sin(d)) for t in (rng.uniform(-1, 1) for _ in range(n))]
    return cloud(rng.randint(1, 3)) * rng.randint(1, 3)


cases = [case(i) for i in range(int(os.environ.get("CASES", 400)))]
points = np.array([c for p in cases for q in p for c in q], np.float32)
hulls, counts, angles, at = [], [], [], 0
for c in cases:
    p = [tuple(map(float, q)) for q in points[at * 2:(at + len(c)) * 2].reshape(-1, 2)]
    at += len(c)
    h = geometry.convex_hull_2d(p)
    hulls += h
    counts.append(len(h))
    angles.append(geometry.box_fit_2d(p))
fix.write("hull", {
    "points": points,
    "counts": [len(c) for c in cases],
    "hulls": hulls,
    "hull_counts": counts,
    "angles": np.array(angles, np.float32),
})
