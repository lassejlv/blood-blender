# SPDX-License-Identifier: GPL-3.0-or-later
"""blender --background --factory-startup --python delaunay_time.py: Blender's side of benches/cdt.blood."""
import time

from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

M = (1 << 64) - 1


def scatter(n):
    x, out = 88172645463325252, []
    for _ in range(n):
        x ^= x << 13 & M
        x ^= x >> 7
        x ^= x << 17 & M
        out.append(Vector(((x >> 40) / 16777216.0, (x & 0xffffff) / 16777216.0)))
    return out


for name, n, edges in (("100k points", 100000, []), ("300 crossing edges", 4000, [(2 * i, 2 * i + 1) for i in range(300)])):
    p = scatter(n)
    best = 1e9
    for _ in range(7):
        t = time.perf_counter()
        r = delaunay_2d_cdt(p, edges, [], 0, 1e-5, False)
        best = min(best, time.perf_counter() - t)
    print(name, "%.1f ms" % (best * 1000), len(r[0]), "verts", len(r[1]), "edges")
