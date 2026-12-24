# SPDX-License-Identifier: GPL-3.0-or-later
"""fixtures/legacy_delaunay.txt: 2D curves and caps filled with the Delaunay solver, by both rules."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from legacy_lib import *

w = Writer("legacy_delaunay.txt")
flat = lambda s, n, k=1.0, c=(0, 0), t=1, j=0.2: ring(s, n, k, True, j, c, t)
SHAPES = {
    "bowtie": lambda cu: spline(cu, "POLY", [(0, 0, 0), (2, 2, 0), (2, 0, 0), (0, 2, 0)], True),
    "pentagram": lambda cu: spline(cu, "POLY", [(round(math.cos(a * 2.5133), 3), round(math.sin(a * 2.5133), 3), 0) for a in range(5)], True),
    "star": lambda cu: spline(cu, "POLY", flat(4, 15, j=0.6), True),
    "ring": lambda cu: (spline(cu, "BEZIER", flat(7, 5, 2), True, 3), spline(cu, "BEZIER", flat(8, 4, 0.8), True, 3)),
    "same_way": lambda cu: [spline(cu, "POLY", flat(9 + i, 7, 3 - 0.8 * i), True) for i in range(3)],
    "other_way": lambda cu: [spline(cu, "POLY", flat(9 + i, 7, 3 - 0.8 * i, t=(-1) ** i), True) for i in range(3)],
    "overlap": lambda cu: [spline(cu, "POLY", flat(40 + i, 6, 1, (i * 0.8, 0.1 * i), (-1) ** (i // 2)), True) for i in range(3)],
    "materials": lambda cu: [spline(cu, "POLY", flat(30 + i, 4, 0.6, (i * 1.1, 0)), True, material_index=(5, 0, 2, 9, 5, 1, 17, 3, 0)[i]) for i in range(9)],
    "doubles": lambda cu: spline(cu, "POLY", [(0, 0, 0), (1, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 1, 0), (0, 0, 0)], True),
    "open": lambda cu: spline(cu, "POLY", wave(50, 4, True)),
}
for name, make in SHAPES.items():
    for rule in ("EVEN_ODD", "NONZERO"):
        for mode, extrude, depth in (("BOTH", 0, 0), ("BOTH", 0.1, 0), ("BACK", 0.1, 0.05), ("FRONT", 0, 0.05)):
            if mode == "BACK" and name not in ("overlap", "open") or name == "materials" and mode == "FRONT":
                continue
            ob = curve(dimensions="2D", fill_mode=mode, extrude=extrude, bevel_depth=depth, bevel_resolution=0, fill_solver="CDT", fill_rule=rule)
            make(ob.data)
            write_object(w, f"{name}_{rule}_{mode}_{extrude}_{depth}".lower(), ob)
for rule in ("EVEN_ODD", "NONZERO"):
    b = curve("b", dimensions="2D", fill_mode="NONE")
    SHAPES["pentagram"](b.data)
    b.scale = (0.3, 0.4, 1)
    ob = curve(bevel_mode="OBJECT", bevel_object=b, use_fill_caps=True, fill_solver="CDT", fill_rule=rule)
    spline(ob.data, "POLY", wave(3, 3))
    write_object(w, f"caps_{rule}".lower(), ob)
w.close()
