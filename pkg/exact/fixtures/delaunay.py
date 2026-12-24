# SPDX-License-Identifier: GPL-3.0-or-later
"""blender --background --factory-startup --python delaunay.py -- COUNT SEED OUT

Constrained Delaunay triangulations from Blender's mathutils.geometry.delaunay_2d_cdt.

    "BXD1" u32 cases, each:
        u32 output type (CDT_output_type), f64 epsilon
        input:  u32 verts edges faces corners, f64[2] verts, u32[2] edges, u32 face_offsets[faces + 1], u32 corners
        output: the same, with the vertices as f32 (Python gets no more), then three lists of lists (u32 count, u32 offsets[count + 1],
                u32 items): input vertices, edges and faces of each output vertex, edge and face

Side j of input face f appears among the edges as (f + 1) * offset + j, whatever Blender's manual says. The offset
is not returned: it is the larger of the longest face and the number of input edges.
"""
import struct
import sys

import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

# Python's numbers for the output types follow the C enum.
TYPES = 8


def lists(l):
    off = [0]
    for x in l:
        off.append(off[-1] + len(x))
    items = [int(i) for x in l for i in x]
    return struct.pack("<I", len(l)) + np.array(off, np.uint32).tobytes() + np.array(items, np.uint32).tobytes()


def plane(verts, edges, faces, dtype):
    off = [0]
    for f in faces:
        off.append(off[-1] + len(f))
    c = [int(i) for f in faces for i in f]
    return (struct.pack("<4I", len(verts), len(edges), len(faces), len(c))
            + np.array([list(v) for v in verts], dtype).reshape(-1).tobytes()
            + np.array(edges, np.uint32).reshape(-1).tobytes()
            + np.array(off, np.uint32).tobytes() + np.array(c, np.uint32).tobytes())


def polygon(rng, n, center, size, snap):
    t = np.sort(rng.random(n)) * 2 * np.pi
    r = size * rng.uniform(0.4, 1.0, n)
    p = np.stack([center[0] + r * np.cos(t), center[1] + r * np.sin(t)], 1)
    return np.round(p * snap) / snap if snap else p


def case(rng, i):
    snap = int(rng.choice([0, 0, 2, 4, 8]))
    pts, edges, faces = [], [], []
    for _ in range(int(rng.integers(0, 25))):
        p = rng.uniform(-1, 1, 2)
        pts.append(np.round(p * snap) / snap if snap else p)
    if len(pts) >= 2:
        for _ in range(int(rng.integers(0, 10))):
            edges.append([int(k) for k in rng.integers(0, len(pts), 2)])
    for _ in range(int(rng.integers(0, 5))):
        n = int(rng.integers(3, 9))
        o = len(pts)
        ring = list(range(o, o + n))
        poly = polygon(rng, n, rng.uniform(-0.6, 0.6, 2), rng.uniform(0.2, 1.0), snap)
        pts += list(poly)
        if rng.random() < 0.25:
            ring.reverse()
        if rng.random() < 0.1:
            rng.shuffle(ring)
        faces.append([int(k) for k in ring])
        if rng.random() < 0.3:
            # A hole or a copy inside.
            k = float(rng.choice([0.5, 1.0]))
            c = poly.mean(0)
            o = len(pts)
            pts += list(c + (poly - c) * k)
            inner = list(range(o, o + n))
            if rng.random() < 0.6:
                inner.reverse()
            faces.append(inner)
    # mathutils reads vertices as floats.
    pts = [np.asarray(p, np.float32) for p in pts]
    return pts, edges, faces


def main(argv):
    count, seed, out = int(argv[0]), int(argv[1]), argv[2]
    blobs = []
    for i in range(count):
        rng = np.random.default_rng([seed, i])
        pts, edges, faces = case(rng, i)
        kind = i % TYPES
        eps = float(rng.choice([1e-5, 1e-5, 1e-8, 0.01]))
        try:
            v, e, f, ov, oe, of = delaunay_2d_cdt([Vector((float(p[0]), float(p[1]))) for p in pts], edges, faces, kind, eps, True)
        except Exception as ex:
            print("case", i, "refused:", ex)
            continue
        blobs.append(struct.pack("<Id", kind, eps) + plane(pts, edges, faces, np.float64) + plane(v, e, f, np.float32)
                     + lists(ov) + lists(oe) + lists(of))
    with open(out, "wb") as fh:
        fh.write(b"BXD1" + struct.pack("<I", len(blobs)) + b"".join(blobs))
    print("wrote", out, len(blobs))


main(sys.argv[sys.argv.index("--") + 1:])
