# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender 5.3.1 CPU: node_composite_{dilate_erode,mask_to_sdf,double_edge_mask,inpaint}.cc.

~/blender/blender -b --factory-startup --python pkg/pixels/oracle/masks.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comp
import matte
import pxf

c = matte.Cases()


def mask(name, a):
    a = np.float32(a)
    pxf.save("masks/in_" + name, a)
    return c.node("CompositorNodeSeparateColor", links={0: c.image(np.repeat(a[..., None], 4, axis=2))}).outputs[0]


y, x = np.mgrid[:13, :19]
inside = (x - 9)**2 + (y - 5)**2 <= 49
outer = mask("outer", inside)
inner = mask("inner", ((x - 7)**2 + (y - 5)**2 < 5) | ((x - 16)**2 + (y - 9)**2 < 3))
rough = mask("rough", comp.noise(19, 13, 521, -0.25, 1.25)[..., 0])
full = mask("full", np.ones((4, 5)))

for name, src in (("outer", outer), ("full", full), ("rough", rough)):
    sdf = c.node("CompositorNodeMaskToSDF", links={0: src})
    c.want("sdf_" + name, sdf.outputs[0])
    c.want("nearest_" + name, sdf.outputs[1], "RGBA")

for edges in (0, 1):
    for only in (0, 1):
        n = c.node("CompositorNodeDoubleEdgeMask", {"Image Edges": edges, "Only Inside Outer": only},
                   {"Outer Mask": outer, "Inner Mask": inner})
        c.want(f"double_{edges}_{only}", n.outputs[0])

for kind, size, falloff in (("Steps", 2, 0), ("Steps", -3, 0), ("Steps", 41, 0), ("Steps", 0, 0),
                            ("Threshold", 0, 0), ("Threshold", -1, 2.5), ("Threshold", 2, 3.25)):
    n = c.node("CompositorNodeDilateErode", {"Type": kind, "Size": size, "Falloff Size": falloff},
               {"Mask": rough if kind == "Steps" else outer})
    c.want(f"{kind.lower()}_{size}", n.outputs[0])

image = comp.noise(19, 13, 86, -0.1, 1.5)
image[..., 3] = np.where(inside, 1, np.where((x + y) % 3 == 0, 0.35, 0))
image[4:7, 6:10, 3] = 0.7
image[0, :4, 3] = [0.998, 0.999, 1.01, 0]
image[..., :3] *= image[..., 3:]
pxf.save("masks/in_image", image)
source = c.image(image)
for size in [0, 1, 4, 16]:
    c.want(f"inpaint_{size}", c.node("CompositorNodeInpaint", {"Size": size}, {0: source}).outputs[0])

transparent = c.image(image[:4, :5] * np.float32([1, 1, 1, 0]))
c.want("in_transparent", transparent)
c.want("inpaint_transparent", c.node("CompositorNodeInpaint", {"Size": 3}, {0: transparent}).outputs[0])


def single(name, socket):
    c.want(name, c.node("CompositorNodeBlankImage", {"Size": (1, 1)}, {"Color": socket}).outputs[0])


sdf = c.node("CompositorNodeMaskToSDF", {0: True})
single("sdf_single", sdf.outputs[0])
single("nearest_single", sdf.outputs[1])
single("double_single", c.node("CompositorNodeDoubleEdgeMask", links={0: outer}).outputs[0])
single("threshold_single", c.node("CompositorNodeDilateErode", {0: 0.3, 1: 2, 2: "Threshold"}).outputs[0])
single("inpaint_single", c.node("CompositorNodeInpaint", {0: (0.12, 0.3, 0.4, 0.5), 1: 7}).outputs[0])
c.run("masks")
