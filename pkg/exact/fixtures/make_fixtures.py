# SPDX-License-Identifier: GPL-3.0-or-later
"""blender --background --factory-startup --python make_fixtures.py -- SOLVER KIND COUNT SEED OUT [OPERANDS] [tag] [turn] [mats] [normals]

KIND is one of shapes.KINDS, or "all" to go round them. Writes OUT and prints one line per case with "tag -v".
An OUT that ends in .gz is packed. "mats" gives the operands materials, some shared and some slots empty, and goes
through both material modes; "normals" gives them custom normals.
"tag" gives the operands attributes on every domain, "turn" gives all but the first a
transform, some of them mirrored (the first stays put so that the matrix in the file is the one Blender used).
OPERANDS above 2 go in as a collection. Use "blender --threads 1" for open meshes with "hole tolerant": with more
threads Blender writes those triangles in the order the threads finish.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True

import bpy
import numpy as np
from mathutils import Matrix

import oracle
import shapes


def random_transform(rng):
    m = shapes.random_rotation(rng) if rng.random() < 0.6 else np.eye(3)
    m = m @ np.diag(rng.choice([1.0, 1.0, 0.5, 2.0, -1.0, 1.3], 3))
    t = rng.uniform(-0.5, 0.5, 3) if rng.random() < 0.6 else rng.integers(-1, 2, 3) / 2
    return Matrix([list(map(float, m[i])) + [float(t[i])] for i in range(3)] + [[0, 0, 0, 1]])


def add_materials(me, rng, pool):
    for i in rng.integers(0, len(pool), int(rng.integers(0, 5))):
        me.materials.append(pool[i])
    if len(me.polygons):
        me.polygons.foreach_set("material_index", rng.integers(0, max(1, len(me.materials)) + (rng.random() < 0.3), len(me.polygons)).astype(np.int32))


def add_normals(me, rng):
    if len(me.loops):
        n = rng.normal(size=(len(me.loops), 3))
        me.normals_split_custom_set((n / np.linalg.norm(n, axis=1, keepdims=True)).tolist())


def main(argv):
    solver, kind, count, seed, out = argv[0].upper(), argv[1], int(argv[2]), int(argv[3]), argv[4]
    operands = int(argv[5]) if len(argv) > 5 and argv[5].isdigit() else 2
    tag = "tag" in argv
    runner = oracle.Runner()
    pool = [bpy.data.materials.new("mat%d" % i) for i in range(5)] + [None] if "mats" in argv else None
    cases = []
    for i in range(count):
        rng = np.random.default_rng([seed, i])
        k = shapes.KINDS[i % len(shapes.KINDS)] if kind == "all" else kind
        meshes = [oracle.make_mesh("m%d" % n, v, f) for n, (v, f) in enumerate(shapes.operands(rng, k, operands))]
        if tag:
            for n, me in enumerate(meshes):
                oracle.tag_attrs(me, rng, n + 1)
        if pool:
            for me in meshes:
                add_materials(me, rng, pool)
        if "normals" in argv:
            for me in meshes[:1] if i % 3 == 0 else meshes[1:] if i % 3 == 1 else meshes:
                add_normals(me, rng)
        transforms = [random_transform(rng) if n else Matrix.Identity(4) for n in range(len(meshes))] if "turn" in argv else None
        use_self = k in ("self", "soup") or (k == "open" and i % 4 == 0)
        hole = k in ("open", "soup") and rng.random() < 0.5
        blob, stats = runner.run(meshes, oracle.OPS[int(rng.integers(3))], solver, use_self, hole, transforms, material_mode=("INDEX", "TRANSFER")[i // len(shapes.KINDS) % 2] if pool else None)
        cases.append(blob)
        if "-v" in argv:
            print("case", i, k, stats)
    oracle.write(out, cases)
    print("wrote", out, len(cases), "cases", os.path.getsize(out), "bytes")


main(sys.argv[sys.argv.index("--") + 1:])
