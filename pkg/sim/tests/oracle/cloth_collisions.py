# SPDX-License-Identifier: GPL-3.0-or-later
"""Cloth against objects and against itself."""
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cloth_common import *

f = Fix()
SOFT = {"bending_stiffness": 0.05}


def floor(size=3.0, z=0.0, **props):
    return collider(mesh_object("floor", *sheet(4, 4, size=size, z=z)), **props)


def globe(sub, radius, at, **props):
    return collider(mesh_object("globe", *ball(sub, radius, at)), **props)


# Falling flat on a floor, over a ball, and over a ball that stands on a floor.
reset()
ob = mesh_object("c", *sheet(8, 8, z=0.15, triangles=True, wave=0.05))
cloth(ob)
record(f, "floor", ob, 40, [floor()], keep=3)

reset()
ob = mesh_object("c", *sheet(12, 12, size=1.4, z=0.55, wave=0.01))
cloth(ob, SOFT)
record(f, "ball", ob, 40, [globe(2, 0.5, (0.05, 0.02, 0.0))], keep=3)

reset()
ob = mesh_object("c", *sheet(10, 10, size=1.4, z=0.5))
cloth(ob, SOFT, {"collision_quality": 5, "distance_min": 0.03})
record(f, "ball_floor", ob, 50, [globe(2, 0.4, (0.05, 0.02, 0.0), cloth_friction=20), floor(z=-0.4, thickness_outer=0.05)],
       keep=5)

# A ball that comes from the side, turns and stops, against a hanging sheet; time runs faster.
reset()
v, q = sheet(9, 9)
ob = mesh_object("c", [(x, 0.0, y) for x, y, _ in v], q)
cloth(ob, {"time_scale": 1.3}, {}, {"pin": [1.0 if i >= 72 else 0.0 for i in range(81)]})
g = globe(2, 0.25, (0, 0, 0), cloth_friction=40)
for fr in range(1, 31):
    t = min(fr, 20)
    g.location = (0.03 * math.sin(t), 0.7 - 0.05 * t, -0.1)
    g.rotation_euler = (0.1 * t, 0.2 * t, 0.0)
    for p in ("location", "rotation_euler"):
        g.keyframe_insert(p, frame=fr)
record(f, "push", ob, 30, [g], keep=4)

f.save("tests/data/cloth_collisions.fix")
f = Fix()

# The other ways to tell inside from outside, a limit on impulses, and vertices left out.
for name, props, coll, groups in (
        ("both_sides", {"use_culling": False}, {}, {}),
        ("normals", {"use_culling": False, "use_normal": True}, {}, {}),
        ("culled_normals", {"use_culling": True, "use_normal": True}, {}, {}),
        ("clamped", {}, {"impulse_clamp": 0.03}, {}),
        ("left_out", {}, {}, {"object": [1.0 if i % 10 < 5 else 0.0 for i in range(100)]})):
    reset()
    ob = mesh_object("c", *sheet(10, 10, z=0.5, wave=0.02))
    cloth(ob, SOFT, coll, groups)
    record(f, name, ob, 25, [globe(2, 0.4, (0.05, 0.02, 0.0), **props)], keep=4)

f.save("tests/data/cloth_modes.fix")

# Against itself: a tall strip that folds up on a floor, with one tree and with two; two sheets
# sewn into a bag; a strip whose middle ignores itself.
f = Fix()


def strip(nx=5, ny=17):
    v, q = sheet(nx, ny)
    return [(0.3 * x, 0.02 * math.sin(9 * y), y + 0.55) for x, y, _ in v], q


for name, coll, groups in (("fold", {}, {}),
                           ("fold_two_trees", {"self_distance_min": 0.03, "self_friction": 30, "collision_quality": 4}, {}),
                           ("fold_clamped", {"self_impulse_clamp": 0.008}, {}),
                           ("fold_left_out", {}, {"self": [1.0 if 30 <= i < 50 else 0.0 for i in range(85)]})):
    reset()
    v, q = strip()
    ob = mesh_object("c", v, q)
    cloth(ob, SOFT, {"use_self_collision": True, **coll}, groups)
    record(f, name, ob, 60, [floor(size=1.5)], keep=6)

reset()
v0, f0 = sheet(7, 7, z=0.3)
v1, f1 = sheet(7, 7, z=0.36, triangles=True)
rim = [i for i in range(49) if i % 7 in (0, 6) or i // 7 in (0, 6)]
ob = mesh_object("c", v0 + v1, f0 + [[i + 49 for i in reversed(q)] for q in f1], [(i, i + 49) for i in rim])
cloth(ob, {"use_sewing_springs": True, "use_pressure": True, "uniform_pressure_force": 2.0}, {"use_self_collision": True})
record(f, "bag", ob, 50, [floor(size=2.0)], keep=6)

# Only itself: no objects count.
reset()
v, q = strip()
ob = mesh_object("c", v, q)
cloth(ob, SOFT, {"use_self_collision": True, "use_collision": False},
      groups={"pin": [1.0 if i < 5 else 0.0 for i in range(85)]})
record(f, "alone", ob, 50, keep=5)

f.save("tests/data/cloth_self.fix")
