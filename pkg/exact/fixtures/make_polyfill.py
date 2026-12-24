# SPDX-License-Identifier: GPL-3.0-or-later
"""blender --background --factory-startup --python make_polyfill.py -- COUNT SEED OUT [BIGGEST]

What BLI_polyfill_calc makes of random polygons, read from the triangles of flat faces.

    "BXF1"  u32 cases, each: u32 corners, f32[2] coordinates, u32[3] triangles (corners - 2 of them)

A face that looks down (normal -z) is filled with its own x and y; one that looks up with x turned round.
"""
import struct
import sys

import bpy
import numpy as np


def polygon(rng, biggest):
    n = int(rng.integers(5, 12)) if rng.random() < 0.5 else int(rng.integers(5, biggest + 1))
    kind = int(rng.integers(6))
    t = np.sort(rng.random(n)) * 2 * np.pi
    if kind == 0:
        r = rng.uniform(0.2, 1, n)
    elif kind == 1:
        r = np.where(np.arange(n) % 2, 0.4, 1.0)
        t = np.arange(n) * 2 * np.pi / n
    elif kind == 2:
        return rng.uniform(-1, 1, (n, 2))
    elif kind == 3:
        return rng.integers(-3, 4, (n, 2)) / 2.0
    elif kind == 4:
        h = n // 2
        a = np.linspace(0, rng.uniform(1, 6) * np.pi, h)
        b = a[::-1] if n % 2 == 0 else np.append(a[::-1], 0.0)
        r = np.append(0.2 + a / 20, 0.1 + b / 20)
        t = np.append(a, b)
    else:
        r = np.ones(n)
    p = np.stack([r * np.cos(t), r * np.sin(t)], 1)
    if rng.random() < 0.3:
        p = np.round(p * 4) / 4
    return p if rng.random() < 0.7 else p[::-1]


def main(argv):
    count, seed, out = int(argv[0]), int(argv[1]), argv[2]
    biggest = int(argv[3]) if len(argv) > 3 else 60
    body = []
    for i in range(count):
        rng = np.random.default_rng([seed, i])
        p = polygon(rng, biggest).astype(np.float32)
        n = len(p)
        me = bpy.data.meshes.new("p")
        me.vertices.add(n)
        me.vertices.foreach_set("co", np.column_stack([p, np.zeros(n, np.float32)]).astype(np.float32).ravel())
        me.loops.add(n)
        me.loops.foreach_set("vertex_index", np.arange(n, dtype=np.int32))
        me.polygons.add(1)
        me.polygons.foreach_set("loop_start", [0])
        me.update(calc_edges=True)
        me.calc_loop_triangles()
        tris = np.empty(3 * (n - 2), np.int32)
        me.loop_triangles.foreach_get("loops", tris)
        z = me.polygons[0].normal.z
        if not z < 0:
            p = p * np.array([-1, 1], np.float32)
        body.append(struct.pack("<I", n) + p.astype(np.float32).tobytes() + tris.tobytes())
        bpy.data.meshes.remove(me)
    with open(out, "wb") as f:
        f.write(b"BXF1" + struct.pack("<I", count) + b"".join(body))
    print("wrote", out, count)


main(sys.argv[sys.argv.index("--") + 1:])
