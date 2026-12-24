# SPDX-License-Identifier: GPL-3.0-or-later
"""RGB Curves (both nodes), Vector Curves, Float Curve, Hue Correct and Time Curve, for
pkg/pixels/comp/curve_nodes_tests.blood."""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base
import comp
import pxf
from colours import Colours, colours

c = Colours()
a, b = colours(1), colours(2)
pxf.save("comp/colours_a", a)
pxf.save("comp/colours_b", b)
a, b = c.image(a), c.image(b)
x, y, z = c.split(b)[:3]

R, G, B, ALL = 0, 1, 2, 3
BENT = {R: [(0.25, 0.6, "AUTO")], G: [(0.3, 0.1, "VECTOR"), (0.7, 0.9, "VECTOR")], B: [(0.5, 0.8, "AUTO_CLAMPED"), (0.6, 0.2, "AUTO")],
        ALL: [(0.4, 0.55, "AUTO")]}
COMBINED = {ALL: [(0.2, 0.05, "AUTO"), (0.75, 0.9, "AUTO")]}


def bend(output, curves, extend="EXTRAPOLATED", clip=True, tone="STANDARD", black=None, white=None):
    n = output.node
    m = n.curve if n.bl_idname == "CompositorNodeTime" else n.mapping
    m.extend, m.use_clip, m.tone = extend, clip, tone
    for i, points in curves.items():
        for px, py, h in points:
            m.curves[i].points.new(px, py).handle_type = h
    if black:
        m.black_level, m.white_level = black, white
    m.update()
    return output


KIND = "CompositorNodeCurveRGB"
for tone in ("STANDARD", "FILMLIKE"):
    for extend in ("EXTRAPOLATED", "HORIZONTAL"):
        c.want_in("curves", "RGB %s %s" % (tone, extend), bend(c.make(KIND, Image=a), BENT, extend, tone=tone))
    c.want_in("curves", "RGB %s combined" % tone, bend(c.make(KIND, Image=a), COMBINED, tone=tone))
    c.want_in("curves", "RGB %s levels" % tone,
              bend(c.make(KIND, Image=a, Black_Level=(0.1, 0.2, 0.01, 1), White_Level=(0.8, 1.5, 0.05, 1), Fac=0.7), BENT, tone=tone))
    c.want_in("curves", "RGB %s images" % tone, bend(c.make(KIND, Image=a, Fac=x, Black_Level=b, White_Level=a), BENT, tone=tone))
c.want_in("curves", "RGB same levels", bend(c.make(KIND, Image=a, Black_Level=(0.5, 0.5, 0.5, 1), White_Level=(0.5, 0.4, 0.5, 1)), BENT))
c.want_in("curves", "RGB nothing", c.make(KIND, Image=a))
KIND = "ShaderNodeRGBCurve"
c.want_in("curves", "SHADER", bend(c.make(KIND, Color=a), BENT, black=(0.2, 0.2, 0.2), white=(0.6, 0.7, 0.8), tone="FILMLIKE"))
c.want_in("curves", "SHADER horizontal", bend(c.make(KIND, Color=a, Fac=0.3), BENT, "HORIZONTAL"))
c.want_in("curves", "SHADER factor", bend(c.make(KIND, Color=a, Fac=x), BENT))


def hues(output, curves, **k):
    for i, values in curves.items():
        points = output.node.mapping.curves[i].points
        for p, v in values.items():
            points[p].location = (points[p].location[0], v)
    return bend(output, {}, **k)


KIND = "CompositorNodeHueCorrect"
TURN = {0: {1: 0.8, 4: 0.1, 7: 0.65}, 1: {0: 0.9, 3: 0.2, 6: 0.0}, 2: {2: 1.0, 5: 0.1}}
c.want_in("curves", "HUE default", c.make(KIND, Image=a))
c.want_in("curves", "HUE turned", hues(c.make(KIND, Image=a), TURN))
c.want_in("curves", "HUE no clip", hues(c.make(KIND, Image=a, Fac=0.6), TURN, clip=False))
c.want_in("curves", "HUE factor", hues(c.make(KIND, Image=a, Fac=x), TURN))

KIND = "ShaderNodeVectorCurve"
BOW = {0: [(0.2, 0.7, "AUTO")], 1: [(-0.4, 0.3, "VECTOR"), (0.1, -0.6, "AUTO")], 2: [(0, 0.5, "AUTO_CLAMPED"), (0.5, 0.2, "AUTO")]}
c.want_in("curves_vector", "VECTOR", bend(c.make(KIND, Vector=a), BOW))
c.want_in("curves_vector", "VECTOR horizontal", bend(c.make(KIND, Vector=a, Fac=0.4), BOW, "HORIZONTAL"))
c.want_in("curves_vector", "VECTOR factor", bend(c.make(KIND, Vector=a, Fac=x), BOW))

KIND = "ShaderNodeFloatCurve"
HILL = {0: [(0.3, 0.8, "AUTO"), (0.6, 0.1, "AUTO")]}
c.want_in("curves_value", "FLOAT", bend(c.make(KIND, Value=y), HILL))
c.want_in("curves_value", "FLOAT no clip", bend(c.make(KIND, Value=y, Factor=0.4), HILL, clip=False))
c.want_in("curves_value", "FLOAT horizontal", bend(c.make(KIND, Value=y, Factor=x), HILL, "HORIZONTAL", clip=False))
c.want_in("curves_value", "FLOAT of a color", bend(c.make(KIND, Value=a), HILL))

photo, noise, wild = c.image(base.photo(48, 32)), c.image(comp.noise(40, 30, 1)), c.image(comp.noise(45, 31, 2, -1, 3))
c.want("comp/curves_rgb_factor_only", bend(c.make("CompositorNodeCurveRGB", Image=(0.2, 0.5, 0.9, 0.5), Fac=noise), BENT))
c.want("comp/curves_rgb_turned", bend(c.make("CompositorNodeCurveRGB", Image=c.turned(photo, 0.3, 3.5, -2), Fac=wild, White_Level=noise), BENT))
c.want("comp/curves_shader_domain", bend(c.make("ShaderNodeRGBCurve", Color=photo, Fac=c.turned(noise, 0.5)), BENT))
c.want("comp/curves_shader_factor_only", bend(c.make("ShaderNodeRGBCurve", Color=(0.2, 0.5, 0.9, 0.5), Fac=wild), BENT))

scene = bpy.context.scene
FRAMES = [-5, 0, 1, 2, 5, 9, 10, 11, 20]
c.save()
times = []
for frame in FRAMES:
    scene.frame_set(frame)
    t = Colours()
    i = t.image(comp.noise(1, 1))
    cases = [(clip, start, end) for clip in (True, False) for start, end in ((1, 10), (5, 5), (10, 1))]
    for clip, start, end in cases:
        n = t.make("CompositorNodeTime", Start_Frame=start, End_Frame=end)
        bend(n, {0: [(0.3, 1.0, "AUTO"), (0.7, 0.1, "VECTOR")]}, clip=clip)
        # The product with an image of one pixel carries the value through a file.
        zero = t.make("ShaderNodeMath", {"operation": "MULTIPLY"}, Value=i, Value_001=0.0)
        t.want("%d %d %d" % (clip, start, end), t.make("ShaderNodeMath", Value=zero, Value_001=n))
    found = t.run("", save=False)
    times += [(*k, frame, found["%d %d %d" % k][0, 0, 0]) for k in cases]
pxf.save("comp/curves_time", times)
print("TIMES", times)
