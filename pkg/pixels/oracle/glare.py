# SPDX-License-Identifier: GPL-3.0-or-later
"""The Glare and Convolve nodes, for pkg/pixels/comp/glare_tests.blood, which has the same cases."""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base
import comp
import pxf

c = comp.Cases()
small = comp.noise(9, 7, 3)
wide = comp.noise(60, 20, 4)
pxf.save("glare/kernel_9x7", small)
pxf.save("glare/kernel_60x20", wide)
images = {"photo": c.image(base.photo(48, 32)), "noise": c.image(comp.noise(40, 30, 1)),
          "wild": c.image(comp.noise(45, 31, 2, -1, 3)), "small": c.image(small), "wide": c.image(wide)}


def glare(name, image, kind, quality="Medium", outputs=("Image",), kernel=None, **values):
    sockets = {k.replace("_", " "): v for k, v in values.items()}
    n = c.node("CompositorNodeGlare", {"Type": kind, "Quality": quality}, {"Image": images[image]})
    for s in n.inputs:
        if s.identifier in sockets:
            s.default_value = sockets.pop(s.identifier)
        if kernel and s.identifier == kernel[1] + " Kernel":
            c.tree.links.new(images[kernel[0]], s)
    assert not sockets, sockets
    for o in outputs:
        c.want(name if o == "Image" else "%s_%s" % (name, o.lower()), n.outputs[o])


ALL = ("Image", "Glare", "Highlights")
for kind in ("Bloom", "Ghosts", "Streaks", "Fog Glow", "Simple Star", "Sun Beams"):
    k = kind.lower().replace(" ", "_")
    for quality in ("High", "Medium", "Low"):
        glare("%s_%s" % (k, quality.lower()), "photo", kind, quality, ALL if quality == "Medium" else ("Glare",))
    glare(k + "_wild", "wild", kind, "Medium", ("Image", "Glare"), Highlights_Threshold=0.4, Highlights_Smoothness=0.6,
          Clamp_Highlights=True, Maximum_Highlights=1.5, Strength=0.7, Saturation=0.4, Tint=(0.9, 0.5, 1.4, 1))

glare("highlights_hard", "wild", "Bloom", "High", ("Highlights",), Highlights_Threshold=0.0, Highlights_Smoothness=0.0)
glare("bloom_size_0", "photo", "Bloom", "High", ("Glare",), Size=0.0)
glare("bloom_size_1", "photo", "Bloom", "High", ("Glare",), Size=1.0)
glare("fog_glow_size_0", "photo", "Fog Glow", "High", ("Glare",), Size=0.0)
glare("fog_glow_size_1", "photo", "Fog Glow", "High", ("Glare",), Size=1.0)
glare("star_axis", "photo", "Simple Star", "High", ("Glare",), Diagonal_Star=False, Iterations=5, Fade=0.8)
glare("star_axis_odd", "wild", "Simple Star", "High", ("Glare",), Diagonal_Star=False, Iterations=2, Fade=1.0)
glare("star_diagonal_odd", "wild", "Simple Star", "High", ("Glare",), Iterations=5, Fade=0.75)
glare("streaks_7", "photo", "Streaks", "High", ("Glare",), Streaks=7, Streaks_Angle=math.radians(33), Iterations=5, Fade=0.95,
      Color_Modulation=0.8)
glare("streaks_1", "photo", "Streaks", "High", ("Glare",), Streaks=1, Iterations=2, Fade=0.75, Color_Modulation=0.0)
glare("ghosts_5", "photo", "Ghosts", "High", ("Glare",), Iterations=5, Color_Modulation=1.0)
glare("ghosts_2", "photo", "Ghosts", "High", ("Glare",), Iterations=2, Color_Modulation=0.0)
glare("sun_corner", "photo", "Sun Beams", "High", ("Glare",), Size=1.0, Sun_Position=(0.9, 0.1))
glare("sun_jitter", "photo", "Sun Beams", "High", ("Glare",), Sun_Position=(0.2, 0.7), Jitter=0.4)
glare("sun_jitter_1", "photo", "Sun Beams", "High", ("Glare",), Jitter=1.0)
glare("sun_size_0", "photo", "Sun Beams", "High", ("Glare",), Size=0.0)
for quality in ("High", "Medium", "Low"):
    glare("kernel_float_" + quality.lower(), "photo", "Kernel", quality, ("Glare",), ("small", "Float"))
    glare("kernel_color_" + quality.lower(), "photo", "Kernel", quality, ("Glare",), ("wide", "Color"), Kernel_Data_Type="Color")
glare("kernel_single", "photo", "Kernel", "High", ("Glare",))


def convolve(name, image, kernel, kind, normalize, turned=False):
    k = images[kernel]
    if turned:
        k = c.node("CompositorNodeTransform", {"X": 5, "Angle": math.radians(40), "Scale": 1.5}, {"Image": k}).outputs[0]
    n = c.node("CompositorNodeConvolve", {"Kernel Data Type": kind, "Normalize Kernel": normalize}, {"Image": images[image]})
    c.tree.links.new(k, next(s for s in n.inputs if s.identifier == kind + " Kernel"))
    c.want(name, n.outputs[0])


for kind in ("Float", "Color"):
    for normalize in (True, False):
        convolve("convolve_%s_%s" % (kind.lower(), "unit" if normalize else "raw"), "photo", "small", kind, normalize)
    convolve("convolve_%s_wide" % kind.lower(), "wild", "wide", kind, True)
    convolve("convolve_%s_turned" % kind.lower(), "noise", "small", kind, True, True)
c.run("glare")
