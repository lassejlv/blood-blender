# SPDX-License-Identifier: GPL-3.0-or-later
"""Bilateral Blur, Directional Blur, Despeckle, Pixelate, Normalize and Levels, for
pkg/pixels/comp/soften_tests.blood. Most inputs are those of blur.py."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base
import comp
import pxf

c = comp.Cases()
far = comp.noise(23, 11, 4, -40, 90)
far[3, 4] = 1e10
far[5, 6] = -20000
far[0, 0] = 10000
pxf.save("soften/in_far", far)
inputs = {"photo": base.photo(26, 17), "wild": comp.noise(19, 14, 5, -1, 3), "sizes": comp.noise(22, 21, 6, -1, 5), "far": far,
          "small": base.photo(3, 2)}
img = {name: c.image(a) for name, a in inputs.items()}


def filled(name, kind, output=0, **sockets):
    values, links = {}, {}
    for k, v in sockets.items():
        (links if v in img else values)[k.replace("_", " ")] = img[v] if v in img else v
    n = c.node(kind, values, links)
    if name:
        c.want(name, n.outputs[output])
    return n


filled("bilateral", "CompositorNodeBilateralblur", Image="photo", Determinator="photo", Size=4, Threshold=0.12)
filled("bilateral_other", "CompositorNodeBilateralblur", Image="wild", Determinator="sizes", Size=3, Threshold=1.4)
filled("bilateral_one", "CompositorNodeBilateralblur", Image="wild", Size=3, Threshold=0.1)
filled("directional_move", "CompositorNodeDBlur", Image="photo", Samples=3, Translation_Amount=0.3, Translation_Direction=0.5)
filled("directional_turn", "CompositorNodeDBlur", Image="wild", Samples=4, Center=(0.2, 0.7), Rotation=0.6)
filled("directional_scale", "CompositorNodeDBlur", Image="photo", Samples=2, Center=(0.6, 0.4), Scale=1.5)
filled("directional_all", "CompositorNodeDBlur", Image="wild", Samples=29, Rotation=-2, Scale=0.3, Translation_Amount=-0.2,
       Translation_Direction=2)
filled("despeckle", "CompositorNodeDespeckle", Image="wild", Color_Threshold=0.4, Neighbor_Threshold=0.3)
filled("despeckle_factor", "CompositorNodeDespeckle", Image="photo", Fac="sizes", Color_Threshold=0.05, Neighbor_Threshold=0.5)
filled("pixelate_4", "CompositorNodePixelate", Color="wild", Size=4)
filled("pixelate_7", "CompositorNodePixelate", Color="photo", Size=7)
filled("normalize", "CompositorNodeNormalize", Value="photo")
filled("normalize_far", "CompositorNodeNormalize", Value="far")
# A single value is not written to a file, so the four of Levels travel as the channels of an image.
for channel in ("Combined", "Red", "Green", "Blue", "Luminance"):
    n = filled(None, "CompositorNodeLevels", Image="wild", Channel=channel)
    for name, outputs in (("mean", (0, 1)), ("range", (2, 3))):
        m = c.node("CompositorNodeCombineColor", {}, {0: img["small"], 1: n.outputs[outputs[0]], 2: n.outputs[outputs[1]]})
        c.want("levels_%s_%s" % (channel.lower(), name), m.outputs[0])
c.run("soften")
