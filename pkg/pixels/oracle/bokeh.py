# SPDX-License-Identifier: GPL-3.0-or-later
"""Bokeh Image, Bokeh Blur and Defocus, for pkg/pixels/comp/bokeh_tests.blood. Bokeh Image gives 512x512
pixels: every seventh is kept. The other inputs are those of blur.py."""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base
import comp
import pxf

c = comp.Cases()
SHAPES = {"plain": (5, 0, 0, 0, 0), "turned": (3, 0.7, 0.2, 0, 0.3), "ring": (8, -2, 0.5, 0.4, -0.6), "round": (24, 1, 1, 0.9, 1)}
shape = {}
for name, v in SHAPES.items():
    n = c.node("CompositorNodeBokehImage", dict(zip(("Flaps", "Angle", "Roundness", "Catadioptric Size", "Color Shift"), v)))
    shape[name] = n.outputs[0]
    c.want("image_" + name, n.outputs[0])
inputs = {"shape": comp.noise(9, 7, 8), "depth": comp.noise(29, 15, 9, 0.5, 30)}
for name, a in inputs.items():
    pxf.save("bokeh/in_" + name, a)
inputs.update({"photo": base.photo(26, 17), "wild": comp.noise(19, 14, 5, -1, 3), "sizes": comp.noise(22, 21, 6, -1, 5),
               "mask": (base.photo(34, 23) > 0.6).astype("f4")})
img = {name: c.image(a) for name, a in inputs.items()}
img.update(shape)


def filled(name, kind, **sockets):
    values, links = {}, {}
    for k, v in sockets.items():
        (links if isinstance(v, str) else values)[k.replace("_", " ")] = img[v] if isinstance(v, str) else v
    n = c.node(kind, values, links)
    c.want(name, n.outputs[0])
    return n


def bokeh(name, **sockets):
    filled("blur_" + name, "CompositorNodeBokehBlur", **sockets)


bokeh("constant", Image="photo", Bokeh="turned", Size=4.7)
bokeh("shape", Image="wild", Bokeh="shape", Size=3)
img["rotated"] = c.node("CompositorNodeRotate", {"Angle": 0.5}, {0: img["shape"]}).outputs[0]
bokeh("rotated", Image="photo", Bokeh="rotated", Size=4)
bokeh("flat", Image="wild", Size=2)
bokeh("masked", Image="photo", Bokeh="shape", Size=3, Mask="mask")
bokeh("grow", Image="photo", Bokeh="shape", Size=3, Mask="mask", Extend_Bounds=True)
bokeh("variable", Image="photo", Bokeh="ring", Size="sizes")
bokeh("variable_masked", Image="photo", Bokeh="shape", Size="sizes", Mask="mask")
bokeh("variable_flat", Image="wild", Size="sizes")
bokeh("variable_grow", Image="wild", Bokeh="shape", Size="sizes", Extend_Bounds=True)


def scene(**camera):
    s = bpy.data.scenes.new("other")
    if camera:
        data = bpy.data.cameras.new("camera")
        data.dof.focus_distance = camera.pop("distance")
        for k, v in camera.items():
            setattr(data, k, v)
        s.camera = bpy.data.objects.new("camera", data)
        s.collection.objects.link(s.camera)
    return s


def defocus(name, props, **sockets):
    n = filled("defocus_" + name, "CompositorNodeDefocus", **sockets)
    for k, v in props.items():
        setattr(n, k, v)


bare = scene()
wide = scene(distance=3, lens=35, sensor_width=30, sensor_height=20, sensor_fit="HORIZONTAL")
tall = scene(distance=6, lens=80, sensor_width=30, sensor_height=20, sensor_fit="VERTICAL")
auto = scene(distance=2, lens=50, sensor_width=32, sensor_height=20, sensor_fit="AUTO")
defocus("scale", {"use_zbuffer": False, "z_scale": 1.7, "blur_max": 5.5}, Image="photo", Z="sizes")
defocus("scale_square", {"use_zbuffer": False, "z_scale": 1, "blur_max": 6, "bokeh": "SQUARE", "angle": 0.4}, Image="wild", Z="sizes")
defocus("scale_one", {"use_zbuffer": False, "z_scale": 1.5, "blur_max": 8, "bokeh": "HEXAGON"}, Image="wild", Z=2.5)
defocus("depth_bare", {"use_zbuffer": True, "f_stop": 0.02, "blur_max": 16, "scene": bare}, Image="photo", Z="depth")
defocus("depth_wide", {"use_zbuffer": True, "f_stop": 0.01, "blur_max": 6, "scene": wide, "bokeh": "TRIANGLE"}, Image="photo", Z="depth")
defocus("depth_tall", {"use_zbuffer": True, "f_stop": 0.1, "blur_max": 9, "scene": tall, "bokeh": "OCTAGON", "angle": 1}, Image="wild", Z="depth")
defocus("depth_auto", {"use_zbuffer": True, "f_stop": 0.2, "blur_max": 9, "scene": auto}, Image="wild", Z="depth")
defocus("depth_one", {"use_zbuffer": True, "f_stop": 0.1, "blur_max": 9, "scene": auto}, Image="photo", Z=20)
for name, a in c.run("bokeh").items():
    if name.startswith("image_"):
        pxf.save("bokeh/" + name, a[3::7, 2::7])
