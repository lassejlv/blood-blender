# SPDX-License-Identifier: GPL-3.0-or-later
"""blender --background --factory-startup --python dense.py -- SOLVER OUT [LARGEST]

Dense meshes for timing. The file has Blender's own time for each case (the modifier's execution time)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True

import numpy as np

import oracle
import shapes


def block(n):
    """A cube with n x n quads on every side."""
    v, f, at = [], [], {}
    def vert(p):
        if p not in at:
            at[p] = len(v)
            v.append(tuple(2 * c / n - 1 for c in p))
        return at[p]
    for axis in range(3):
        for side in (0, n):
            for i in range(n):
                for j in range(n):
                    q = []
                    for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                        p = [0, 0, 0]
                        p[axis] = side
                        p[(axis + 1) % 3] = a
                        p[(axis + 2) % 3] = b
                        q.append(vert(tuple(p)))
                    f.append(tuple(q if side else reversed(q)))
    return v, f


def main(argv):
    solver, out = argv[0].upper(), argv[1]
    largest = int(argv[2]) if len(argv) > 2 else 512
    r = oracle.Runner()
    cases = []
    rot = shapes.random_rotation(np.random.default_rng(3))
    for n in (64, 128, 256, 512, 1024):
        if n > largest:
            break
        a = shapes.torus(n, n // 2)
        b = shapes.move(shapes.rotate(shapes.torus(n, n // 2), rot), (0.3, 0.2, 0.1))
        for name, pair, op in (("tori", (a, b), "DIFFERENCE"),
                               ("spheres", (shapes.uv_sphere(n, n // 2), shapes.move(shapes.uv_sphere(n, n // 2), (0.5, 0.31, 0.2))), "UNION"),
                               ("blocks, sides in one plane", (block(n // 4), shapes.move(block(n // 4), (0.5, 0.5, 0.0))), "UNION")):
            blob, stats = r.run([oracle.make_mesh("d%d" % i, *shapes.rounded(s)) for i, s in enumerate(pair)], op, solver)
            cases.append(blob)
            print(name, n, sum(len(s[1]) for s in pair), "faces", "%.1f ms" % (stats[3] * 1000), flush=True)
    oracle.write(out, cases)


main(sys.argv[sys.argv.index("--") + 1:])
