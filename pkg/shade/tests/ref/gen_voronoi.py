# SPDX-License-Identifier: GPL-3.0-or-later
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from texture_ref import np, pick, points, table

FEATURES = ("F1", "F2", "SMOOTH_F1", "DISTANCE_TO_EDGE", "N_SPHERE_RADIUS")
METRICS = ("EUCLIDEAN", "MANHATTAN", "CHEBYCHEV", "MINKOWSKI")
OUTPUTS = ("Distance", "Color", "Position", "W", "Radius")
N = 11
FAR = (0, 1, -1, 0.5, 1000.25, -123456.7, 3e7, -1e12)


def columns(rng, arg):
    c = {
        "v": points(rng, N, 5, *FAR),
        "w": pick(rng, N, lambda n: rng.uniform(-5, 5, n), *FAR),
        "scale": pick(rng, N, lambda n: rng.uniform(-3, 3, n), 0, 1, 5),
        "detail": pick(rng, N, lambda n: rng.integers(0, 2, n) * rng.uniform(0, 3, n), -1, 0.5, 2, 4),
        "rough": pick(rng, N, lambda n: rng.uniform(0, 1, n), -1, 0, 1, 1.5),
        "lac": pick(rng, N, lambda n: rng.uniform(0.5, 3, n), 1, 2),
        "smooth": pick(rng, N, lambda n: rng.uniform(0, 1, n), -1, 0, 1, 2),
        "exp": pick(rng, N, lambda n: rng.uniform(0.3, 6, n), 0.5, 1, 2, 32),
        "rand": pick(rng, N, lambda n: rng.uniform(0, 1, n), -1, 0, 1, 2),
    }
    for k in ("v", "w", "detail"):
        c[k][0] = 0
    return c


def build(b, arg):
    dim, feature, metric, norm = arg
    n = b.node("ShaderNodeTexVoronoi", {"voronoi_dimensions": "%dD" % dim, "feature": feature, "distance": metric, "normalize": norm}, {})
    inputs = {
        "Vector": "v", "W": "w", "Scale": "scale", "Detail": "detail", "Roughness": "rough", "Lacunarity": "lac",
        "Smoothness": "smooth", "Exponent": "exp", "Randomness": "rand",
    }
    for k, v in inputs.items():
        s = next((s for s in n.inputs if s.identifier == k and s.enabled), None)
        if s is not None:
            b.nt.links.new(b.attr(v), s)
    outs = {s.identifier: s for s in n.outputs if s.enabled}
    zero = {k: b.node("ShaderNodeCombineXYZ" if k in ("Color", "Position") else "ShaderNodeValue").outputs[0] for k in OUTPUTS}
    return [outs.get(k, zero[k]) for k in OUTPUTS]


combos = []
for d in (1, 2, 3, 4):
    for i, f in enumerate(FEATURES):
        metrics = METRICS if d > 1 and i < 3 else METRICS[:1]
        for m, metric in enumerate(metrics):
            combos.append(((d, i, m, (i + m + d) % 2), (d, f, metric, bool((i + m + d) % 2))))
            if i != 4:
                combos.append(((d, i, m, (i + m + d + 1) % 2), (d, f, metric, bool((i + m + d + 1) % 2))))
table("voronoi", 2, combos, columns, build)
