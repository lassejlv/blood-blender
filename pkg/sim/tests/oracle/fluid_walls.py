# SPDX-License-Identifier: GPL-3.0-or-later
"""The plugins for fractional obstacles, free surfaces, viscosity and changes of resolution."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fluid_manta import STRIDE, Fix, Sim, keep, m, pack, smooth  # noqa: E402

X, Y, Z = 14, 12, 11
rng = np.random.default_rng(8)
fix = Fix()
sim = Sim(X, Y, Z, 0.8)
shape = (Z, Y, X)
vel = pack(fix, "vel", np.stack([smooth(rng, shape) for _ in range(3)], -1) * 3.0, 0.03125)
force = pack(fix, "force", np.stack([smooth(rng, shape) for _ in range(3)], -1) * 0.5, 0.0078125)
curv = pack(fix, "curv", smooth(rng, shape), 0.0078125)
z, y, x = np.meshgrid(*[np.arange(s) + 0.5 for s in shape], indexing="ij")
ball = lambda cx, cy, cz, r: np.sqrt((x - cx) ** 2 + (y - cy) ** 2 + (z - cz) ** 2) - r
obs = pack(fix, "phi_obs", np.clip(ball(9, 7, 4, 2.3), -4, 4), 0.03125)
inn = pack(fix, "phi_in", np.clip(ball(4, 5, 3, 1.8), -4, 4), 0.03125)
phi = pack(fix, "phi", np.clip(z - 6.3 + 0.6 * np.sin(x * 0.7), -4, 4), 0.03125)

flags = sim.flags()
walls = sim.level()
flags.initDomain(boundaryWidth=1, phiWalls=walls, outflow="X")
walls.join(sim.level(obs))
frac = sim.mac()
m.updateFractions(flags=flags, phiObs=walls, fractions=frac, boundaryWidth=1, fracThreshold=0.05)
keep(fix, "fractions", sim.get(frac))
m.setObstacleFlags(flags=flags, phiObs=walls, fractions=frac, phiIn=sim.level(inn))
P = sim.level(phi)
P.subtract(sim.level(obs))
keep(fix, "subtract", sim.get(P))
flags.updateFromLevelset(P)
keep(fix, "flags", sim.get(flags))
g = sim.level()
g.initFromFlags(flags)
keep(fix, "from_flags", sim.get(g))
g = sim.mac(vel)
m.setWallBcs(flags=flags, vel=g, phiObs=walls, fractions=frac)
keep(fix, "wall_bcs_frac", sim.get(g))
g = sim.mac(vel)
m.extrapolateMACSimple(flags=flags, vel=g, distance=4, intoObs=True)
keep(fix, "extrapolate_mac", sim.get(g))
w = sim.mac(np.maximum(force, 0))
g = sim.mac(vel)
m.extrapolateMACFromWeight(vel=g, weight=w, distance=2)
keep(fix, "from_weight", sim.get(g))
keep(fix, "weight", sim.get(w))
g = sim.mac(vel)
m.cgSolveDiffusion(flags, g, 0.3)
keep(fix, "diffusion", sim.get(g))
for name, kw in {
    "fractions": dict(fractions=frac, obvel=sim.mac(force)),
    "ghost": dict(phi=P),
    "tension": dict(phi=P, curv=sim.real(curv), surfTens=0.2, fractions=frac),
}.items():
    g = sim.mac(vel)
    p = sim.real()
    m.solvePressure(flags=flags, vel=g, pressure=p, **kw)
    keep(fix, "pressure_" + name, sim.get(p))
    keep(fix, "pressure_vel_" + name, sim.get(g))
fine = Sim(2 * X, 2 * Y, 2 * Z)
g = fine.real()
m.interpolateGrid(target=g, source=sim.real(phi))
keep(fix, "interpolate", fine.get(g)[::5])
g = fine.mac()
m.interpolateMACGrid(target=g, source=sim.mac(vel))
keep(fix, "interpolate_mac", fine.get(g)[::5])
fix.add("stride", "i", [STRIDE])
fix.save("tests/data/fluid_walls.fix")
sys.stdout.flush()
os._exit(0)
