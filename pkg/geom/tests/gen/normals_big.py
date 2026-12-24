# SPDX-License-Identifier: GPL-3.0-or-later
"""Hashes of the normals and tangents of a grid of 40,000 quads, large enough for Blender to use
threads. Writes normals_big.txt. Run it with `blender --background -t 1 --python FILE`: the C++
adds up tangents in any order on more threads. `-- save FILE` writes the raw tangents instead, and
`-- compare FILE` counts what differs from them."""
import array
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fixture  # noqa: E402

N = 200
MASK = (1 << 64) - 1


class Rng:
    """The generator of fix.hh."""

    def __init__(self, s):
        self.s = s

    def next(self):
        self.s = (self.s + 0x9E3779B97F4A7C15) & MASK
        z = self.s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
        return z ^ (z >> 31)

    def unit(self):
        return (self.next() >> 40) / 16777216.0


def mix(floats):
    h = 0xCBF29CE484222325
    for x in array.array("I", array.array("f", floats).tobytes()):
        h = ((h ^ x) * 0x100000001B3) & MASK
    return h


def get(coll, prop, n):
    a = array.array("f", [0.0]) * (len(coll) * n)
    coll.foreach_get(prop, a)
    return a


r = Rng(5)
w = N + 1
verts = [(x * 0.125, y * 0.125, r.unit() * 0.25) for y in range(w) for x in range(w)]
faces = [(y * w + x, y * w + x + 1, (y + 1) * w + x + 1, (y + 1) * w + x) for y in range(N) for x in range(N)]
me = bpy.data.meshes.new("big")
me.from_pydata(verts, [], faces)
me.shade_smooth()  # New faces are marked sharp.
# Edges are marked by their vertices, whatever order Blender gives them.
sharp = me.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
for i, e in enumerate(me.edges):
    a, b = e.vertices
    sharp.data[i].value = (a * 3 + b * 4) % 10 == 0
uv = me.uv_layers.new(name="UVMap")
flat = array.array("f")
for loop in me.loops:
    p = verts[loop.vertex_index]
    u = p[0] * 0.0625 + p[2] * 0.5
    flat.extend((-u if loop.index // 4 % N >= N // 2 else u, p[1] * 0.0625))
uv.uv.foreach_set("vector", flat)
me.calc_tangents(uvmap="UVMap")
tangents = array.array("f")
for loop in me.loops:
    tangents.extend(loop.tangent)
    tangents.append(loop.bitangent_sign)

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if args[:1] == ["save"]:
    with open(args[1], "wb") as f:
        tangents.tofile(f)
elif args[:1] == ["compare"]:
    other = array.array("f")
    with open(args[1], "rb") as f:
        other.frombytes(f.read())
    diff = [abs(a - b) for a, b in zip(tangents, other)]
    print("differ: %d of %d numbers, by at most %g" % (sum(d != 0 for d in diff), len(diff), max(diff)))
else:
    fx = Fixture("normals_big.txt", "Hashes of a grid of 40,000 quads: vertex, face and corner normals, tangents. One thread")
    fx.tag("big")
    fx.i(N)
    for a in (get(me.vertex_normals, "vector", 3), get(me.polygon_normals, "vector", 3), get(me.corner_normals, "vector", 3), tangents):
        fx.out.append("%016x " % mix(a))
    fx.save()
