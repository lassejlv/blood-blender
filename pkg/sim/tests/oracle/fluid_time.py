# SPDX-License-Identifier: GPL-3.0-or-later
"""Times Blender's own advection and pressure on the grid of fluid/bench.blood. Writes nothing."""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fluid_manta import Sim, m  # noqa: E402

sim = Sim(64, 64, 64, 0.8)
k, j, i = np.meshgrid(*[np.arange(64)] * 3, indexing="ij")
wave = lambda a, b: ((a * 7 + b * 5) % 32) / 16.0 - 1.0
vel = np.stack([wave(j, k), wave(k, i), wave(i, j)], -1)
flags = sim.flags()
flags.initDomain(boundaryWidth=0, phiWalls=sim.level(), outflow="Z")
flags.fillGrid()
V, g, p = sim.mac(vel), sim.mac(), sim.real()


def best(f):
    out = []
    for _ in range(9):
        sim.get(g)[...] = vel
        t = time.perf_counter()
        f()
        out.append(time.perf_counter() - t)
    return min(out) * 1000


print("advect_mac %.1f ms" % best(lambda: m.advectSemiLagrange(flags=flags, vel=V, grid=g, order=2)))
print("pressure %.1f ms" % best(lambda: m.solvePressure(flags=flags, vel=g, pressure=p, preconditioner=3)))
sys.stdout.flush()
os._exit(0)
