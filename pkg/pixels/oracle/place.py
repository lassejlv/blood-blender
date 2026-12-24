# SPDX-License-Identifier: GPL-3.0-or-later
"""Helpers for the scripts that place, bend and measure images: transform.py, inputs.py, warp.py,
distortion.py, tracking.py and output.py."""
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base
import comp
import pxf


def photo():
    return base.photo(24, 17)


def wild():
    return comp.noise(19, 13, 5, -1, 3)


def ramp(w, h, lo, hi):
    """A smooth grey image from `lo` to `hi`, one value a pixel."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    v = lo + (hi - lo) * (0.5 + 0.3 * np.sin(x / w * 5) + 0.2 * np.cos(y / h * 4))
    return np.repeat(v[..., None], 4, 2).astype(np.float32) * [1, 1, 1, 0] + [0, 0, 0, 1]


class Place(comp.Cases):
    def __init__(self):
        super().__init__()
        self.lists = {}

    def named(self, name):
        """An input image that is stored as the fixture in_NAME too."""
        a = {"photo": photo, "wild": wild, "factor": lambda: ramp(26, 18, 0.4, 1.9), "factor2": lambda: ramp(21, 15, -0.2, 1.4)}[name]()
        out = self.image(a)
        self.want("in_" + name, out)
        return out

    def onto(self, under, over):
        """`over` brought to the domain of `under`."""
        n = self.node("ShaderNodeMix", props={"data_type": "RGBA"})
        f, a, b = [next(s for s in n.inputs if s.name == name and s.type == t) for name, t in
                   (("Factor", "VALUE"), ("A", "RGBA"), ("B", "RGBA"))]
        f.default_value = 1
        self.tree.links.new(under, a)
        self.tree.links.new(over, b)
        return next(s for s in n.outputs if s.type == "RGBA")

    def value(self, name, output):
        """Records a single value as a pixel of the fixture `name`, one row for each call. It comes back
        through the implicit conversion to a colour."""
        blank = self.node("CompositorNodeBlankImage", {"Size": (1, 1)}, {"Color": output})
        rows = self.lists.setdefault(name, [])
        case = "value_%s_%03d" % (name, len(rows))
        rows.append(case)
        self.want(case, blank.outputs[0], "RGBA")

    def run(self, folder):
        found = super().run(folder, save=False)
        for name, rows in self.lists.items():
            pxf.save(os.path.join(folder, name), np.concatenate([found.pop(r) for r in rows]))
        for name, a in found.items():
            pxf.save(os.path.join(folder, name), a)
