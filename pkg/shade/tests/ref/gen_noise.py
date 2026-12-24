# SPDX-License-Identifier: GPL-3.0-or-later
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from texture_ref import np, pick, points, table

TYPES = ("MULTIFRACTAL", "FBM", "HYBRID_MULTIFRACTAL", "RIDGED_MULTIFRACTAL", "HETERO_TERRAIN")
N = 49
FAR = (0, 1, -1, 7, 0.5, 99999.5, -100000, 123456.7, -1234567.5, 3e7, 1e9, -4e12, 1e20)


def columns(rng, arg):
    c = {
        "v": points(rng, N, 20, *FAR),
        "w": pick(rng, N, lambda n: rng.uniform(-20, 20, n), *FAR),
        "scale": pick(rng, N, lambda n: rng.uniform(-5, 5, n), 0, 1, 5),
        "detail": pick(rng, N, lambda n: rng.uniform(0, 8, n), -1, 0, 0.5, 2, 15, 20),
        "rough": pick(rng, N, lambda n: rng.uniform(0, 1, n), -1, 0, 1, 1.5),
        "lac": pick(rng, N, lambda n: rng.uniform(0.5, 3, n), 0, 1, 2),
        "offset": pick(rng, N, lambda n: rng.uniform(-1, 2, n), 0, 1),
        "gain": pick(rng, N, lambda n: rng.uniform(0, 3, n), 0, 1, 100),
        "dist": pick(rng, N, lambda n: rng.uniform(-2, 2, n), 0),
    }
    for k in c:
        c[k][0] = 0
    return c


def build(b, arg):
    dim, kind, norm = arg
    inputs = {
        "Scale": "scale", "Detail": "detail", "Roughness": "rough", "Lacunarity": "lac",
        "Offset": "offset", "Gain": "gain", "Distortion": "dist",
    }
    if dim != 1:
        inputs["Vector"] = "v"
    if dim in (1, 4):
        inputs["W"] = "w"
    n = b.node("ShaderNodeTexNoise", {"noise_dimensions": "%dD" % dim, "noise_type": kind, "normalize": norm}, {})
    for k, v in inputs.items():
        s = next((s for s in n.inputs if s.identifier == k and s.enabled), None)
        if s is not None:
            b.nt.links.new(b.attr(v), s)
    return [n.outputs["Fac"], n.outputs["Color"]]


combos = []
for d in (1, 2, 3, 4):
    for i, k in enumerate(TYPES):
        for norm in (True, False) if k == "FBM" else (True,):
            combos.append(((d, i, norm), (d, k, norm)))
table("noise", 1, combos, columns, build)
