# SPDX-License-Identifier: GPL-3.0-or-later
"""blender --background --threads 8 --factory-startup --python manifold.py -- SET OUT [COUNT] [SEED] [-v]

What make_fixtures.py cannot ask for. Eight threads, because the order of the edges of a mesh with 1000
faces or more follows the number of threads.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True

import numpy as np
from mathutils import Matrix

import oracle
import shapes


def edges(runner, count, seed):
    """One mesh above and one below the size where Blender numbers edges in another way."""
    for segments, rings in ((34, 31), (12, 8)):
        yield runner.run([oracle.make_mesh("a", *shapes.uv_sphere(segments, rings)),
                          oracle.make_mesh("b", *shapes.scale(shapes.cube(), 0.1))], "INTERSECT", "MANIFOLD")


def random_op(rng):
    return oracle.OPS[int(rng.integers(3))]


def plane(runner, count, seed):
    """Half of the cuts by a single quad, which the solver takes for a plane, the others by a quad that
    is bent or turned the other way, and by pairs that the special case does not cover."""
    for i in range(count):
        rng = np.random.default_rng([seed, i])
        solid = shapes.place(shapes.closed(rng), rng, rng.choice(["free", "grid", "turn"]))
        quad = shapes.grid(1, 1, 0.3, rng if i % 8 == 7 else None)
        quad = shapes.place(quad, rng, rng.choice(["free", "grid", "turn"]))
        pair = [shapes.rounded(solid), shapes.rounded(quad)]
        if i % 16 == 3:
            pair.reverse()
        op = random_op(rng) if i % 8 == 1 else "DIFFERENCE"
        yield runner.run([oracle.make_mesh("m%d" % n, v, f) for n, (v, f) in enumerate(pair)], op, "MANIFOLD")


def moved(runner, count, seed):
    """Operands with transforms: turned, scaled unevenly, mirrored."""
    for i in range(count):
        rng = np.random.default_rng([seed, i])
        operands = 2 + i % 3
        meshes = [oracle.make_mesh("m%d" % n, *shapes.rounded(shapes.closed(rng))) for n in range(operands)]
        transforms = []
        for n in range(operands):
            t = Matrix(shapes.random_rotation(rng).tolist()).to_4x4()
            for k in range(3):
                s = float(rng.uniform(0.3, 1.5)) * (-1 if rng.random() < 0.15 else 1)
                for r in range(3):
                    t[r][k] *= s
                t[k][3] = float(rng.uniform(-0.7, 0.7))
            transforms.append(t if rng.random() < 0.9 else Matrix.Identity(4))
        yield runner.run(meshes, random_op(rng), "MANIFOLD", transforms=transforms)


def dense(runner, count, seed):
    """Above the sizes where the library goes parallel or takes another path."""
    for i in range(count):
        rng = np.random.default_rng([seed, i])
        meshes = []
        for n in range(2):
            k = int(rng.integers(0, 4))
            size = int(rng.integers(30, 140))
            s = [lambda: shapes.uv_sphere(2 * size, size), lambda: shapes.torus(2 * size, size),
                 lambda: shapes.uv_sphere(size, 2 * size), lambda: shapes.cylinder(20 * size, 0.7)][k]()
            meshes.append(oracle.make_mesh("m%d" % n, *shapes.rounded(shapes.place(s, rng, rng.choice(["free", "turn"])))))
        yield runner.run(meshes, random_op(rng), "MANIFOLD")


def main(argv):
    verbose = "-v" in argv
    argv = [a for a in argv if a != "-v"]
    count = int(argv[2]) if len(argv) > 2 else 0
    seed = int(argv[3]) if len(argv) > 3 else 1
    cases = []
    for blob, stats in globals()[argv[0]](oracle.Runner(), count, seed):
        cases.append(blob)
        if verbose:
            print("case", len(cases) - 1, stats)
    oracle.write(argv[1], cases)
    print("wrote", argv[1], len(cases), "cases", os.path.getsize(argv[1]), "bytes")


main(sys.argv[sys.argv.index("--") + 1:])
