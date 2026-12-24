# SPDX-License-Identifier: GPL-3.0-or-later
"""Wavelet noise and guiding, plugin by plugin. Mantaflow leaves a 24 MB noise tile in the working
folder, so this one works in a temporary one."""
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fluid_manta import STRIDE, Fix, Sim, flags_of, fnv, keep, m, pack, smooth  # noqa: E402

os.chdir(tempfile.mkdtemp())
X, Y, Z = 14, 12, 11
rng = np.random.default_rng(11)
fix = Fix()
sim = Sim(X, Y, Z, 0.8)
fine = Sim(X * 2, Y * 2, Z * 2, 0.8)
shape = (Z, Y, X)
vel = pack(fix, "vel", np.stack([smooth(rng, shape) for _ in range(3)], -1) * 3.0, 0.03125)
target = pack(fix, "target", np.stack([smooth(rng, shape) for _ in range(3)], -1) * 2.0, 0.03125)
z, y, x = np.meshgrid(*[np.arange(s) + 0.5 for s in shape], indexing="ij")
obs = pack(fix, "phi_obs", np.clip(np.sqrt((x - 9) ** 2 + (y - 7) ** 2 + (z - 6) ** 2) - 2.2, -4, 4), 0.03125)
flags = flags_of(sim, obs, "xZ")
F = sim.get(flags).copy()
fix.add("flags", "b", F)

g = sim.real()
m.computeEnergy(flags=flags, vel=sim.mac(vel), energy=g)
keep(fix, "energy", sim.get(g))
t = sim.flags(F)
m.extrapolateSimpleFlags(flags=flags, val=t, distance=2, flagFrom=2, flagTo=1)
keep(fix, "extrapolate_flags", sim.get(t))
m.extrapolateSimpleFlags(flags=t, val=g, distance=6, flagFrom=1, flagTo=2)
keep(fix, "extrapolate_energy", sim.get(g))
m.computeWaveletCoeffs(g)
keep(fix, "wavelet", sim.get(g))
E = sim.get(g).copy()

uv = sim.vec()
m.resetUvGrid(target=uv, offset=m.vec3(1, 2, 3))
m.advectSemiLagrange(flags=flags, vel=sim.mac(vel), grid=uv, order=2)
sim.s.timeTotal = 3.7
m.updateUvWeight(resetTime=8.0, index=1, numUvs=2, uv=uv, offset=m.vec3(1, 2, 3))
keep(fix, "uv", sim.get(uv))
fix.add("uv_weight", "f", [m.getUvWeight(uv)])
UV = sim.get(uv).copy()
sim.s.timeTotal = 4.1
m.updateUvWeight(resetTime=8.0, index=1, numUvs=2, uv=uv, offset=m.vec3(1, 2, 3))
keep(fix, "uv_reset", sim.get(uv))

big = fine.flags(np.kron(F, np.ones((2, 2, 2), np.int32)))
fine.s.timeTotal = 1.3
noise = fine.s.create(m.NoiseField, fixedSeed=265, loadFromFile=True)
noise.posScale = m.vec3(X, Y, Z) * (1.0 / 2.0)
noise.timeAnim = 0.1
tile = np.fromfile("waveletNoiseTile.bin", "<f4")
fix.add("tile", "f", tile[::200003])
fix.add("tile#", "b", np.frombuffer(fnv(tile.reshape(-1, 256)[::97].tobytes()).to_bytes(8, "little"), np.uint8))
v = fine.mac()
m.applyNoiseVec3(flags=big, target=v, noise=noise, scale=0.7, scaleSpatial=2.0, weight=sim.real(E), uv=sim.vec(UV))
keep(fix, "noise", fine.get(v))
v = sim.mac(vel)
noise = sim.s.create(m.NoiseField, fixedSeed=265, loadFromFile=True)
noise.posScale = m.vec3(X, Y, Z) * (1.0 / 2.0)
m.applyNoiseVec3(flags=flags, target=v, noise=noise, scale=0.7, scaleSpatial=4.0, weight=sim.real(E), uv=sim.vec(UV))
keep(fix, "noise_same", sim.get(v))

for name, beta in (("wide", 5), ("narrow", 2)):
    v = sim.mac(vel)
    p = sim.real()
    m.releaseMG(sim.s)
    m.PD_fluid_guiding(vel=v, velT=sim.mac(target), flags=flags, weight=sim.real(np.full(shape, 1.5, np.float32)), blurRadius=beta,
                       pressure=p, tau=1.0, sigma=0.99, theta=1.0, preconditioner=3, zeroPressureFixing=False)
    keep(fix, f"guided_{name}", sim.get(v))
    keep(fix, f"guided_pressure_{name}", sim.get(p))
    m.releaseBlurPrecomp()
fix.add("stride", "i", [STRIDE])
fix.save("tests/data/fluid_noise.fix")
sys.stdout.flush()
os._exit(0)
