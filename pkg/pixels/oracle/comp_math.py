# SPDX-License-Identifier: GPL-3.0-or-later
"""Math, for pkg/pixels/comp/math_tests.blood."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base
import comp
import pxf
import sheet

c = sheet.Sheets()
a = sheet.values(32, 12, 11)
pxf.save("comp/values_32x12", a)
img = c.image(a)
x, y, z = c.split(img)[:3]


def math(op, links, values=None, clamp=False):
    n = c.node("ShaderNodeMath", values, props={"operation": op, "use_clamp": clamp})
    for i, s in enumerate(links):
        if s is not None:
            c.tree.links.new(s, n.inputs[i])
    return n.outputs[0]


ops = [e.identifier for e in c.node("ShaderNodeMath").bl_rna.properties["operation"].enum_items]
for op in ops:
    c.want_in("math", op, math(op, (x, y, z)))
for op in ("ADD", "SUBTRACT", "LOGARITHM", "SINE"):
    c.want_in("math", op + " clamp", math(op, (x, y, z), clamp=True))
for e in (0, 1, 2, 3, 4, -1, 0.5, 2.2):
    c.want_in("math", "POWER to %g" % e, math("POWER", (x,), {1: e}))
for e in (0, 1, 0.25, 3):
    c.want_in("math", "DIVIDE by %g" % e, math("DIVIDE", (x,), {1: e}))
c.want_in("math", "DIVIDE 0 by", math("DIVIDE", (None, y), {0: 0}))
c.want_in("math", "ADD second only", math("ADD", (None, y), {0: 1.5}))
c.want_in("math", "WRAP third only", math("WRAP", (None, None, z), {0: 5.25, 1: 3}))
c.want_in("math", "ADD color", math("ADD", (img, y)))

photo = c.image(base.photo(48, 32))
noise = c.image(comp.noise(40, 30, 1))
wild = c.image(comp.noise(45, 31, 2, -1, 3))
c.want("comp/math_photo_noise", math("MULTIPLY", (photo, noise)))
c.want("comp/math_single_wild", math("MULTIPLY", (None, wild), {0: 2.5}))
c.want("comp/math_wild_photo", math("SUBTRACT", (wild, photo)))
found = c.save()
for name in ("math_photo_noise", "math_single_wild", "math_wild_photo"):
    pxf.save("comp/" + name, found["comp/" + name][..., :1])
