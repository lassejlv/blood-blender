# SPDX-License-Identifier: GPL-3.0-or-later
"""~/blender/blender --background --python pkg/geom/tests/gen/boxpack.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fixture, f32, rng
from mathutils.geometry import box_pack_2d

w = Fixture("boxpack.txt", "mathutils.geometry.box_pack_2d")
r = rng(8)
for kind in range(5):
    for n in (1, 2, 3, 5, 8, 13, 40, 90, 200):
        size = [lambda: (f32(r.uniform(0.01, 1)), f32(r.uniform(0.01, 1))),
                lambda: (1.0, 1.0),
                lambda: (float(r.randrange(1, 4)), float(r.randrange(1, 4))),
                lambda: (f32(r.uniform(0.01, 3)), 0.25),
                lambda: (float(r.randrange(0, 3)), f32(r.randrange(0, 4) / 3))][kind]
        boxes = [[0.0, 0.0, *size()] for _ in range(n)]
        total = box_pack_2d(boxes)
        w.tag("pack")
        w.i(n)
        for b in boxes:
            w.f(*b)
        w.f(*total)
w.tag("end")
w.save()
