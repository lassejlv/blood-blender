# SPDX-License-Identifier: GPL-3.0-or-later
"""Color Balance, Color Correction, Color Ramp and Blackbody, for pkg/pixels/comp/grading_tests.blood. Also the matrix
from ACES2065-1 to scene linear that comp/white_point.blood holds, from the config.ocio of Blender."""
import os
import sys

import bpy
import numpy as np
import PyOpenColorIO as ocio

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base
import comp
import pxf
from colours import Colours, colours

config = ocio.Config.CreateFromFile(os.path.join(bpy.utils.resource_path("LOCAL"), "datafiles/colormanagement/config.ocio"))
cpu = config.getProcessor("aces_interchange", "scene_linear").getDefaultCPUProcessor()
pxf.save("comp/aces_to_scene", np.array([cpu.applyRGB([float(i == j) for j in range(3)]) for i in range(3)], np.float32))

c = Colours()
a, b = c.image(colours(1)), c.image(colours(2))
x, y, z = c.split(b)[:3]
ax, ay, az = c.split(a)[:3]


def calc(v, times, plus=0.0):
    return c.make("ShaderNodeMath", {"operation": "MULTIPLY_ADD"}, Value=v, Value_001=times, Value_002=plus)


def kelvin(v, times, plus=0.0):
    """Never negative: Blender then reads the entry before the first of its table, and gives NaN."""
    return c.make("ShaderNodeMath", {"operation": "MAXIMUM"}, Value=calc(v, times, plus), Value_001=500)


# A colour that is typed into a socket cannot be negative; Python clamps it.
KIND = "CompositorNodeColorBalance"
LGG, CDL, WHITE = "Lift/Gamma/Gain", "Offset/Power/Slope (ASC-CDL)", "White Point"
SET = {LGG: dict(Base_Lift=0.1, Color_Lift=(0.9, 1.1, 1, 1), Base_Gamma=1.3, Color_Gamma=(1, 0.7, 1.2, 1), Base_Gain=0.9, Color_Gain=(1.2, 1, 0.8, 1)),
       CDL: dict(Base_Offset=0.05, Color_Offset=(0.02, 0, 0.1, 1), Base_Power=0.8, Color_Power=(1, 1.4, 0.9, 1), Base_Slope=1.1, Color_Slope=(0.7, 1, 1.3, 1)),
       WHITE: dict(Input_Temperature=3200, Input_Tint=-20, Output_Temperature=7400, Output_Tint=35)}
IMAGES = {LGG: dict(Base_Lift=x, Color_Lift=b, Base_Gamma=y, Color_Gamma=a, Base_Gain=z, Color_Gain=b),
          CDL: dict(Base_Offset=x, Color_Offset=b, Base_Power=y, Color_Power=a, Base_Slope=z, Color_Slope=b),
          WHITE: dict(Input_Temperature=kelvin(x, 9000, 1800), Input_Tint=calc(y, 100, -50), Output_Temperature=kelvin(z, 60000), Output_Tint=ay)}
for name, t in (("LGG", LGG), ("CDL", CDL), ("WHITE", WHITE)):
    c.want_in("balance", name + " default", c.make(KIND, Image=a, Type=t))
    c.want_in("balance", name + " set", c.make(KIND, Image=a, Type=t, **SET[t]))
    c.want_in("balance", name + " factor", c.make(KIND, Image=a, Type=t, Fac=x, **SET[t]))
    c.want_in("balance", name + " images", c.make(KIND, Image=a, Type=t, Fac=0.6, **IMAGES[t]))
    first = dict(list(SET[t].items())[1:])
    c.want_in("balance", name + " one image", c.make(KIND, Image=a, Type=t, **first, **dict(list(IMAGES[t].items())[:1])))
c.want_in("balance", "LGG zero", c.make(KIND, Image=a, Type=LGG, Base_Gamma=0, Base_Gain=2))
c.want_in("balance", "CDL zero", c.make(KIND, Image=a, Type=CDL, Base_Power=0))
for temperature, tint in ((1800, 0), (1000, 150), (2222.2, -150), (4000, 10), (10000, 10), (100000, 0), (1e9, 40)):
    c.want_in("balance", "WHITE %g %g" % (temperature, tint), c.make(KIND, Image=a, Type=WHITE, Input_Temperature=temperature, Input_Tint=tint))

KIND = "CompositorNodeColorCorrection"
PARTS = ("Master", "Highlights", "Midtones", "Shadows")
NAMES = ("Saturation", "Contrast", "Gamma", "Gain", "Offset")
VALUES = {"Master": (1.2, 0.9, 1.1, 0.95, 0.02), "Highlights": (0.5, 1.4, 0.8, 1.3, -0.1), "Midtones": (1.6, 1.1, 1.4, 0.8, 0.05),
          "Shadows": (0.2, 0.6, 2.0, 1.7, 0.1)}
every = {"%s_%s" % (p, n): v for p in PARTS for n, v in zip(NAMES, VALUES[p])}
c.want_in("correction", "default", c.make(KIND, Image=a))
c.want_in("correction", "all", c.make(KIND, Image=a, **every))
c.want_in("correction", "mask", c.make(KIND, Image=a, Mask=x, **every))
c.want_in("correction", "range", c.make(KIND, Image=a, Midtones_Start=0.45, Midtones_End=0.5, **every))
c.want_in("correction", "range images", c.make(KIND, Image=a, Midtones_Start=x, Midtones_End=y, **every))
for i, ch in enumerate(("Red", "Green", "Blue")):
    c.want_in("correction", "no " + ch, c.make(KIND, Image=a, **{"Apply_On_" + ch: False}, **every))
c.want_in("correction", "channel images", c.make(KIND, Image=a, Apply_On_Red=x, Apply_On_Green=b, Apply_On_Blue=z, **every))
c.want_in("correction", "gamma zero", c.make(KIND, Image=a, Master_Gamma=0))
sources = [x, y, z, ax, ay, az]
pictures = {"%s_%s" % (p, n): sources[(i * 5 + j) % 6] for i, p in enumerate(PARTS) for j, n in enumerate(NAMES)}
c.want_in("correction", "images", c.make(KIND, Image=a, **pictures))

KIND = "ShaderNodeValToRGB"
STOPS = {"two": [(0, (0, 0, 0, 1)), (1, (1, 1, 1, 1))], "close": [(0.3, (1, 0.2, 0.1, 0.2)), (0.6, (0.1, 0.4, 0.9, 0.9))],
         "one": [(0.4, (0.3, 0.6, 0.9, 0.5))],
         "many": [(0.05, (0.9, 0.1, 0.3, 1)), (0.25, (0.8, 0.05, 0.1, 0.4)), (0.25, (0.1, 0.8, 0.2, 0.7)), (0.5, (0.3, 0.3, 0.3, 0)),
                  (0.8, (2, 0.5, 0.1, 1)), (1, (0.2, 0.1, 0.7, 0.6))]}


def band(output, stops, **props):
    r = output.node.color_ramp
    while len(r.elements) > 1:
        r.elements.remove(r.elements[-1])
    r.elements[0].position, r.elements[0].color = stops[0]
    for p, col in stops[1:]:
        r.elements.new(p).color = col
    assert [round(e.position, 4) for e in r.elements] == [p for p, _ in stops], [e.position for e in r.elements]
    assert [tuple(round(v, 4) for v in e.color) for e in r.elements] == [col for _, col in stops]
    for k, v in props.items():
        setattr(r, k, v)
    return output


for name, stops in STOPS.items():
    for how in ("LINEAR", "EASE", "CONSTANT", "CARDINAL", "B_SPLINE"):
        c.want_in("ramp", "%s %s" % (name, how), band(c.make(KIND, Fac=x), stops, interpolation=how))
    for mode in ("HSV", "HSL"):
        for way in ("NEAR", "FAR", "CW", "CCW"):
            c.want_in("ramp", "%s %s %s" % (name, mode, way), band(c.make(KIND, Fac=x), stops, color_mode=mode, hue_interpolation=way))
c.want_in("ramp_alpha", "many", band(c.make(KIND, out=1, Fac=x), STOPS["many"]))
c.want_in("ramp_alpha", "many HSV", band(c.make(KIND, out=1, Fac=a), STOPS["many"], color_mode="HSV"))
c.want_in("ramp", "BLACKBODY low", c.make("ShaderNodeBlackbody", Temperature=calc(x, 2500, 500)))
c.want_in("ramp", "BLACKBODY high", c.make("ShaderNodeBlackbody", Temperature=calc(y, 13000)))

photo, noise, wild = c.image(base.photo(48, 32)), c.image(comp.noise(40, 30, 1)), c.image(comp.noise(45, 31, 2, -1, 3))
KIND = "CompositorNodeColorBalance"
c.want("comp/balance_sizes", c.make(KIND, Image=photo, Type=LGG, Color_Gain=c.turned(noise, 0.4, 5, 3), Base_Lift=wild))
c.want("comp/balance_unread", c.make(KIND, Image=(0.2, 0.4, 0.6, 1), Type=CDL, Base_Gamma=noise, Base_Power=wild))
c.want("comp/correction_sizes", c.make("CompositorNodeColorCorrection", Image=c.turned(photo, 0.2), Mask=wild, Shadows_Gain=noise, Master_Contrast=1.4))
c.want("comp/correction_no_image", c.make("CompositorNodeColorCorrection", Image=(0.2, 0.4, 0.6, 1), Shadows_Gain=noise, Mask=wild))
c.want("comp/ramp_turned", band(c.make("ShaderNodeValToRGB", Fac=c.turned(noise, 1.1, 2, 2)), STOPS["many"]))
c.save()
