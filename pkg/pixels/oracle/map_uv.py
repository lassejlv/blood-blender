# SPDX-License-Identifier: GPL-3.0-or-later
"""Map UV, for pkg/pixels/comp/map_uv_tests.blood."""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import place


def bent(w, h):
    """Coordinates that turn, shrink and leave the image, with an alpha in the third channel."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    u, v = (x + 0.5) / w - 0.5, (y + 0.5) / h - 0.5
    s = 1.1 + 1.6 * np.hypot(u, v)
    a = np.ones((h, w, 4))
    a[..., 0] = 0.5 + s * (0.9 * u - 0.35 * v)
    a[..., 1] = 0.5 + s * (0.35 * u + 0.9 * v) + 0.05 * np.sin(20 * u)
    a[..., 2] = 0.3 + 0.7 * (x / w)
    return a.astype(np.float32)


c = place.Place()
photo, wild = c.named("photo"), c.named("wild")
uv = c.image(bent(25, 19))
c.want("in_uv", uv)
# A colour becomes a vector by dropping its alpha.


def node(image, map, how="Bilinear", ex="Clip", ey="Clip"):
    n = c.node("CompositorNodeMapUV", {"Interpolation": how, "Extension X": ex, "Extension Y": ey}, {"Image": image})
    if isinstance(map, tuple):
        n.inputs["UV"].default_value = map
    else:
        c.tree.links.new(map, n.inputs["UV"])
    return n.outputs[0]


for how in ("Nearest", "Bilinear", "Bicubic", "Anisotropic"):
    c.want("clip_" + how.lower(), node(photo, uv, how))
c.want("repeat_extend", node(photo, uv, "Bilinear", "Repeat", "Extend"))
c.want("extend_repeat", node(photo, uv, "Bicubic", "Extend", "Repeat"))
c.want("nearest_repeat", node(photo, uv, "Nearest", "Repeat", "Repeat"))
c.want("anisotropic_repeat", node(photo, uv, "Anisotropic", "Repeat", "Repeat"))
c.want("wild_anisotropic", node(wild, uv, "Anisotropic"))
moved = {"X": 4.5, "Y": -2.6, "Angle": math.radians(33), "Scale": 1.4}
tilted = c.node("CompositorNodeTransform", moved, {"Image": photo}).outputs[0]
c.want("image_tilted", node(tilted, uv))
c.want("map_tilted", c.onto(wild, node(photo, c.node("CompositorNodeTransform", moved, {"Image": uv}).outputs[0], "Anisotropic")))
for how in ("Nearest", "Bilinear", "Bicubic", "Anisotropic"):
    c.value("single", node(photo, (0.31, 0.62, 0.8), how))
c.value("single", node(photo, (0.98, 0.01, 0.5), "Bilinear", "Repeat", "Repeat"))
c.run("map_uv")
