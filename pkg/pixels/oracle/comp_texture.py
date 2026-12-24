# SPDX-License-Identifier: GPL-3.0-or-later
"""The nine texture nodes, for pkg/pixels/comp/texture_tests.blood.

The words of a case's name say all there is to know about it, and the test builds the same node from
them: NODE, its options, PLACE, NUMBERS, OUTPUT. PLACE is "frame" when nothing is linked to the vector,
"xyz" for the image place_0, "far" for 40000 times that. In one dimension W is the red channel of the place, and
of place_0 for "frame". NUMBERS names a row of the table below."""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comp
import place
import pxf
import sheet

W, H = 24, 8


class Both(sheet.Sheets, place.Place):
    run = comp.Cases.run


c = Both()
c.scene.render.resolution_x, c.scene.render.resolution_y = W, H
a, b = [c.image(sheet.values(W, H, s)) for s in (41, 42)]
pxf.save("comp/place_0_24x8", sheet.values(W, H, 41))
pxf.save("comp/place_1_24x8", sheet.values(W, H, 42))
x, y, z = c.split(a)[:3]
p, q, r = c.split(b)[:3]
far = c.node("ShaderNodeVectorMath", {"Scale": 40000}, {0: a}, {"operation": "SCALE"}).outputs[0]
far_x = c.split(far)[0]
PLACES = {"frame": None, "xyz": a, "far": far}
IMAGES = {"p": p, "q": q, "r": r, "x": x, "y": y}

# Sockets that are not in a row keep Blender's default. A letter is a channel of the second image.
NUMBERS = {
    "default": {},
    "checker": {"Scale": 1.3},
    "magic": {"Scale": 0.7, "Distortion": 2.5},
    "still": {"Distortion": 0},
    "noise": {"W": 1.25, "Scale": 1.7, "Detail": 3.4, "Roughness": 0.7, "Lacunarity": 2.3, "Offset": 0.4, "Gain": 1.6, "Distortion": 0.8},
    "even": {"W": -0.4, "Scale": 0.9, "Detail": 4, "Roughness": 0.4, "Lacunarity": 1.9, "Offset": -0.3, "Gain": 2.5},
    "images": {"W": "x", "Scale": "p", "Detail": "q", "Roughness": "r", "Lacunarity": "y", "Offset": "q", "Gain": "r", "Distortion": "p",
               "Detail Scale": "y", "Detail Roughness": "r", "Phase Offset": "x", "Smoothness": "q", "Exponent": "y", "Randomness": "p",
               "Frequency": "q", "Anisotropy": "r", "Orientation 2D": "x", "Orientation 3D": "b", "Mortar Size": "q", "Mortar Smooth": "r",
               "Bias": "p", "Brick Width": "x", "Row Height": "y"},
    "wave": {"Scale": 0.6, "Distortion": 3, "Detail": 2.6, "Detail Scale": 1.4, "Detail Roughness": 0.6, "Phase Offset": 0.7},
    "voronoi": {"W": 0.3, "Scale": 1.4},
    "layers": {"W": -1.2, "Scale": 0.8, "Detail": 2.4, "Roughness": 0.6, "Lacunarity": 1.8, "Smoothness": 0.3, "Exponent": 1.5, "Randomness": 0.7},
    "sharp": {"W": 0.6, "Scale": 1.1, "Detail": 2, "Smoothness": 0, "Exponent": 3},
    "flat": {"W": 0.6, "Scale": 0, "Detail": 1.5, "Roughness": 0, "Exponent": 3},
    "gabor": {"Scale": 1.2, "Frequency": 1.5, "Anisotropy": 0.35, "Orientation 2D": 0.4, "Orientation 3D": (0.3, -0.5, 0.8)},
    "brick": {"Scale": 1.1, "Mortar Size": 0.09, "Mortar Smooth": 0.6, "Bias": -0.2, "Brick Width": 0.8, "Row Height": 0.35},
    "hard": {"Scale": 1.6, "Mortar Size": 0.05, "Mortar Smooth": 0, "Bias": 0.4, "Brick Width": 0.7, "Row Height": 0.45},
}


def case(node, options, props, where, numbers, output):
    n = c.node(node, props=props)
    line = not next(s for s in n.inputs if s.name == "Vector").enabled
    for s in n.inputs:
        if not s.enabled:
            continue
        v = NUMBERS[numbers].get(s.identifier)
        if s.name == "Vector":
            if PLACES[where]:
                c.tree.links.new(PLACES[where], s)
        elif s.identifier == "W" and line:
            c.tree.links.new(far_x if where == "far" else x, s)
        elif s.identifier in ("Color1", "Color2") and where != "frame":
            c.tree.links.new(a if s.identifier == "Color1" else b, s)
        elif isinstance(v, str):
            c.tree.links.new(b if v == "b" else IMAGES[v], s)
        elif v is not None:
            s.default_value = v
    out = next(s for s in n.outputs if s.identifier == output)
    assert out.enabled, (node, props, output)
    kind = {"RGBA": "color", "VECTOR": "vector"}.get(out.type, "value")
    name = [node.replace("ShaderNodeTex", "").lower()] + [str(o) for o in options] + [where, numbers, output]
    c.want_in("texture_" + kind, " ".join(name), out)


def both(*args):
    for output in ("Color", "Fac"):
        case(*args, output)


for where, numbers in (("frame", "default"), ("xyz", "checker"), ("xyz", "images"), ("far", "checker")):
    both("ShaderNodeTexChecker", (), {}, where, numbers)
for t in ("LINEAR", "QUADRATIC", "EASING", "DIAGONAL", "SPHERICAL", "QUADRATIC_SPHERE", "RADIAL"):
    case("ShaderNodeTexGradient", (t,), {"gradient_type": t}, "frame", "default", "Color")
    case("ShaderNodeTexGradient", (t,), {"gradient_type": t}, "xyz", "default", "Fac")
for depth in range(11):
    p_ = {"turbulence_depth": depth}
    case("ShaderNodeTexMagic", (depth,), p_, "frame", "default", "Color")
    case("ShaderNodeTexMagic", (depth,), p_, "xyz", "magic", "Fac")
case("ShaderNodeTexMagic", (3,), {"turbulence_depth": 3}, "xyz", "still", "Color")
case("ShaderNodeTexMagic", (10,), {"turbulence_depth": 10}, "xyz", "images", "Color")
for d in range(1, 5):
    p_ = {"noise_dimensions": "%dD" % d}
    for output in ("Color", "Value"):
        case("ShaderNodeTexWhiteNoise", (d,), p_, "xyz", "noise", output)
        case("ShaderNodeTexWhiteNoise", (d,), p_, "frame", "images", output)
for o, of, s, sf in ((0.5, 2, 1, 2), (0.3, 3, 1.7, 2), (0.8, 1, 0.6, 5)):
    p_ = {"offset": o, "offset_frequency": of, "squash": s, "squash_frequency": sf}
    for where, numbers in (("frame", "default"), ("xyz", "brick"), ("xyz", "hard"), ("xyz", "images")):
        both("ShaderNodeTexBrick", (o, of, s, sf), p_, where, numbers)
for profile in ("SIN", "SAW", "TRI"):
    for t, directions in (("BANDS", ("X", "Y", "Z", "DIAGONAL")), ("RINGS", ("X", "Y", "Z", "SPHERICAL"))):
        for d in directions:
            p_ = {"wave_type": t, "wave_profile": profile, "%s_direction" % t.lower(): d}
            case("ShaderNodeTexWave", (t, d, profile), p_, "frame", "default", "Color" if d == "X" else "Fac")
            case("ShaderNodeTexWave", (t, d, profile), p_, "xyz", "wave", "Fac")
    case("ShaderNodeTexWave", ("BANDS", "DIAGONAL", profile), {"wave_profile": profile, "bands_direction": "DIAGONAL"}, "xyz", "images", "Fac")
for t in ("MULTIFRACTAL", "RIDGED_MULTIFRACTAL", "HYBRID_MULTIFRACTAL", "FBM", "HETERO_TERRAIN"):
    for d in range(1, 5):
        for norm in (True, False) if t == "FBM" else (True,):
            p_ = {"noise_dimensions": "%dD" % d, "noise_type": t, "normalize": norm}
            o = (t, d, int(norm))
            case("ShaderNodeTexNoise", o, p_, "xyz", "noise", "Color")
            case("ShaderNodeTexNoise", o, p_, "frame", "even", "Fac")
            case("ShaderNodeTexNoise", o, p_, "far", "noise", "Fac")
            case("ShaderNodeTexNoise", o, p_, "xyz", "images", "Fac")
case("ShaderNodeTexNoise", ("FBM", 2, 1), {}, "frame", "default", "Color")
FEATURES = ("F1", "F2", "SMOOTH_F1")
METRICS = ("EUCLIDEAN", "MANHATTAN", "CHEBYCHEV", "MINKOWSKI")
for f in FEATURES:
    for d in range(1, 5):
        for m in METRICS if d > 1 else METRICS[:1]:
            p_ = {"voronoi_dimensions": "%dD" % d, "feature": f, "distance": m}
            more = (["Position"] if d != 1 else []) + (["W"] if d in (1, 4) else [])
            case("ShaderNodeTexVoronoi", (f, d, m, 0), p_, "xyz", "voronoi", "Distance")
            for i, output in enumerate(["Distance", "Color"] + more):
                p_["normalize"] = i % 2 == 0
                if m in ("EUCLIDEAN", "MINKOWSKI") or i == 0:
                    case("ShaderNodeTexVoronoi", (f, d, m, int(p_["normalize"])), p_, "xyz", "layers", output)
        p_ = {"voronoi_dimensions": "%dD" % d, "feature": f, "distance": "MINKOWSKI", "normalize": True}
        for numbers in ("sharp", "flat", "images"):
            case("ShaderNodeTexVoronoi", (f, d, "MINKOWSKI", 1), p_, "xyz", numbers, "Distance")
        case("ShaderNodeTexVoronoi", (f, d, "MINKOWSKI", 1), p_, "xyz", "flat", "W" if d == 1 else "Position")
for d in range(1, 5):
    for norm in (False, True):
        p_ = {"voronoi_dimensions": "%dD" % d, "feature": "DISTANCE_TO_EDGE", "normalize": norm}
        for numbers in ("voronoi", "layers", "images"):
            case("ShaderNodeTexVoronoi", ("DISTANCE_TO_EDGE", d, "EUCLIDEAN", int(norm)), p_, "xyz", numbers, "Distance")
    for numbers in ("voronoi", "layers", "images"):
        case("ShaderNodeTexVoronoi", ("N_SPHERE_RADIUS", d, "EUCLIDEAN", 0), {"voronoi_dimensions": "%dD" % d, "feature": "N_SPHERE_RADIUS"},
             "xyz", numbers, "Radius")
case("ShaderNodeTexVoronoi", ("F1", 2, "EUCLIDEAN", 0), {}, "frame", "default", "Color")
case("ShaderNodeTexVoronoi", ("F1", 3, "EUCLIDEAN", 0), {"voronoi_dimensions": "3D"}, "far", "voronoi", "Distance")
for t in ("2D", "3D"):
    for where, numbers in (("frame", "default"), ("xyz", "gabor"), ("xyz", "images")):
        for output in ("Value", "Phase", "Intensity"):
            case("ShaderNodeTexGabor", (t,), {"gabor_type": t}, where, numbers, output)

# Domains: the frame when nothing is linked to the vector, else the image that is.
photo, wild, factor = [c.named(n) for n in ("photo", "wild", "factor")]
tilted = c.node("CompositorNodeTransform", {"X": 4.5, "Y": -2.6, "Angle": math.radians(33), "Scale": 1.4}, {"Image": photo}).outputs[0]
domains = {
    "frame": c.node("ShaderNodeTexNoise", links={"Scale": photo}).outputs["Color"],
    "tilted": c.node("ShaderNodeTexChecker", links={"Vector": tilted, "Color1": wild}).outputs["Color"],
    "scale": c.node("ShaderNodeTexVoronoi", {"W": 0.4}, {"Scale": factor}, {"voronoi_dimensions": "1D"}).outputs["Color"],
}
one = c.node("ShaderNodeCombineXYZ", {"X": 0.3, "Y": 1.7, "Z": -0.4}).outputs[0]
for node in ("Checker", "Gradient", "Brick", "Magic", "WhiteNoise", "Wave", "Noise", "Voronoi", "Gabor"):
    c.value("texture_one", c.node("ShaderNodeTex" + node, links={"Vector": one}).outputs[0])
c.value("texture_one", c.node("ShaderNodeTexNoise", {"W": 0.7}, props={"noise_dimensions": "1D"}).outputs[0])
for name, out in domains.items():
    c.want("texture_" + name, out, "RGBA")
found = c.save()
for name in ("texture_" + n for n in domains):
    pxf.save("comp_integer/" + name, found[name])
pxf.save("comp_integer/texture_one", np.concatenate([found[r] for r in c.lists["texture_one"]]))
