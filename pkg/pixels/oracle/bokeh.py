# SPDX-License-Identifier: GPL-3.0-or-later
"""Bokeh Image, for pkg/pixels/comp/bokeh_tests.blood. The node gives 512x512 pixels: every seventh is kept."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comp
import pxf

c = comp.Cases()
SHAPES = {"plain": (5, 0, 0, 0, 0), "turned": (3, 0.7, 0.2, 0, 0.3), "ring": (8, -2, 0.5, 0.4, -0.6), "round": (24, 1, 1, 0.9, 1)}
for name, v in SHAPES.items():
    n = c.node("CompositorNodeBokehImage", dict(zip(("Flaps", "Angle", "Roundness", "Catadioptric Size", "Color Shift"), v)))
    c.want(name, n.outputs[0])
for name, a in c.run("bokeh", save=False).items():
    pxf.save("bokeh/image_" + name, a[3::7, 2::7])
