# SPDX-License-Identifier: GPL-3.0-or-later
"""Every Mantaflow plugin that a smoke step calls, one by one on the same small grids."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fluid_manta import INFLOW, OUTFLOW, Fix, Sim, keep, m, pack, smooth  # noqa: E402

X, Y, Z = 14, 12, 11
rng = np.random.default_rng(5)
fix = Fix()
sim = Sim(X, Y, Z, 0.8)
shape = (Z, Y, X)

vel = pack(fix, "vel", np.stack([smooth(rng, shape) for _ in range(3)], -1) * 3.0, 0.03125)
dens = pack(fix, "density", np.maximum(smooth(rng, shape), 0), 0.0078125)
heat = pack(fix, "heat", smooth(rng, shape) * 2, 0.015625)
fuel = pack(fix, "fuel", np.maximum(smooth(rng, shape), 0) * 1.5, 0.015625)
react = pack(fix, "react", np.maximum(smooth(rng, shape), 0), 0.0078125)
force = pack(fix, "force", np.stack([smooth(rng, shape) for _ in range(3)], -1) * 0.5, 0.0078125)
emit = pack(fix, "emission", np.maximum(smooth(rng, shape) - 0.4, 0), 0.0078125)
z, y, x = np.meshgrid(*[np.arange(s) + 0.5 for s in shape], indexing="ij")
ball = lambda cx, cy, cz, r: np.sqrt((x - cx) ** 2 + (y - cy) ** 2 + (z - cz) ** 2) - r
obs = pack(fix, "phi_obs", np.clip(ball(9, 7, 6, 2.2), -4, 4), 0.03125)
inn = pack(fix, "phi_in", np.clip(ball(5, 5, 3, 1.8), -4, 4), 0.03125)
out = pack(fix, "phi_out", np.clip(ball(11, 3, 8, 1.4), -4, 4), 0.03125)
hollow = np.abs(ball(6.5, 6, 5.5, 3.2)) - 0.8
hollow = pack(fix, "phi_hollow", np.clip(hollow, -4, 4), 0.03125)

# Flags and level sets.
flags = sim.flags()
walls = sim.level()
flags.initDomain(boundaryWidth=0, phiWalls=walls, outflow="xZ")
keep(fix, "init_domain", sim.get(flags))
keep(fix, "phi_walls", sim.get(walls))
g = sim.level(hollow)
g.floodFill(boundaryWidth=1)
keep(fix, "flood_fill", sim.get(g))
for inside in (True, False):
    g = sim.level(obs)
    m.extrapolateLsSimple(phi=g, distance=6 if inside else 3, inside=inside)
    keep(fix, f"extrapolate_ls_{int(inside)}", sim.get(g))
    g = sim.vec(force)
    m.extrapolateVec3Simple(vel=g, phi=sim.level(obs), distance=6 if inside else 3, inside=inside)
    keep(fix, f"extrapolate_vec3_{int(inside)}", sim.get(g))
walls.join(sim.level(obs))
keep(fix, "join", sim.get(walls))
m.setObstacleFlags(flags=flags, phiObs=walls, phiOut=sim.level(out), phiIn=sim.level(inn), boundaryWidth=1)
flags.fillGrid()
keep(fix, "flags", sim.get(flags))
F = sim.get(flags).copy()
g = sim.mac(vel)
m.extrapolateMACSimple(flags=flags, vel=g, distance=3)
keep(fix, "extrapolate_mac", sim.get(g))
g = sim.mac()
m.resampleVec3ToMac(source=sim.vec(force), target=g)
keep(fix, "resample_to_mac", sim.get(g))
g = sim.real(dens)
g.setBoundNeumann(1)
keep(fix, "bound_neumann", sim.get(g))

# Advection.
V = sim.mac(vel)
for order in (1, 2):
    g = sim.real(dens)
    m.advectSemiLagrange(flags=flags, vel=V, grid=g, order=order)
    keep(fix, f"advect_{order}", sim.get(g))
    g = sim.mac(vel)
    m.advectSemiLagrange(flags=flags, vel=g, grid=g, order=order)
    keep(fix, f"advect_mac_{order}", sim.get(g))
    g = sim.vec(force)
    m.advectSemiLagrange(flags=flags, vel=V, grid=g, order=order)
    keep(fix, f"advect_vec3_{order}", sim.get(g))

# Forces.
g = sim.mac(vel)
m.vorticityConfinement(vel=g, flags=flags, strength=0.3, strengthCell=sim.real(fuel))
keep(fix, "vorticity", sim.get(g))
g = sim.mac(vel)
m.addBuoyancy(flags=flags, density=sim.real(heat), vel=g, gravity=m.vec3(0.1, 0.02, -0.97), coefficient=0.37, scale=False)
keep(fix, "buoyancy", sim.get(g))
g = sim.mac(vel)
m.addForceField(flags=flags, vel=g, force=sim.vec(force))
keep(fix, "force_field", sim.get(g))
g = sim.mac(vel)
m.addGravity(flags=flags, vel=g, gravity=m.vec3(0.1, 0.02, -0.97), scale=False)
keep(fix, "gravity", sim.get(g))
g = sim.mac(vel)
m.setInitialVelocity(flags=flags, vel=g, invel=sim.vec(force))
keep(fix, "initial_velocity", sim.get(g))
g = sim.mac(vel)
m.setWallBcs(flags=flags, vel=g)
keep(fix, "wall_bcs", sim.get(g))
g = sim.mac(vel)
m.setWallBcs(flags=flags, vel=g, obvel=sim.mac(force))
keep(fix, "wall_bcs_moving", sim.get(g))

# Fire and dissolving.
r = {k: sim.real(a) for k, a in dict(fuel=fuel, density=dens, react=react, red=dens, green=heat, blue=fuel, heat=heat).items()}
m.processBurn(**r, burningRate=0.75, flameSmoke=1.0, ignitionTemp=1.5, maxTemp=3.0, flameSmokeColor=m.vec3(0.7, 0.6, 0.5))
for k, a in r.items():
    keep(fix, "burn_" + k, sim.get(a))
g = sim.real()
m.updateFlame(react=r["react"], flame=g)
keep(fix, "flame", sim.get(g))
for log in (True, False):
    r = {k: sim.real(a) for k, a in dict(density=dens, red=dens, green=heat, blue=fuel, heat=heat).items()}
    m.dissolveSmoke(flags=flags, **r, speed=5, logFalloff=log, dissolveScale=0.4)
    for k, a in r.items():
        keep(fix, f"dissolve_{k}_{int(log)}", sim.get(a))
g = sim.real(dens)
m.applyEmission(flags=flags, target=g, source=sim.real(fuel), emissionTexture=sim.real(emit), type=INFLOW | OUTFLOW)
keep(fix, "emission_applied", sim.get(g))
r = {k: sim.real(a) for k, a in dict(density=dens, heat=heat, fuel=fuel, flame=react, red=dens, green=heat, blue=fuel).items()}
g = sim.mac(vel)
m.resetInObstacle(flags=flags, vel=g, **r)
keep(fix, "reset_vel", sim.get(g))
keep(fix, "reset_flame", sim.get(r["flame"]))
G = sim.flags(F)
g = sim.real(dens)
m.resetOutflow(flags=G, real=g)
keep(fix, "outflow_flags", sim.get(G))
keep(fix, "outflow_density", sim.get(g))
F2 = sim.get(G).copy()

# Pressure. 2 and 3 are the multigrid built anew and the one that is kept, 1 is Cholesky.
closed = sim.flags()
closed.initDomain(boundaryWidth=0, phiWalls=sim.level())
closed.fillGrid()
C = sim.get(closed).copy()
fix.add("closed", "b", C)
for name, f, fixing in (("open", F2, False), ("closed", C, True)):
    for pc in (1, 2, 3):
        g = sim.mac(vel)
        fl = sim.flags(f)
        m.setWallBcs(flags=fl, vel=g)
        p = sim.real()
        if pc == 3:
            m.releaseMG(sim.s)
        m.solvePressure(flags=fl, vel=g, pressure=p, preconditioner=pc, zeroPressureFixing=fixing)
        keep(fix, f"pressure_{name}_{pc}", sim.get(p))
        keep(fix, f"pressure_vel_{name}_{pc}", sim.get(g))
    # The kept multigrid again, although some cells changed what they are.
    f2 = f.copy()
    f2[3:5, 3:6, 3:7] = 2
    fl = sim.flags(f2)
    g = sim.mac(vel)
    m.setWallBcs(flags=fl, vel=g)
    p = sim.real()
    m.solvePressure(flags=fl, vel=g, pressure=p, preconditioner=3, zeroPressureFixing=fixing)
    keep(fix, f"pressure_{name}_kept", sim.get(p))
fix.add("stride", "i", [int(os.environ.get("FLUID_STRIDE", "29"))])
fix.save("tests/data/fluid_smoke.fix")
sys.stdout.flush()
os._exit(0)
