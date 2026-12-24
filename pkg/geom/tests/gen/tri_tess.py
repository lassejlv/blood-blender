# SPDX-License-Identifier: GPL-3.0-or-later
"""Mesh.loop_triangles of loose faces of every size and shape, grids, and faces that lie on
each other.
~/blender/blender --background --python pkg/geom/tests/gen/tri_tess.py"""
import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fix  # noqa: E402


def ring(r, n, kind):
    """A face of n corners around the origin, in space."""
    out = []
    ax, ay, az = (r.uniform(-3, 3) for _ in range(3))
    for i in range(n):
        a = 2 * math.pi * i / n
        k = {0: 1.0, 1: r.uniform(0.15, 1.0), 2: 0.3 if i & 1 else 1.0, 3: r.uniform(0.6, 1.0),
             4: 1.0, 5: 0.0}[kind]
        z = r.uniform(-0.3, 0.3) if kind in (1, 3) else 0.0
        x, y = math.cos(a) * k, math.sin(a) * k
        if kind == 4:
            y = 0.0
        if kind == 5:
            z = 0.0
        x, y = x * math.cos(az) - y * math.sin(az), x * math.sin(az) + y * math.cos(az)
        y, z = y * math.cos(ax) - z * math.sin(ax), y * math.sin(ax) + z * math.cos(ax)
        x, z = x * math.cos(ay) - z * math.sin(ay), x * math.sin(ay) + z * math.cos(ay)
        out.append((x, y, z))
    return out


def loose_faces(r, count, sizes):
    """Faces that share nothing."""
    verts, faces = [], []
    for _ in range(count):
        n = r.choice(sizes)
        pts = ring(r, n, r.randrange(6))
        faces.append(list(range(len(verts), len(verts) + n)))
        verts += pts
    return verts, faces


def grid(r, n, flat):
    """Quads that share edges, some of them merged into larger faces or split in two."""
    verts = [(x, y, 0.0 if flat else r.uniform(-0.5, 0.5)) for y in range(n + 1) for x in range(n + 1)]
    w, faces, skip = n + 1, [], set()
    for y in range(n):
        for x in range(n):
            if (x, y) in skip:
                continue
            a = y * w + x
            q = r.random()
            if q < 0.2 and x + 1 < n and (x + 1, y) not in skip:
                skip.add((x + 1, y))
                faces.append([a, a + 1, a + 2, a + w + 2, a + w + 1, a + w])
            elif q < 0.3:
                faces += [[a, a + 1, a + w + 1], [a, a + w + 1, a + w]]
            else:
                f = [a, a + 1, a + w + 1, a + w]
                k = r.randrange(4)
                faces.append(f[k:] + f[:k])
    return verts, faces


def double(r):
    """Faces that lie on each other, so that new triangles meet triangles that are there."""
    verts = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0.5, 1.6, 0), (0.4, -0.7, 0.1)]
    faces = [[0, 1, 2, 3], [0, 1, 2], [2, 1, 0], [1, 2, 3, 0], [0, 2, 3], [3, 2, 1, 0],
             [0, 5, 1, 2, 3], [0, 1, 2, 4, 3], [2, 4, 3], [1, 3, 0], [0, 5, 1]]
    r.shuffle(faces)
    return verts, faces


def meshes(r):
    cases = [([(0, 0, 0)], [])]
    cases += [loose_faces(r, 9, [3, 4, 4, 5, 6, 8, 11, 17]) for _ in range(12)]
    cases += [loose_faces(r, 10, [4]) for _ in range(4)]
    cases += [grid(r, 4, k % 2 == 0) for k in range(8)]
    cases += [double(r) for _ in range(5)]
    return cases


def main():
    r = fix.rng(5)
    out = fix.Fixture("tri_tess.txt", "Positions, face offsets, corner vertices, loop triangles, their vertices and faces")
    cases = meshes(r) + [loose_faces(r, 12, range(3, 24)) for _ in range(20)]
    for verts, faces in cases:
        me = bpy.data.meshes.new("m")
        me.from_pydata(verts, [], faces)
        out.tag("mesh")
        out.vecs([v.co for v in me.vertices])
        out.ints([p.loop_start for p in me.polygons] + [len(me.loops)])
        out.ints([l.vertex_index for l in me.loops])
        me.calc_loop_triangles()
        out.ints([l for t in me.loop_triangles for l in t.loops])
        out.ints([v for t in me.loop_triangles for v in t.vertices])
        out.ints([t.polygon_index for t in me.loop_triangles])
    out.save()


if __name__ == "__main__":
    main()
