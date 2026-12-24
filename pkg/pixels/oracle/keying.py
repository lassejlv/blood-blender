# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender 5.3.1 CPU, node_composite_keying.cc, all three outputs.

~/blender/blender -b --factory-startup --python pkg/pixels/oracle/keying.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comp
import matte
import pxf

c = matte.Cases()
plate = comp.noise(17, 12, 981, -0.2, 1.45)
plate[:6, :7] = [0.14, 0.57, 0.21, 0.85]
plate[6:, 10:] = [0.63, 0.02, 0.18, 0.74]
plate[8, 3] = [1.4, 1.2, 1.1, 1.2]
pxf.save("keying/in_plate", plate)
image = c.image(plate)
key = comp.noise(17, 12, 32)
key[:, :3] = [0.6, 0.6, 0.3, 1.0]
pxf.save("keying/in_key", key)
screen = c.image(key)
garbage = c.image(pxf.load("masks/in_image"))
core = c.node("CompositorNodeSeparateColor", links={0: screen}).outputs[1]


def case(name, values=None, links=None, single=False):
    node = c.node("CompositorNodeKeying", values, {**({} if single else {0: image}), **(links or {})})
    for out in node.outputs:
        socket = c.node("CompositorNodeBlankImage", {"Size": (1, 1)}, {"Color": out}).outputs[0] if single else out
        c.want(name + "_" + out.name.lower(), socket)


green = (0.08, 0.92, 0.15, 1.0)
case("default")
case("green", {1: green})
case("blue", {1: (0.2, 0.1, 0.85, 1), 2: 3, 3: 0.81, 4: 0.21, 5: 0.68, 6: 1, 7: 0.26, 14: 0.62, 15: 0.7})
case("red", {1: (1, 0, 0, 1), 3: 0, 4: 0.8, 5: 0.15, 6: 0, 8: 0.6, 9: 0.15, 14: 0})
case("linked", {3: 0.3, 4: 0.3, 5: 0.3, 6: 2, 7: 0, 14: 0.3, 15: 0.1}, {1: screen, 8: garbage, 9: core})
case("post", {1: green, 2: 4, 10: 3, 11: -1, 12: 3, 13: "Sphere"})
case("erode", {1: green, 10: 2, 11: 1, 12: -3, 13: "Inverse Square"})
case("single", {0: (0.1, 0.5, 0.2, 0.3), 1: green}, single=True)
c.run("keying")
