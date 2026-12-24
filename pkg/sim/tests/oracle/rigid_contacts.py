# SPDX-License-Identifier: GPL-3.0-or-later
"""One body on a floor, once for each pair of shapes: drops, slides, spins and rolls."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rigid_scene import *

fix = Fix()
FLOOR = dict(kind="PASSIVE", shape="BOX", loc=(0, 0, -0.5))
TILT = (0.3, 0.5, 0.2)

s = Scene("fall", 48)
s.body(box(0.5, 0.5, 0.5), loc=(0, 0, 9), rot=TILT, shape="BOX")
s.run(fix)

SHAPED = {
    "box": (box(0.5, 0.4, 0.3), "BOX"),
    "sphere": (ico(0.5, 2), "SPHERE"),
    "capsule": (box(0.3, 0.3, 0.8), "CAPSULE"),
    "cylinder": (box(0.5, 0.5, 0.3), "CYLINDER"),
    "cone": (cone(0.5, 0.0, 1.0), "CONE"),
    "hull": (ico(0.5, 1), "CONVEX_HULL"),
}
for name, (geometry, shape) in SHAPED.items():
    s = Scene(name + "_on_box", 60)
    s.body(box(6, 6, 0.5), **FLOOR)
    s.body(geometry, loc=(0.1, 0.2, 1.5), rot=TILT, shape=shape)
    s.run(fix)

fix.save("tests/data/rigid_contacts.fix")
