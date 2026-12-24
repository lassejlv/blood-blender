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

import oracle
import shapes


def edges(runner, count, seed):
    """One mesh above and one below the size where Blender numbers edges in another way."""
    for segments, rings in ((34, 31), (12, 8)):
        yield runner.run([oracle.make_mesh("a", *shapes.uv_sphere(segments, rings)),
                          oracle.make_mesh("b", *shapes.scale(shapes.cube(), 0.1))], "INTERSECT", "MANIFOLD")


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
