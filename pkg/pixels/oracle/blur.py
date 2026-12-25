# SPDX-License-Identifier: GPL-3.0-or-later
"""Blur, and the shared blurring algorithms through the nodes that use them, for
pkg/pixels/comp/blur_tests.blood."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base
import comp
import pxf

c = comp.Cases()
inputs = {"photo": base.photo(26, 17), "wild": comp.noise(19, 14, 5, -1, 3), "wide": base.photo(61, 9),
          "sizes": comp.noise(22, 21, 6, -1, 5), "mask": np.float32(base.photo(34, 23) > 0.6)}
img = {}
for name, a in inputs.items():
    pxf.save("blur/in_" + name, a)
    img[name] = c.image(a)

TYPES = {"flat": "Flat", "tent": "Tent", "quadratic": "Quadratic", "cubic": "Cubic", "gaussian": "Gaussian",
         "catrom": "Catrom", "mitch": "Mitch", "fast": "Fast Gaussian"}


def blur(name, image, size, kind, extend=False, separable=True):
    values = {"Type": TYPES[kind], "Extend Bounds": extend, "Separable": separable}
    links = {}
    if image is not None:
        links["Image"] = img[image]
    else:
        values["Image"] = (0.2, 0.4, 3, 0.5)
    if isinstance(size, str):
        links["Size"] = img[size]
    else:
        values["Size"] = size
    c.want(name, c.node("CompositorNodeBlur", values, links).outputs[0])


for kind in TYPES:
    if kind != "fast":
        blur("separable_" + kind, "photo", (3.5, 5), kind)
        blur("round_" + kind, "wild", (4, 2.25), kind, separable=False)
        blur("variable_" + kind, "photo", "sizes", kind)
blur("separable_wide", "wide", (40, 2), "tent")
blur("separable_grow", "photo", (2.3, 4), "gaussian", extend=True)
blur("round_grow", "photo", (2.3, 4), "flat", extend=True, separable=False)
blur("variable_grow", "wild", "sizes", "cubic", extend=True)
blur("one_axis", "wild", (0, 6), "quadratic")
blur("round_one_axis", "wild", (6, 0), "quadratic", separable=False)
for name, image, size in (("small", "wild", (5, 3)), ("deriche", "photo", (30, 12)), ("deriche_uneven", "wide", (0, 20)),
                          ("van_vliet", "photo", (120, 20)), ("van_vliet_wide", "wide", (300, 100))):
    blur("fast_" + name, image, size, "fast")
blur("fast_deriche_grow", "photo", (10, 4), "fast", extend=True)
blur("fast_van_vliet_grow", "wild", (97, 1), "fast", extend=True)


def dilate(name, size, kind, **values):
    v = {"Size": size, "Type": kind}
    v.update({k.replace("_", " "): x for k, x in values.items()})
    c.want(name, c.node("CompositorNodeDilateErode", v, {"Mask": img["mask" if name.startswith("mask") else "wild"]}).outputs[0])


for size in (1, 5, 40, -1, -6):
    dilate("mask_distance_%d" % size, size, "Distance")
dilate("wild_distance", 3, "Distance")
for i, f in enumerate(("Smooth", "Sphere", "Root", "Inverse Square", "Sharp", "Linear")):
    dilate("mask_feather_" + f.lower().replace(" ", "_"), 5 if i % 2 else -4, "Feather", Falloff=f)
dilate("wild_feather", 11, "Feather")
dilate("mask_threshold", 2, "Threshold", Falloff_Size=9)
for size in (3, 40):
    c.want("inpaint_%d" % size, c.node("CompositorNodeInpaint", {"Size": size}, {"Image": img["photo"]}).outputs[0])
c.run("blur")
