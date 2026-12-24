# SPDX-License-Identifier: GPL-3.0-or-later
"""Kuwahara and Vector Blur, for pkg/pixels/comp/paint_tests.blood. Most inputs are those of blur.py."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base
import comp
import pxf

c = comp.Cases()
# Two things that pass each other in front of a still ground, over more than one tile.
h, w = 37, 70
y, x = np.mgrid[0:h, 0:w]
speed = np.zeros((h, w, 4), np.float32)
depth = np.full((h, w, 4), 9, np.float32)
right = (x > 8) & (x < 30) & (y > 10) & (y < 28)
left = np.hypot(x - 48, y - 15) < 11
speed[right] = (14, 3, 16, 2)
depth[right] = 5
speed[left] = (-30, 41, -20, 50)
depth[left] = 5.004
speed += comp.noise(w, h, 3, -0.4, 0.4)
moving = base.photo(w, h)
inputs = {"speed": speed, "depth": depth, "moving": moving}
for name, a in inputs.items():
    pxf.save("paint/in_" + name, a)
inputs.update({"photo": base.photo(26, 17), "wild": comp.noise(19, 14, 5, -1, 3), "sizes": comp.noise(22, 21, 6, -1, 5)})
img = {name: c.image(a) for name, a in inputs.items()}


def filled(name, kind, **sockets):
    values, links = {}, {}
    for k, v in sockets.items():
        linked = isinstance(v, str) and v in img
        (links if linked else values)[k.replace("_", " ")] = img[v] if linked else v
    c.want(name, c.node(kind, values, links).outputs[0])


def kuwahara(name, **sockets):
    filled("kuwahara_" + name, "CompositorNodeKuwahara", **sockets)


kuwahara("classic", Image="photo", Size=3, Type="Classic")
kuwahara("classic_table", Image="photo", Size=7, Type="Classic")
kuwahara("classic_precise", Image="wild", Size=7, Type="Classic", High_Precision=True)
kuwahara("classic_variable", Image="wild", Size="sizes", Type="Classic")
kuwahara("classic_variable_precise", Image="wild", Size="sizes", Type="Classic", High_Precision=True)
kuwahara("anisotropic", Image="photo", Size=5)
kuwahara("anisotropic_wild", Image="wild", Size=3.4, Uniformity=0, Sharpness=0.4, Eccentricity=2)
kuwahara("anisotropic_round", Image="photo", Size=4, Uniformity=9, Sharpness=0, Eccentricity=0)
kuwahara("anisotropic_variable", Image="photo", Size="sizes", Uniformity=2, Sharpness=0.7, Eccentricity=1.3)


def vector(name, **sockets):
    filled("vector_" + name, "CompositorNodeVecBlur", **sockets)


vector("plain", Image="moving", Speed="speed", Z="depth")
vector("few", Image="moving", Speed="speed", Z="depth", Samples=5, Shutter=1.7)
vector("no_depth", Image="moving", Speed="speed", Samples=9)
vector("one_speed", Image="photo", Speed=(4, -3, 5, 1), Z="sizes", Samples=7, Shutter=1)
c.run("paint")
