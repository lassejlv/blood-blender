# SPDX-License-Identifier: GPL-3.0-or-later
"""Input images and helpers of the colour node oracles (comp_curves.py and the others)."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pxf
import sheet

W, H = 24, 10


def colours(seed, w=W, h=H):
    """Half of the pixels between 0 and 1, the rest greys, zeros, ones, equal channels, negative and bright ones."""
    r = np.random.default_rng(seed)
    a = r.uniform(0, 1, (h, w, 4))
    kind = r.integers(0, 16, (h, w))
    wild = r.uniform(-1.5, 4, (h, w, 4))
    a = np.where((kind == 0)[..., None] | (kind == 1)[..., None], wild, a)
    a[kind == 2, :3] = a[kind == 2, :1]
    a[kind == 3, 1] = a[kind == 3, 0]
    a[kind == 4, 2] = a[kind == 4, 1]
    a[kind == 5, 0] = a[kind == 5, 2]
    a[kind == 6, 3] = 0
    a[kind == 7, 3] = 1
    a[0, :8] = [(0, 0, 0, 0), (0, 0, 0, 1), (1, 1, 1, 1), (0.5, 0.5, 0.5, 0.5), (1, 0, 0, 1), (0, 1, 0, 1), (0, 0, 1, 1), (-1, -1, -1, 1)]
    return a.astype(np.float32)


class Colours(sheet.Sheets):
    """A sheet maker with nodes whose sockets go by identifier: `make(kind, Color_Lift=image, Fac=0.5)`."""

    def make(self, kind, props=None, out=0, **sockets):
        n = self.tree.nodes.new(kind)
        for k, v in (props or {}).items():
            setattr(n, k, v)
        ins = {s.identifier.replace(" ", "_"): s for s in n.inputs if s.enabled}
        for k, v in sockets.items():
            if hasattr(v, "links"):
                self.tree.links.new(v, ins[k])
            else:
                ins[k].default_value = v
        outs = [s for s in n.outputs if s.enabled]
        return outs[out] if isinstance(out, int) else next(s for s in outs if s.name == out)

    def turned(self, image, angle, x=0.0, y=0.0, scale=1.0):
        """The image rotated, moved and scaled by a Transform node, not yet realized."""
        return self.make("CompositorNodeTransform", Image=image, X=x, Y=y, Angle=angle, Scale=scale)

    def save(self):
        """The sheets, and a fixture of its own for every image outside of them."""
        found = super().save()
        for name, a in found.items():
            if name not in self.channels:
                pxf.save(name, a)
        return found
