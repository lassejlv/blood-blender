# SPDX-License-Identifier: GPL-3.0-or-later
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from texture_ref import np, pick, points, table

N = 700


def columns(rng, arg):
    v = points(rng, N, 2, 0, 1, -1, 0.5, 1000)
    v[0] = 0
    sides = np.where(rng.random(N) < 0.4, rng.integers(2, 9, N), rng.uniform(2, 9, N))
    return {
        "v": v,
        "sides": pick(rng, N, lambda n: sides, 0, 2, 2.05, 2.95, 3, 4, 1000, 100.5),
        "round": pick(rng, N, lambda n: rng.uniform(0, 1, n), -1, 0, 0.01, 0.99, 1, 2),
    }


def build(b, norm):
    n = b.node("ShaderNodeRadialTiling", {"normalize": norm}, {"Vector": "v", "Sides": "sides", "Roundness": "round"})
    return [n.outputs[k] for k in ("Segment Coordinates", "Segment ID", "Segment Width", "Segment Rotation")]


table("radial_tiling", 8, [((n,), n) for n in (False, True)], columns, build)
