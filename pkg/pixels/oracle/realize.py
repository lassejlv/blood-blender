# SPDX-License-Identifier: GPL-3.0-or-later
"""Transforms, sampling and conversions between kinds, for pkg/pixels/comp/realize_tests.blood.

Mix with a factor of 1 gives its second input, brought to the domain of the first."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base
import comp

c = comp.Cases()
scene = c.image(base.photo(48, 32))
noise = c.image(comp.noise(40, 30, 1))
odd = c.image(comp.noise(45, 31, 2, -1, 3))


def onto(under, over):
    n = c.node("ShaderNodeMix", props={"data_type": "RGBA"})
    f, a, b = [next(s for s in n.inputs if s.name == name and s.type == t) for name, t in
               (("Factor", "VALUE"), ("A", "RGBA"), ("B", "RGBA"))]
    f.default_value = 1
    c.tree.links.new(under, a)
    c.tree.links.new(over, b)
    return next(s for s in n.outputs if s.type == "RGBA")


def moved(image, x, y, angle, scale, how, ex="Clip", ey="Clip"):
    return c.node("CompositorNodeTransform", {"X": x, "Y": y, "Angle": math.radians(angle), "Scale": scale,
                  "Interpolation": how, "Extension X": ex, "Extension Y": ey}, {"Image": image}).outputs[0]


TRANSFORMS = {"move": (7.25, -4.5, 0, 1), "turn": (3, 2, 30, 1), "grow": (0, 0, 0, 1.7), "shrink": (1.5, 0, 0, 0.3),
              "all": (-6, 5, -75, 0.6)}
for name, t in TRANSFORMS.items():
    for how in ("Nearest", "Bilinear", "Bicubic", "Anisotropic"):
        out = moved(scene, *t, how)
        c.want("%s_%s_onto" % (name, how.lower()), onto(noise, out))
        c.want("%s_%s_alone" % (name, how.lower()), out)
for ex in ("Extend", "Repeat", "Clip"):
    for ey in ("Extend", "Repeat"):
        for how in ("Bilinear", "Bicubic", "Anisotropic"):
            c.want("wrap_%s_%s_%s" % (ex.lower(), ey.lower(), how.lower()),
                   onto(scene, moved(noise, 3, 2, 20, 0.45, how, ex, ey)))
c.want("odd_onto", onto(scene, odd))
c.want("odd_nearest", onto(scene, moved(odd, 0, 0, 0, 1, "Nearest")))
c.run("realize")
