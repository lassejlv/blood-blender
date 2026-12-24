# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender 5.3.1 node_composite_{filter,tone_map,displace,lens_distortion}.cc.
Run ~/blender/blender --background --factory-startup --python pkg/pixels/oracle/effects.py
"""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import place


c = place.Place()
photo, wild = c.named("photo"), c.named("wild")
factor = c.named("factor2")


def effect(name, kind, image, values, links=None):
    n = c.node("CompositorNode" + kind, values, {"Image": image, **(links or {})})
    c.want(name, n.outputs[0])


for kind in ("Soften", "Box Sharpen", "Diamond Sharpen", "Laplace", "Sobel", "Prewitt", "Kirsch", "Shadow"):
    effect(kind.lower().replace(" ", "_"), "Filter", wild, {"Type": kind, "Factor": 0.73})
for kind in ("Shadow", "Kirsch"):
    effect("factor_" + kind.lower(), "Filter", photo, {"Type": kind}, {"Factor": factor})

flat = c.image(np.full((3, 4, 4), 0.25))
c.want("in_flat", flat)
effect("automatic", "Tonemap", photo, {})
effect("flat", "Tonemap", flat, {})
effect("adapt", "Tonemap", photo, {"Intensity": -0.62, "Contrast": 0.64,
                                  "Light Adaptation": 0.91, "Chromatic Adaptation": 0.47})
effect("local", "Tonemap", photo, {"Intensity": 1.7, "Light Adaptation": 1, "Chromatic Adaptation": 1})
effect("simple", "Tonemap", photo, {"Type": "Rh Simple"})
effect("gamma", "Tonemap", photo, {"Type": "Rh Simple", "Key": 0.74, "Balance": 1.6, "Gamma": 2.2})
effect("linear", "Tonemap", wild, {"Type": "Rh Simple", "Gamma": 0, "Key": 0.03, "Balance": 3})
effect("black", "Tonemap", photo, {"Type": "Rh Simple", "Key": 0, "Balance": 0})

y, x = np.mgrid[0:13, 0:19]
field = c.image(np.stack((4 * np.cos(y * 0.7), 3 * np.sin(x * 0.4), 0 * x, 0 * x + 1), axis=-1))
c.want("in_field", field)
for how in ("Nearest", "Bilinear", "Bicubic", "Anisotropic"):
    effect(how.lower(), "Displace", wild, {"Interpolation": how}, {"Displacement": field})
for how in ("Bilinear", "Anisotropic"):
    effect("mixed_" + how.lower(), "Displace", photo,
           {"Interpolation": how, "Extension X": "Repeat", "Extension Y": "Extend"}, {"Displacement": field})
effect("translated", "Displace", photo, {"Displacement": (2.7, -4.2), "Interpolation": "Bicubic",
                                        "Extension X": "Extend", "Extension Y": "Repeat"})

for name, values in [
    ("radial", {"Distortion": 0.59}),
    ("fit", {"Distortion": 0.55, "Dispersion": 0.3, "Fit": True}),
    ("pincushion", {"Distortion": -0.91, "Dispersion": 1}),
    ("jitter", {"Distortion": -0.16, "Dispersion": 1, "Jitter": True}),
    ("jitter_only", {"Jitter": True}),
    ("horizontal", {"Type": "Horizontal", "Dispersion": 0.62}),
    ("horizontal_zero", {"Type": "Horizontal", "Distortion": 0.5}),
    ("identity", {}),
]:
    effect(name, "Lensdist", photo, values)

for kind in ("Filter", "Tonemap", "Displace", "Lensdist"):
    n = c.node("CompositorNode" + kind, {"Image": (1.5, 0.32, 0.7, 0.4)})
    c.value("single", n.outputs[0])
c.run("effects")
