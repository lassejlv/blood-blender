# SPDX-License-Identifier: GPL-3.0-or-later
"""Fixtures of pkg/pixels/aces: OpenColorIO 2.5.0's CPU processor, as Blender 5.3.1 bundles and runs it
(getDefaultCPUProcessor), on two charts for every ACES builtin, forward and inverse.

  ~/blender/blender --background --factory-startup --python-exit-code 1 --python pkg/pixels/oracle/aces.py

aces/scene.pxf    8192 ACES2065-1 colours, the input of the forward transforms
aces/display.pxf  8192 CIE XYZ D65 colours, the input of the inverse transforms
aces/hashes.txt   style <tab> FNV-1a of the forward output <tab> of the inverse output
aces/forward.pxf, aces/inverse.pxf   a row for each style, every 128th colour of its output

The hashes cover the bits of all four channels, with every NaN as 0x7fc00000. They hold for glibc 2.39 on
a processor with FMA, whose powf, sincosf, atan2f, logf and log10f OpenColorIO calls."""
import os
import sys

import numpy as np
import PyOpenColorIO as ocio

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pxf

W, H = 128, 64


def scene_chart():
    rng = np.random.default_rng(20)
    out = [[v] * 3 for v in (0.0, -0.0, 1.0, 0.18, -1.0, np.inf, -np.inf, np.nan, 65504.0, 1e-30, 1e-40, 1e30)]
    for special in (np.inf, -np.inf, np.nan, -0.0, 0.0, -1.0):
        for c in range(3):
            colour = [0.5, 0.25, 0.75]
            colour[c] = special
            out.append(colour)
    for e in np.linspace(-12, 12, 241):
        out.append([2.0 ** e] * 3)
    corners = [(1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 0), (0, 1, 1), (1, 0, 1)]
    for m in ("REC709", "P3", "REC2020", "AP1", "AP0"):
        for e in np.linspace(-12, 12, 25):
            for c in corners:
                out.append(2.0 ** e * (PRIMARIES[m] @ np.array(c, float)))
    n = W * H - len(out)
    wide = 2.0 ** rng.uniform(-12, 12, (n, 1)) * rng.uniform(0, 1, (n, 3))
    wide[: n // 6] = 2.0 ** rng.uniform(-12, 12, (n // 6, 3))
    wide[n // 6: n // 3] = 2.0 ** rng.uniform(-8, 6, (n // 6, 1)) * rng.uniform(-0.3, 1, (n // 6, 3))
    wide[n // 3: n // 2] = 2.0 ** rng.uniform(-4, 2, (n // 2 - n // 3, 1)) * (1 + rng.normal(0, 0.02, (n // 2 - n // 3, 3)))
    return with_alpha(np.vstack([np.array(out, float), wide]))


def display_chart():
    rng = np.random.default_rng(21)
    out = [[v] * 3 for v in (0.0, -0.0, 1.0, -1.0, np.inf, -np.inf, np.nan, 65504.0, 1e-30, 1e-40)]
    grid = np.linspace(0, 1, 11)
    for m, peak in (("REC709", 1.0), ("P3", 1.0), ("REC2020", 10.0)):
        for r in grid:
            for g in grid:
                for b in grid:
                    out.append(peak * (XYZ[m] @ np.array([r, g, b])))
    for e in np.linspace(-14, 6, 201):
        out.append(2.0 ** e * (XYZ["REC709"] @ np.ones(3)))
    n = W * H - len(out)
    rgb = 2.0 ** rng.uniform(-12, 5.5, (n, 1)) * rng.uniform(-0.1, 1, (n, 3))
    wide = rgb @ XYZ["REC2020"].T
    wide[: n // 8] = rng.uniform(-0.2, 1.5, (n // 8, 3))
    return with_alpha(np.vstack([np.array(out, float), wide]))


def with_alpha(rgb):
    a = np.resize(np.array([1.0, 0.5, 0.0, 0.25, 1.0, 2.0, -1.0]), (len(rgb), 1))
    return np.hstack([rgb, a]).astype(np.float32).reshape(H, W, 4)


def matrix(style, inverse=False):
    """The 3x3 matrix of a builtin that is only a matrix."""
    d = ocio.TRANSFORM_DIR_INVERSE if inverse else ocio.TRANSFORM_DIR_FORWARD
    p = CONFIG.getProcessor(ocio.BuiltinTransform(style, d)).getDefaultCPUProcessor()
    unit = np.eye(3, dtype=np.float32)
    p.applyRGB(unit)
    return unit.T.astype(float)


CONFIG = ocio.Config.CreateRaw()
TO_XYZ = matrix("UTILITY - ACES-AP0_to_CIE-XYZ-D65_BFD")
XYZ = {}
XYZ["REC709"] = np.array([[0.4123908, 0.3575843, 0.1804808], [0.2126390, 0.7151687, 0.0721923], [0.0193308, 0.1191948, 0.9505322]])
XYZ["P3"] = np.array([[0.4865709, 0.2656677, 0.1982173], [0.2289746, 0.6917385, 0.0792869], [0.0, 0.0451134, 1.0439444]])
XYZ["REC2020"] = np.array([[0.6369580, 0.1446169, 0.1688810], [0.2627002, 0.6779981, 0.0593017], [0.0, 0.0280727, 1.0609851]])
PRIMARIES = {k: np.linalg.inv(TO_XYZ) @ v for k, v in XYZ.items()}
PRIMARIES["AP1"] = matrix("ACEScg_to_ACES2065-1")
PRIMARIES["AP0"] = np.eye(3)


def styles():
    return [name for name, _ in ocio.BuiltinTransformRegistry().getBuiltins() if name.startswith("ACES-")]


def run(style, inverse, image):
    d = ocio.TRANSFORM_DIR_INVERSE if inverse else ocio.TRANSFORM_DIR_FORWARD
    p = CONFIG.getProcessor(ocio.BuiltinTransform(style, d)).getDefaultCPUProcessor()
    out = image.copy()
    p.apply(ocio.PackedImageDesc(out, image.shape[1], image.shape[0], 4))
    return out


def fnv(image):
    bits = np.where(np.isnan(image), np.uint32(0x7FC00000), image.view(np.uint32)).reshape(-1)
    h = 0xCBF29CE484222325
    for v in bits.tolist():
        h = ((h ^ v) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


def main():
    scene, display = scene_chart(), display_chart()
    pxf.save("aces/scene", scene)
    pxf.save("aces/display", display)
    lines, forward, inverse = [], [], []
    for s in styles():
        f, i = run(s, False, scene), run(s, True, display)
        lines.append(f"{s}\t{fnv(f):016x}\t{fnv(i):016x}\n")
        forward.append(f.reshape(-1, 4)[::128])
        inverse.append(i.reshape(-1, 4)[::128])
    pxf.save("aces/forward", np.array(forward))
    pxf.save("aces/inverse", np.array(inverse))
    with open(os.path.join(pxf.FIXTURES, "aces", "hashes.txt"), "w") as f:
        f.writelines(lines)


if __name__ == "__main__":
    main()
