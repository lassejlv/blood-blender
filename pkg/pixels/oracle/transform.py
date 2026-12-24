# SPDX-License-Identifier: GPL-3.0-or-later
"""Transform, Translate, Rotate, Scale, Flip and Crop, for pkg/pixels/comp/transform_tests.blood."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import place

c = place.Place()
c.scene.render.resolution_x, c.scene.render.resolution_y, c.scene.render.resolution_percentage = 48, 36, 75
photo, wild, factor, factor2 = [c.named(n) for n in ("photo", "wild", "factor", "factor2")]


def sampling(how="Bilinear", ex="Clip", ey="Clip"):
    return {"Interpolation": how, "Extension X": ex, "Extension Y": ey}


def node(kind, image, values, *how):
    return c.node("CompositorNode" + kind, {**values, **sampling(*how)}, {"Image": image}).outputs[0]


t = {"X": 4.3, "Y": -2.6, "Angle": math.radians(33), "Scale": 1.4}
c.want("transform", c.onto(wild, node("Transform", photo, t)))
c.want("transform_repeat", c.onto(wild, node("Transform", photo, {**t, "Scale": 0.4}, "Bicubic", "Repeat", "Extend")))
grey = c.node("CompositorNodeSeparateColor", links={"Image": photo}).outputs["Green"]
c.want("transform_float", node("Transform", grey, t, "Nearest"), "FLOAT")
c.want("translate", c.onto(wild, node("Translate", photo, {"X": 5.5, "Y": 3.25}, "Bilinear", "Repeat", "Repeat")))
c.want("rotate", node("Rotate", photo, {"Angle": math.radians(-50)}, "Bicubic", "Extend", "Clip"))
chain = node("Translate", photo, {"X": 6, "Y": 1})
chain = node("Rotate", chain, {"Angle": math.radians(20)})
c.want("chain", c.onto(wild, node("Scale", chain, {"X": 1.3, "Y": 0.7}, "Anisotropic")))

c.want("scale_relative", node("Scale", photo, {"X": 1.7, "Y": 0.6}))
c.want("scale_absolute", node("Scale", photo, {"Type": "Absolute", "X": 31, "Y": 20.5}, "Bicubic"))
c.want("scale_percent", node("Scale", photo, {"Type": "Scene Size"}))
for frame in ("Stretch", "Fit", "Crop"):
    c.want("scale_render_" + frame.lower(), node("Scale", photo, {"Type": "Render Size", "Frame Type": frame}))


def variable(x, y, *how):
    n = c.node("CompositorNodeScale", {"X": 1.2, "Y": 0.8, **sampling(*how)}, {"Image": photo})
    for name, s in (("X", x), ("Y", y)):
        if s:
            c.tree.links.new(s, n.inputs[name])
    return n.outputs[0]


for how in ("Nearest", "Bilinear", "Bicubic", "Anisotropic"):
    c.want("scale_variable_" + how.lower(), variable(factor, factor2, how))
c.want("scale_variable_x", variable(factor, None, "Bilinear", "Repeat", "Extend"))
c.want("scale_variable_y", variable(None, factor2, "Bicubic", "Extend", "Repeat"))
turned = node("Transform", factor, {**t, "Scale": 1})
c.want("scale_variable_turned", c.onto(wild, variable(turned, factor2)))

tilted = node("Transform", photo, t)
for name, x, y in (("x", True, False), ("y", False, True), ("xy", True, True), ("none", False, False)):
    c.want("flip_" + name, c.node("CompositorNodeFlip", {"Flip X": x, "Flip Y": y}, {"Image": wild}).outputs[0])
c.want("flip_tilted", c.onto(wild, c.node("CompositorNodeFlip", {"Flip X": True}, {"Image": tilted}).outputs[0]))


def crop(image, x, y, w, h, alpha=False):
    return c.node("CompositorNodeCrop", {"X": x, "Y": y, "Width": w, "Height": h, "Alpha Crop": alpha}, {"Image": image}).outputs[0]


for name, r in {"inside": (3, 2, 9, 7), "beyond": (12, 5, 40, 40), "outside": (100, 200, 5, 5), "all": (0, 0, 1920, 1080)}.items():
    c.want("crop_" + name, crop(photo, *r))
    c.want("crop_alpha_" + name, crop(photo, *r, True))
c.want("crop_tilted", c.onto(wild, crop(tilted, 6, 4, 13, 21)))
c.want("crop_alpha_tilted", c.onto(wild, crop(tilted, 6, 4, 13, 21, True)))
c.run("transform")
