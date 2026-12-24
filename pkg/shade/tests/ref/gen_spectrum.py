# SPDX-License-Identifier: GPL-3.0-or-later
"""The Blackbody and Wavelength nodes."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blender_ref import evaluate, np, save

rng = np.random.default_rng(3)
edges = [800, 965, 1167, 1449, 1902, 3315, 6365, 12000]
t = np.concatenate([[0, -100, 1, 1e9, 40000], edges, np.nextafter(np.float32(edges), 0), rng.uniform(700, 13000, 379)])
w = np.concatenate([[0, -50, 374.9, 375, 377.5, 380, 779.99, 780, 780.01, 785, 1e9, 1e-9, 555, 380.0001], np.arange(380, 785, 5), rng.uniform(370, 790, 305)])


def build(b):
    return [
        b.node("ShaderNodeBlackbody", None, {"Temperature": "t"}).outputs[0],
        b.node("ShaderNodeWavelength", None, {"Wavelength": "w"}).outputs[0],
    ]


save("spectrum", *evaluate({"t": t, "w": w}, build))
