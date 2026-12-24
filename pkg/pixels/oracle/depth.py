# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender 5.3.1 CPU: node_composite_depth_combine.cc and node_composite_id_mask.cc.

~/blender/blender -b --factory-startup --python pkg/pixels/oracle/depth.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matte
import pxf

c = matte.Cases()


def scalar(name, pixels):
    pxf.save("depth/in_" + name, pixels)
    rgba = np.repeat(pixels[..., None], 4, axis=2)
    return c.node("CompositorNodeSeparateColor", links={0: c.image(rgba)}).outputs[0]


def single(name, socket):
    c.want(name, c.node("CompositorNodeBlankImage", {"Size": (1, 1)}, {"Color": socket}).outputs[0])


y, x = np.mgrid[:13, :19]
values = np.where(x > y * 1.35, 2, 0).astype(np.float32)
values[3:7, 13:16] = 1
values[-1, :8] = [-0.5, -0.49, 0.5, 1.49, 1.5, 2.49, 2.5, 3]
ids = scalar("ids", values)
for index in (0, 2):
    for aa in (0, 1):
        mask = c.node("CompositorNodeIDMask", {"Index": index, "Anti-Alias": aa}, {0: ids})
        c.want(f"id_{index}_{aa}", mask.outputs[0])
single("id_single", c.node("CompositorNodeIDMask", {0: 0.5, 1: 1, 2: True}).outputs[0])

a = c.image(pxf.load("masks/in_image"))
b = c.image(pxf.load("keying/in_key"))
za = scalar("za", (x - 10)**2 + (y - 5)**2)
zb = scalar("zb", 35 - y + x)
for alpha in (0, 1):
    for aa in (0, 1):
        n = c.node("CompositorNodeZcombine", {"Use Alpha": alpha, "Anti-Alias": aa}, {0: a, 1: za, 2: b, 3: zb})
        for sock in n.outputs:
            c.want(f"combine_{alpha}_{aa}_{sock.name.lower()}", sock)

constants = {0: (0.3, 0.2, 0.1, 0.4), 1: 2, 2: (0.2, 0.5, 0.6, 0.7), 3: 4, 4: True}
for name, links in (("mixed", {1: za, 2: b}), ("single", {}), ("behind", {})):
    values = {**constants, 1: 5} if name == "behind" else constants
    node = c.node("CompositorNodeZcombine", values, links)
    for sock in node.outputs:
        (c.want if links else single)(name + "_" + sock.name.lower(), sock)
c.run("depth")
