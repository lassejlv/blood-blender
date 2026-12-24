# SPDX-License-Identifier: GPL-3.0-or-later
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blender_ref import evaluate, np, save

rng = np.random.default_rng(1)
N = 256
v = rng.uniform(-50, 50, (N, 3))
w = rng.uniform(-50, 50, N)
v[0] = 0
w[0] = 0


def build(b):
    out = []
    for d in ("1D", "2D", "3D", "4D"):
        inputs = {"Vector": "v"} if d != "1D" else {}
        if d in ("1D", "4D"):
            inputs["W"] = "w"
        n = b.node("ShaderNodeTexWhiteNoise", {"noise_dimensions": d}, inputs)
        out += [n.outputs["Value"], n.outputs["Color"]]
    return out


save("white_noise", *evaluate({"v": v, "w": w}, build))
