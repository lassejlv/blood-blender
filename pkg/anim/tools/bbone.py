# SPDX-License-Identifier: GPL-3.0-or-later
"""Records B-Bone handles, segment matrices and the mapping of points to segments."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from common import dump, flat
from mathutils import Vector

random.seed(4)
from armature_rig import *


def random_shape(b, scale=0.3):
    b.bbone_rollin, b.bbone_rollout = u(-1, 1), u(-1, 1)
    b.bbone_curveinx, b.bbone_curveinz, b.bbone_curveoutx, b.bbone_curveoutz = vec(scale, 4)
    b.bbone_easein, b.bbone_easeout = u(0, 2), u(0, 2)
    b.bbone_scalein, b.bbone_scaleout = [u(0.4, 1.7) for _ in range(3)], [u(0.4, 1.7) for _ in range(3)]


rigs = []
for n in range(12):
    clear()
    ob = new_rig(7, connect=0.6 if n % 3 else 1.0, root=0.1)
    arm = ob.data
    if n % 2:
        random_flags(arm)
    for i, b in enumerate(arm.bones):
        b.bbone_segments = random.choice([1, 2, 3, 4, 5, 8]) if (n, i) != (2, 0) else 32
        b.bbone_mapping_mode = "CURVED" if u(0, 1) < 0.6 else "STRAIGHT"
        if n < 2:
            continue
        random_shape(b)
        b.bbone_handle_type_start, b.bbone_handle_type_end = random.choice(HANDLES), random.choice(HANDLES)
        others = [o for o in arm.bones if o != b]
        b.bbone_custom_handle_start = random.choice(others + [None])
        b.bbone_custom_handle_end = random.choice(others + [None])
        b.bbone_handle_use_scale_start = [u(0, 1) < 0.5 for _ in range(3)]
        b.bbone_handle_use_scale_end = [u(0, 1) < 0.5 for _ in range(3)]
        b.bbone_handle_use_ease_start, b.bbone_handle_use_ease_end = u(0, 1) < 0.5, u(0, 1) < 0.5
        b.use_endroll_as_inroll, b.use_scale_easing = u(0, 1) < 0.5, u(0, 1) < 0.5
        if n == 5:
            b.bbone_scalein[1] = 0.0
            b.bbone_easein = b.bbone_easeout = 0.0
    random_pose(ob, loc=0.3)
    for p in ob.pose.bones:
        if n % 4 == 0:
            p.scale = (1, 1, 1)
        if n >= 2:
            random_shape(p, 0.15)
    got = evaluated(ob)
    found = []
    for i, p in enumerate(got.pose.bones):
        b = arm.bones[i]
        if b.bbone_segments == 1:
            continue
        handles = []
        for rest, ease, offsets in ((False, False, False), (False, True, False), (False, True, True), (True, True, True)):
            h1, r1, h2, r2 = p.compute_bbone_handles(rest=rest, ease=ease, offsets=offsets)
            handles.append([*h1, r1, *h2, r2])
        points, at = [], []
        for k in range(24):
            point = b.head_local.lerp(b.tail_local, u(-0.2, 1.2)) + Vector(vec(0.4 * b.length if k % 2 else 0.05))
            index, blend = p.bbone_segment_index(point)
            points += list(point)
            at.append(index + (0.999999 if blend == 1 else blend))
        joints = range(b.bbone_segments + 1) if b.bbone_segments < 32 else range(0, 33, 4)
        found.append({"at": i, "handles": handles, "points": points, "places": at,
                      "joints": list(joints),
                      "pose": [flat(p.bbone_segment_matrix(j, rest=False)) for j in joints],
                      "rest": [flat(p.bbone_segment_matrix(j, rest=True)) for j in joints]})
    rigs.append({"bones": bones(arm), "channels": [channel(p) for p in ob.pose.bones], "results": [result(p) for p in got.pose.bones], "found": found})
dump("bbone.json", rigs)
