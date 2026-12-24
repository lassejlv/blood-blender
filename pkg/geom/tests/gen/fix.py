# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes fixtures for tests/fixture_tests.blood. Used by scripts run as
~/blender/blender --background --python pkg/geom/tests/gen/NAME.py"""
import os
import random
import struct

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")


def f32(x):
    """x rounded to float, as Blender stores it."""
    return struct.unpack("<f", struct.pack("<f", x))[0]


class Fixture:
    def __init__(self, name, note):
        import bpy
        self.path = os.path.join(DATA, name)
        self.out = ["# %s\n# From the Blender %s binary (%s) by tests/gen/%s\n" % (
            note, bpy.app.version_string, bpy.app.build_hash.decode(), os.path.basename(_script()))]

    def tag(self, word):
        self.out.append("\n%s " % word)

    def i(self, *xs):
        self.out.extend("%d " % x for x in xs)

    def f(self, *xs):
        self.out.extend("%08x " % struct.unpack("<I", struct.pack("<f", x))[0] for x in xs)

    def d(self, *xs):
        self.out.extend("%016x " % struct.unpack("<Q", struct.pack("<d", x))[0] for x in xs)

    def vecs(self, vs):
        self.i(len(vs))
        for v in vs:
            self.f(*v)

    def ints(self, xs):
        self.i(len(xs))
        self.i(*xs)

    def save(self):
        with open(self.path, "w") as f:
            f.write("".join(self.out).replace(" \n", "\n").strip() + "\n")


def _script():
    import sys
    return sys.argv[sys.argv.index("--python") + 1] if "--python" in sys.argv else "?"


def rng(seed):
    return random.Random(seed)


def vec(r, scale=1.0, dims=3):
    return tuple(f32(r.uniform(-scale, scale)) for _ in range(dims))
