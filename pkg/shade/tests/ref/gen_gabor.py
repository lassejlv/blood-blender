# SPDX-License-Identifier: GPL-3.0-or-later
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from texture_ref import np, pick, points, table

N = 400


def columns(rng, kind):
    o = points(rng, N, 1, 0, 1, -1)
    o[:2] = ((2**0.5, 2**0.5, 0), (0, 0, 0))
    return {
        "v": points(rng, N, 5, 0, 1, -1, 0.5, 1000.25, -123456.7, 1e9),
        "scale": pick(rng, N, lambda n: rng.uniform(-3, 3, n), 0, 1, 5),
        "freq": pick(rng, N, lambda n: rng.uniform(0, 8, n), -1, 0, 2, 100),
        "aniso": pick(rng, N, lambda n: rng.uniform(0, 1, n), -1, 0, 1, 2),
        "angle": pick(rng, N, lambda n: rng.uniform(-7, 7, n), 0, 0.7853982),
        "dir": o,
    }


def build(b, kind):
    angle = {"Orientation 2D": "angle"} if kind == "2D" else {"Orientation 3D": "dir"}
    n = b.node("ShaderNodeTexGabor", {"gabor_type": kind}, {
        "Vector": "v", "Scale": "scale", "Frequency": "freq", "Anisotropy": "aniso", **angle})
    return [n.outputs[k] for k in ("Value", "Phase", "Intensity")]


table("gabor", 9, [((i,), k) for i, k in enumerate(("2D", "3D"))], columns, build)
