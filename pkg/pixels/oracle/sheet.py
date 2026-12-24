# SPDX-License-Identifier: GPL-3.0-or-later
"""Many small cases in one fixture: fixtures/comp/NAME.pxf holds the images on top of each other, the
first at the bottom, and NAME.txt their names in the same order. Read by comp/sheet_tests.blood."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comp
import pxf


def values(w, h, seed):
    """Four channels between -4 and 4 with many zeros, whole numbers, halves and equal neighbours."""
    r = np.random.default_rng(seed)
    a = r.uniform(-4, 4, (h, w, 4))
    kind = r.integers(0, 8, (h, w, 4))
    a = np.where(kind == 0, np.round(a), a)
    a = np.where(kind == 1, np.round(a * 2) / 2, a)
    a = np.where(kind == 2, 0, a)
    a = np.where(kind == 3, a * 0.1, a)
    same = r.integers(0, 10, (h, w)) == 0
    a[same, 1] = a[same, 0]
    return a.astype(np.float32)


class Sheets(comp.Cases):
    def __init__(self):
        super().__init__()
        self.sheets = {}
        self.channels = {}

    def want_in(self, sheet, name, output, kind=None):
        """The next case of a sheet. All cases of a sheet have the same width and channels."""
        names = self.sheets.setdefault(sheet, [])
        assert name not in names, name
        names.append(name)
        self.want("%s/%s" % (sheet, name), output, kind)
        self.channels["%s/%s" % (sheet, name)] = {"RGBA": 4, "VECTOR": 3}.get(kind or output.type, 1)

    def split(self, image):
        """The channels x, y and z of an image, exactly, as three Float sockets."""
        return self.node("ShaderNodeSeparateXYZ", links={"Vector": image}).outputs

    def save(self):
        """Runs Blender and writes the sheets. Returns every image, also those outside a sheet."""
        found = self.run("", save=False)
        for name, n in self.channels.items():
            found[name] = found[name][..., :n]
        total = 0
        for sheet, names in self.sheets.items():
            a = np.concatenate([found["%s/%s" % (sheet, n)] for n in names])
            pxf.save("comp/" + sheet, a)
            path = os.path.join(pxf.FIXTURES, "comp", sheet)
            with open(path + ".txt", "w") as f:
                f.write("\n".join(names) + "\n")
            size = os.path.getsize(path + ".pxf")
            total += size
            print("SHEET", sheet, len(names), a.shape, size)
        print("TOTAL", total)
        return found
