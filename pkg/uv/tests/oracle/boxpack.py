# SPDX-License-Identifier: GPL-3.0-or-later
"""Boxes packed by `BLI_box_pack_2d`, largest first, through `mathutils.geometry.box_pack_2d`."""
import os
import random
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from mathutils import geometry

import fix

rng = random.Random(11)


def boxes(i):
    k, n = i % 7, rng.choice([1, 2, 3, 5, 9, 20, 45, 90])
    if k == 0:
        return [(rng.uniform(0.01, 1), rng.uniform(0.01, 1)) for _ in range(n)]
    if k == 1:  # All the same: every comparison ties.
        return [(0.25, 0.25)] * n
    if k == 2:  # A few sizes, so that corners merge.
        return [(rng.choice([0.1, 0.2, 0.3]), rng.choice([0.1, 0.2])) for _ in range(n)]
    if k == 3:  # Very different sizes.
        return [(10 ** rng.uniform(-3, 0), 10 ** rng.uniform(-3, 0)) for _ in range(n)]
    if k == 4:  # Long and thin.
        return [(rng.uniform(0.5, 1), 0.02) if rng.random() < 0.5 else (0.02, rng.uniform(0.5, 1)) for _ in range(n)]
    if k == 5:  # Nearly the same, inside the distance at which corners merge.
        return [(0.3 + rng.uniform(-4e-6, 4e-6), 0.2 + rng.uniform(-4e-6, 4e-6)) for _ in range(n)]
    return [(0.0 if rng.random() < 0.1 else rng.random(), rng.random()) for _ in range(n)]


sizes, counts, places, totals = [], [], [], []
for i in range(int(os.environ.get("CASES", 140))):
    b = np.array(boxes(i), np.float32)
    lst = [[0.0, 0.0, float(w), float(h), j] for j, (w, h) in enumerate(b)]
    totals += geometry.box_pack_2d(lst)
    lst.sort(key=lambda r: r[4])
    sizes.append(b.ravel())
    counts.append(len(b))
    places += [c for r in lst for c in r[:2]]
fix.write("boxpack", {
    "sizes": np.concatenate(sizes),
    "counts": counts,
    "places": np.array(places, np.float32),
    "totals": np.array(totals, np.float32),
})
