# SPDX-License-Identifier: GPL-3.0-or-later
"""blender --background --factory-startup --python make_fixtures.py -- SOLVER KIND COUNT SEED OUT [OPERANDS] [tag]

KIND is one of shapes.KINDS, or "all" to go round them. Writes OUT and prints one line per case with "tag -v".
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True

import numpy as np

import oracle
import shapes


def main(argv):
    solver, kind, count, seed, out = argv[0].upper(), argv[1], int(argv[2]), int(argv[3]), argv[4]
    operands = int(argv[5]) if len(argv) > 5 and argv[5].isdigit() else 2
    tag = "tag" in argv
    runner = oracle.Runner()
    cases = []
    for i in range(count):
        rng = np.random.default_rng([seed, i])
        k = shapes.KINDS[i % len(shapes.KINDS)] if kind == "all" else kind
        meshes = [oracle.make_mesh("m%d" % n, v, f) for n, (v, f) in enumerate(shapes.operands(rng, k, operands))]
        if tag:
            for n, me in enumerate(meshes):
                oracle.tag_attrs(me, rng, n + 1)
        use_self = k in ("self", "soup") or (k == "open" and i % 4 == 0)
        hole = k in ("open", "soup") and rng.random() < 0.5
        blob, stats = runner.run(meshes, oracle.OPS[int(rng.integers(3))], solver, use_self, hole)
        cases.append(blob)
        if "-v" in argv:
            print("case", i, k, stats)
    oracle.write(out, cases)
    print("wrote", out, len(cases), "cases", os.path.getsize(out), "bytes")


main(sys.argv[sys.argv.index("--") + 1:])
