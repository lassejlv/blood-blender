# SPDX-License-Identifier: GPL-3.0-or-later
"""fixtures/legacy_bevel.txt: 3D curve objects with every kind of bevel, twist, taper and bevel factor, as meshes."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from legacy_lib import *

w = Writer("legacy_bevel.txt")
r = random.Random(5)
rnd = lambda n, a, b: [round(r.uniform(a, b), 3) for _ in range(n)]


def three(ob, seed, n=5, cyclic=False, res=3, extra=None):
    """One spline of each type."""
    cu = ob.data
    pts = (lambda s: ring(s, n)) if cyclic else (lambda s: wave(s, n))
    more = extra or {}
    spline(cu, "POLY", pts(seed), cyclic, tilt=rnd(n, -2, 2), radius=rnd(n, 0.3, 2), material_index=0, **more)
    spline(cu, "BEZIER", pts(seed + 1), cyclic, res, tilt=rnd(n, -2, 2), radius=rnd(n, 0.3, 2), handles=random_handles(seed, n), **more)
    spline(cu, "NURBS", pts(seed + 2), cyclic, res, tilt=rnd(n, -2, 2), radius=rnd(n, 0.3, 2), order=r.choice([2, 3, 4]),
           w=rnd(n, 0.4, 2.5), use_smooth=False, **more)


for twist in ("Z_UP", "MINIMUM", "TANGENT"):
    for cyclic in (False, True):
        for smooth in (0.0, 1.4):
            ob = curve(twist_mode=twist, twist_smooth=smooth, extrude=0.1)
            three(ob, 10 + cyclic, cyclic=cyclic)
            write_object(w, f"twist_{twist}_{'cyclic' if cyclic else 'open'}_{smooth}".lower(), ob)

seed = 100
for mode in ("FULL", "BACK", "FRONT", "HALF"):
    for extrude in (0.0, 0.2):
        for bevres in (0, 3):
            for caps in (False, True):
                seed += 1
                ob = curve(fill_mode=mode, extrude=extrude, bevel_depth=0.1, bevel_resolution=bevres, use_fill_caps=caps)
                spline(ob.data, "POLY", wave(seed, 3), radius=rnd(3, 0.5, 2))
                write_object(w, f"bevel_{mode}_{extrude}_{bevres}_{'caps' if caps else 'open'}".lower(), ob)

for tilt in ("LINEAR", "CARDINAL", "BSPLINE", "EASE"):
    for rad in ("LINEAR", "CARDINAL", "BSPLINE", "EASE"):
        ob = curve(extrude=0.1)
        for cyclic in (False, True):
            seed += 1
            spline(ob.data, "BEZIER", ring(seed, 4) if cyclic else wave(seed, 4), cyclic, 4, tilt=rnd(4, -2, 2),
                   radius=rnd(4, 0.3, 2), tilt_interpolation=tilt, radius_interpolation=rad)
        write_object(w, f"interpolation_{tilt}_{rad}".lower(), ob)

for start in ("RESOLUTION", "SEGMENTS", "SPLINE"):
    for end in ("RESOLUTION", "SEGMENTS", "SPLINE"):
        for a, b in ((0.0, 0.6), (0.21, 0.93), (0.8, 0.3), (0.4, 1.0), (0.45, 0.47), (1.0, 0.7)):
            ob = curve(extrude=0.1, bevel_factor_mapping_start=start, bevel_factor_mapping_end=end,
                       bevel_factor_start=a, bevel_factor_end=b, use_fill_caps=True)
            seed += 1
            kind = ("POLY", "BEZIER", "NURBS")[seed % 3]
            spline(ob.data, kind, wave(seed, 4), res=3)
            write_object(w, f"factor_{start}_{end}_{a}_{b}".lower(), ob)
w.close()
