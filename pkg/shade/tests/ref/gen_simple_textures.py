# SPDX-License-Identifier: GPL-3.0-or-later
"""The Wave, Magic, Brick, Checker and Gradient textures."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from texture_ref import np, pick, points, table

FAR = (0, 1, -1, 0.5, -3, 1234.5, -123456.7, 1e9, -1e20)


def uniform(rng, lo, hi):
    return lambda n: rng.uniform(lo, hi, n)


def both(n):
    return [n.outputs["Color"], n.outputs["Fac"]]


def wave(rng, arg):
    n = 24
    c = {
        "v": points(rng, n, 5, *FAR),
        "scale": pick(rng, n, uniform(rng, -5, 5), 0, 1, 5),
        "dist": pick(rng, n, uniform(rng, -5, 5), 0),
        "detail": pick(rng, n, uniform(rng, 0, 6), -0.5, 0, 2, 15, 16.5),
        "dscale": pick(rng, n, uniform(rng, -3, 3), 0, 1),
        "rough": pick(rng, n, uniform(rng, 0, 1), 0, 1, 2),
        "phase": pick(rng, n, uniform(rng, -20, 20), 0),
    }
    return c


def build_wave(b, arg):
    kind, direction, profile = arg
    return both(b.node(
        "ShaderNodeTexWave",
        {"wave_type": kind, "%s_direction" % kind.lower(): direction, "wave_profile": profile},
        {"Vector": "v", "Scale": "scale", "Distortion": "dist", "Detail": "detail", "Detail Scale": "dscale",
         "Detail Roughness": "rough", "Phase Offset": "phase"},
    ))


combos = []
for i, (kind, last) in enumerate((("BANDS", "DIAGONAL"), ("RINGS", "SPHERICAL"))):
    for j, d in enumerate(("X", "Y", "Z", last)):
        for k, p in enumerate(("SIN", "SAW", "TRI")):
            combos.append(((i, j, k), (kind, d, p)))
table("wave", 3, combos, wave, build_wave)


def magic(rng, arg):
    n = 64
    return {
        "v": points(rng, n, 10, *FAR),
        "scale": pick(rng, n, uniform(rng, -5, 5), 0, 1, 5),
        "dist": pick(rng, n, uniform(rng, -3, 3), 0, 1, 1000),
    }


table("magic", 4, [((d,), d) for d in range(11)], magic, lambda b, d: both(
    b.node("ShaderNodeTexMagic", {"turbulence_depth": d}, {"Vector": "v", "Scale": "scale", "Distortion": "dist"})))


def brick(rng, arg):
    n = 40
    return {
        "v": points(rng, n, 10, *FAR),
        "c1": rng.uniform(0, 1, (n, 3)), "c2": rng.uniform(0, 1, (n, 3)), "c3": rng.uniform(0, 2, (n, 3)),
        "scale": pick(rng, n, uniform(rng, -5, 5), 0, 1, 5),
        "size": pick(rng, n, uniform(rng, 0, 0.125), 0, 0.02, -1, 1),
        "smooth": pick(rng, n, uniform(rng, 0, 1), 0, 0.1, 1, 3),
        "bias": pick(rng, n, uniform(rng, -1, 1), 0, 1, -1),
        "width": pick(rng, n, uniform(rng, 0.01, 2), 0.01, 0.5, 100),
        "height": pick(rng, n, uniform(rng, 0.01, 1), 0.01, 0.25, 100),
    }


def build_brick(b, arg):
    offset, every, squash, squash_every = arg
    return both(b.node(
        "ShaderNodeTexBrick",
        {"offset": offset, "offset_frequency": every, "squash": squash, "squash_frequency": squash_every},
        {"Vector": "v", "Color1": "c1", "Color2": "c2", "Mortar": "c3", "Scale": "scale", "Mortar Size": "size",
         "Mortar Smooth": "smooth", "Bias": "bias", "Brick Width": "width", "Row Height": "height"},
    ))


cases = [(0.5, 2, 1, 2), (0, 1, 1, 1), (0.25, 3, 0.5, 2), (1, 99, 2.5, 3), (0.75, 1, 99, 5)]
table("brick", 5, [(c, c) for c in cases], brick, build_brick)


def checker(rng, arg):
    n = 400
    return {
        "v": points(rng, n, 5, *FAR),
        "c1": rng.uniform(0, 1, (n, 3)), "c2": rng.uniform(0, 1, (n, 3)),
        "scale": pick(rng, n, uniform(rng, -5, 5), 0, 1, 5),
    }


table("checker", 6, [((), None)], checker, lambda b, arg: both(
    b.node("ShaderNodeTexChecker", {}, {"Vector": "v", "Color1": "c1", "Color2": "c2", "Scale": "scale"})))

GRADIENTS = ("LINEAR", "QUADRATIC", "EASING", "DIAGONAL", "RADIAL", "QUADRATIC_SPHERE", "SPHERICAL")


def gradient(rng, arg):
    v = points(rng, 80, 1, *FAR, 0.25)
    v[:4] = ((0, 0, 0), (0.6, 0.8, 0), (-1, 0, 0), (0, 0, 1))
    return {"v": v}


table("gradient", 7, [((i,), g) for i, g in enumerate(GRADIENTS)], gradient, lambda b, g: both(
    b.node("ShaderNodeTexGradient", {"gradient_type": g}, {"Vector": "v"})))
