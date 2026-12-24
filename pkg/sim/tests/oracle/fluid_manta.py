# SPDX-License-Identifier: GPL-3.0-or-later
"""Helpers for the fluid oracles: Mantaflow's own grids, as Blender 5.3.1's `manta` module has them.

Results are kept as every STRIDE-th value plus a hash of all bytes, so a test can prove that a whole
grid is the same bit for bit without storing it.
"""
import ctypes
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fix  # noqa: E402

import tempfile  # noqa: E402

import bpy  # noqa: E402

# Blender registers the class hierarchy of `manta` when the first domain starts, not on import.
bpy.ops.mesh.primitive_cube_add()
_domain = bpy.context.object.modifiers.new("Fluid", "FLUID")
_domain.fluid_type = "DOMAIN"
_domain.domain_settings.resolution_max = 6
_domain.domain_settings.cache_directory = tempfile.mkdtemp()
_domain.domain_settings.cache_type = "REPLAY"
bpy.context.scene.frame_set(1)
bpy.context.view_layer.update()

import manta as m  # noqa: E402

m.setDebugLevel(0)
INFLOW, OUTFLOW = 8, 16
STRIDE = int(os.environ.get("FLUID_STRIDE", "29"))


def fnv(data):
    h = 0xCBF29CE484222325
    for b in data:
        h = ((h ^ b) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


class Sim:
    """A Mantaflow solver whose grids are numpy arrays as well, z first."""

    def __init__(self, x, y, z, dt=1.0):
        self.dim = (z, y, x)
        self.s = m.Solver(name="oracle", gridSize=m.vec3(x, y, z), dim=3)
        self.s.timestep = dt
        self.keep = []

    def view(self, g, kind, parts=1):
        n = self.dim[0] * self.dim[1] * self.dim[2] * parts
        ptr = ctypes.cast(int(g.getDataPointer(), 16), ctypes.POINTER(kind))
        a = np.ctypeslib.as_array(ptr, shape=(n,))
        return a.reshape(self.dim + ((parts,) if parts > 1 else ()))

    def make(self, what, kind, parts, values):
        g = self.s.create(what)
        self.keep.append(g)
        if values is not None:
            self.view(g, kind, parts)[...] = values
        return g

    def real(self, values=None):
        return self.make(m.RealGrid, ctypes.c_float, 1, values)

    def level(self, values=None):
        return self.make(m.LevelsetGrid, ctypes.c_float, 1, values)

    def ints(self, values=None):
        return self.make(m.IntGrid, ctypes.c_int, 1, values)

    def flags(self, values=None):
        return self.make(m.FlagGrid, ctypes.c_int, 1, values)

    def mac(self, values=None):
        return self.make(m.MACGrid, ctypes.c_float, 3, values)

    def vec(self, values=None):
        return self.make(m.VecGrid, ctypes.c_float, 3, values)

    def get(self, g):
        t = type(g).__name__
        if "MAC" in t or "Vec" in t:
            return self.view(g, ctypes.c_float, 3)
        return self.view(g, ctypes.c_int if "Flag" in t or "Int" in t or "int" in t else ctypes.c_float)


def keep(fix, name, a):
    a = np.ascontiguousarray(a)
    fix.add(name, "i" if a.dtype.kind == "i" else "f", a.ravel()[::STRIDE])
    fix.add(name + "#", "b", np.frombuffer(fnv(a.tobytes()).to_bytes(8, "little"), np.uint8))


def smooth(rng, shape, times=2):
    """Noise from -1 to 1 without sharp steps."""
    a = rng.uniform(-1, 1, shape)
    for _ in range(times):
        for ax in range(3):
            a = (np.roll(a, 1, ax) + 2 * a + np.roll(a, -1, ax)) / 4
    return a / np.abs(a).max()


def pack(fix, name, a, scale):
    """Stores `a` as bytes and returns what a test reads back: (byte - 128) * scale."""
    q = np.clip(np.round(a / scale) + 128, 0, 255).astype(np.uint8)
    fix.add(name, "b", q)
    return ((q.astype(np.float32) - np.float32(128)) * np.float32(scale)).astype(np.float32)


def flags_of(sim, obs, open_sides):
    """Fluid everywhere but in walls and in `obs`, with outflow at the open sides."""
    flags = sim.flags()
    walls = sim.level()
    flags.initDomain(boundaryWidth=0, phiWalls=walls, outflow=open_sides)
    walls.join(sim.level(obs))
    m.setObstacleFlags(flags=flags, phiObs=walls, boundaryWidth=1)
    flags.fillGrid()
    m.resetOutflow(flags=flags, real=sim.real())
    return flags
