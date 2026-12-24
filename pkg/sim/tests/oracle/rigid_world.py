# SPDX-License-Identifier: GPL-3.0-or-later
"""Many bodies: stacks, dominoes, piles, sleeping, and every setting of a body and of the world."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rigid_scene import *

fix = Fix()
TILT = (0.3, 0.5, 0.2)
FLOOR = dict(kind="PASSIVE", shape="BOX", loc=(0, 0, -0.5))

s = Scene("stack", 120)
s.body(box(6, 6, 0.5), **FLOOR)
for i in range(8):
    s.body(box(0.5, 0.5, 0.25), loc=(0.02 * (i % 3), 0.01 * i, 0.25 + 0.5 * i), shape="BOX", use_deactivation=True)
s.run(fix, keep=10)

s = Scene("dominoes", 150)
s.body(plane(8), kind="PASSIVE", shape="MESH")
for i in range(14):
    s.body(box(0.08, 0.3, 0.6), loc=(i * 0.5 - 3, 0, 0.6), rot=(0, 0.25 if i == 0 else 0, 0), shape="BOX")
s.run(fix, keep=10)

rng = random.Random(4)
s = Scene("pile", 120)
s.body(cone(3.0, 0.8, 1.5), kind="PASSIVE", shape="MESH", loc=(0, 0, -1), rot=(math.pi, 0, 0))
s.body(box(8, 8, 0.5), kind="PASSIVE", shape="BOX", loc=(0, 0, -2.5))
GEOMETRY = [(box(0.3, 0.25, 0.2), "BOX"), (ico(0.3, 1), "CONVEX_HULL"), (ico(0.3, 1), "SPHERE"),
            (box(0.2, 0.2, 0.4), "CAPSULE"), (cone(0.3, 0, 0.6), "CONE"), (box(0.3, 0.3, 0.15), "CYLINDER"),
            (box(0.3, 0.2, 0.3), "CONVEX_HULL")]
for i in range(42):
    geometry, shape = GEOMETRY[i % 7]
    s.body(geometry, loc=(rng.uniform(-1, 1), rng.uniform(-1, 1), 0.6 + 0.35 * i),
           rot=[rng.uniform(-3, 3) for _ in range(3)], shape=shape, mass=rng.uniform(0.5, 3))
s.run(fix, keep=20)

s = Scene("sleep", 110)
s.body(box(6, 6, 0.5), **FLOOR)
s.body(box(0.5, 0.5, 0.5), loc=(0, 0, 0.5), shape="BOX", use_deactivation=True)
s.body(box(0.5, 0.5, 0.5), loc=(0, 0, 1.6), shape="BOX", use_deactivation=True, use_start_deactivated=True)
s.body(box(0.5, 0.5, 0.5), loc=(3, 0, 1.6), shape="BOX", use_deactivation=True, use_start_deactivated=True)
s.body(ico(0.4, 1), loc=(-2, 0, 1.6), use_deactivation=True, deactivate_linear_velocity=0.1,
       deactivate_angular_velocity=0.1)
s.body(ico(0.3, 1), loc=(3, 0.1, 14), use_deactivation=True)
s.run(fix, keep=3)

s = Scene("materials", 60)
s.body(box(6, 6, 0.5), kind="PASSIVE", shape="BOX", rot=(0, 0.35, 0), friction=0.6, restitution=0.9)
for i, (friction, restitution, lin, ang) in enumerate(
        [(0, 0, 0, 0), (0.3, 0, 0, 0), (1, 0, 0, 0), (0.5, 0.8, 0, 0), (0.5, 1, 0.5, 0.5), (5, 0.3, 1, 1)]):
    s.body(box(0.3, 0.3, 0.3), loc=(-1, i - 2.5, 1.6), rot=(0, 0.35, 0), shape="BOX", friction=friction,
           restitution=restitution, linear_damping=lin, angular_damping=ang, mass=0.1 * 7 ** i)
s.run(fix, keep=3)

s = Scene("split", 60, use_split_impulse=True, substeps_per_frame=4, solver_iterations=25)
s.body(box(6, 6, 0.5), **FLOOR)
for i in range(4):
    s.body(box(0.5, 0.5, 0.5), loc=(0.1 * i, 0, 0.4 + 0.8 * i), rot=(0, 0.1 * i, 0), shape="BOX")
s.run(fix, keep=3)

s = Scene("groups", 50, gravity=(1, 0.5, -6), fps=30, time_scale=1.5)
only = lambda *on: [i in on for i in range(20)]
s.body(box(6, 6, 0.5), collision_collections=only(0, 2), **FLOOR)
s.body(box(0.4, 0.4, 0.4), loc=(0, 0, 1), rot=TILT, shape="BOX", collision_collections=only(1))
s.body(box(0.4, 0.4, 0.4), loc=(0, 0, 2.2), rot=TILT, shape="BOX", collision_collections=only(0, 1))
s.body(box(0.4, 0.4, 0.4), loc=(0, 0, 3.4), rot=TILT, shape="BOX", collision_collections=only(2))
s.body(box(0.4, 0.4, 0.4), loc=(2, 0, 1), rot=TILT, shape="BOX", enabled=False)
s.body(box(0.4, 0.4, 0.4), loc=(2, 0.2, 2.5), rot=TILT, shape="BOX", lock_rotation=(True, False, True))
s.body(box(0.4, 0.4, 0.4), loc=(-2, 0.2, 1.5), rot=TILT, shape="BOX", lock_location=(True, False, False))
s.run(fix, keep=3)

fix.save("tests/data/rigid_world.fix")
