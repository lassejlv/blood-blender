# SPDX-License-Identifier: GPL-3.0-or-later
"""Records the standard IK solver on random rigs, and over whole frame ranges of a moving target."""
import math
import os
import random
import sys

import bpy
import numpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import dump
from ik_rig import (add_object, bones_of, channels_of, fresh_scene, ik_settings, in_armature, matrices_of, quat,
                    random_rig)


def chain_of(ob, con, bone):
    p = ob.pose.bones[bone]
    if not con.use_tail and p.parent:
        p = p.parent
    names = [q.name for q in [p] + p.parent_recursive]
    return names[:con.chain_count] if con.chain_count else names


def settle_order(ob, made):
    """Gives overlapping chains with different roots an order Blender keeps.

    The dependency graph only puts the longer chain first when its constraint comes first. Otherwise
    the two solvers race, and Blender answers differently from run to run.
    """
    for a in range(len(made)):
        for b in range(a + 1, len(made)):
            first, later = chain_of(ob, *made[a]), chain_of(ob, *made[b])
            if first[-1] != later[-1] and first[-1] in later:
                made[a][0].chain_count = made[b][0].chain_count = 0


def make_case(rng, n, count, straight=False, branch=0.0, targets=1, iterations=None):
    fresh_scene()
    ob = random_rig(rng, count, straight, branch)
    if n % 11 == 10:
        ob.location = [rng.uniform(-2, 2) for _ in range(3)]
        ob.rotation_quaternion = quat(rng)
        ob.scale = [rng.choice([0.5, 2.0])] * 3
    limits, locks = n % 4 == 1, n % 5 == 2
    for p in ob.pose.bones:
        p.rotation_mode = "QUATERNION"
        if not straight:
            p.rotation_quaternion = quat(rng, 0.4)
        if n % 6 == 3:
            p.location = [rng.uniform(-0.1, 0.1) for _ in range(3)]
        if n % 7 == 4:
            p.scale = [rng.uniform(0.7, 1.4) for _ in range(3)]
        for axis in "xyz":
            if limits and rng.random() < 0.6:
                setattr(p, "use_ik_limit_" + axis, True)
                setattr(p, "ik_min_" + axis, rng.uniform(-1.5, 0) if rng.random() < 0.9 else 0.0)
                setattr(p, "ik_max_" + axis, rng.uniform(0, 1.5) if rng.random() < 0.9 else 0.0)
            if locks and rng.random() < 0.35:
                setattr(p, "lock_ik_" + axis, True)
            if n % 3 == 1 and rng.random() < 0.5:
                setattr(p, "ik_stiffness_" + axis, rng.uniform(0, 0.99))
        if n % 4 == 2 and rng.random() < 0.7:
            p.ik_stretch = rng.uniform(0.05, 1)
    leaves = [i for i, p in enumerate(ob.pose.bones) if not p.children]
    others = [i for i in range(count) if i not in leaves]
    rng.shuffle(leaves)
    rng.shuffle(others)
    made = []
    for k, i in enumerate((leaves + others)[:targets]):
        p = ob.pose.bones[i]
        con = p.constraints.new("IK")
        con.target = add_object("Target%d" % k)
        con.iterations = iterations or (500 if n % 3 else rng.randint(1, 40))
        con.use_stretch = n % 4 == 2 and k == 0
        con.chain_count = rng.choice([0, 0, 0, 2, 3, count]) if targets > 1 or n % 2 else 0
        con.use_tail = count == 1 or rng.random() < 0.85
        if n % 5 == 3:
            con.use_rotation = True
            con.orient_weight = rng.uniform(0.1, 1)
            con.use_location = rng.random() < 0.8
        if targets > 1 or n % 9 == 5:
            con.weight = rng.uniform(0.05, 1)
        if n % 8 == 6:
            con.influence = rng.choice([0.0, 0.3, 0.75])
        if n % 6 == 0:
            con.pole_target = add_object("Pole%d" % k)
            con.pole_angle = rng.uniform(-3, 3)
        if n % 29 == 28:
            con.mute = True
        made.append((con, i))
    if n % 13 == 12:
        # A second constraint on the same bone: only one of them can be at work.
        con, i = made[0]
        con.influence = 0.0
        more = ob.pose.bones[i].constraints.new("IK")
        more.target = add_object("More")
        more.iterations = 60
        made.append((more, i))
    made.sort(key=lambda m: m[1])
    settle_order(ob, made)
    return ob, made


def reach(ob):
    return sum(p.bone.length for p in ob.pose.bones)


def place(rng, ob, con, straight):
    size = reach(ob) * rng.choice([0.3, 0.6, 0.6, 0.9, 1.4])
    d = Vector((0, 0, 1)) if straight and rng.random() < 0.5 else Vector([rng.uniform(-1, 1) for _ in range(3)])
    con.target.location = ob.matrix_world @ (d.normalized() * size)
    con.target.rotation_quaternion = quat(rng, 2)
    if con.pole_target:
        con.pole_target.location = ob.matrix_world @ Vector([rng.uniform(-3, 3) for _ in range(3)])


def spread(ob, made):
    """How far the pose moves when every target moves by the last bits of its position.

    Joints that bounce between limits, or goals that pull against each other, never come to rest, and
    then rounding decides where the last iteration leaves them. No two builds of Blender agree there.
    """
    before, off = matrices_of(ob), 0.0
    for k in range(12):
        axis, bits = k % 3, [1, -1, 3, -3][k // 3]
        old = [c.target.location.copy() for c, _ in made]
        for c, _ in made:
            x = numpy.float32(c.target.location[axis])
            c.target.location[axis] = x + bits * numpy.spacing(x)
        bpy.context.view_layer.update()
        off = max([off] + [abs(a - b) / max(1, abs(a)) for a, b in zip(before, matrices_of(ob))])
        for (c, _), v in zip(made, old):
            c.target.location = v
    bpy.context.view_layer.update()
    return off


def frame(ob, made):
    bpy.context.view_layer.update()
    return {
        "spread": spread(ob, made),
        "targets": [in_armature(ob, c.target) for c, _ in made],
        "poles": [in_armature(ob, c.pole_target)[9:12] for c, _ in made],
        "pose": matrices_of(ob),
    }


def record(ob, made, frames):
    return {
        "bones": bones_of(ob), "channels": channels_of(ob),
        "constraints": [ik_settings(ob, c, i) for c, i in made], "frames": frames,
    }


rng = random.Random(7)
cases = []
for n in range(99):
    count = [1, 2, 3, 4, 5, 7][n % 6] if n < 93 else [12, 20, 30][n % 3]
    straight = n % 10 == 7
    many = n % 7 in (1, 5) and count > 3
    ob, made = make_case(rng, n, count, straight, 0.4 if many else 0.0, rng.randint(2, 3) if many else 1)
    for con, _ in made:
        place(rng, ob, con, straight)
    cases.append(record(ob, made, [frame(ob, made)]))
dump("ik.json", cases)

rng = random.Random(11)
cases = []
for n, (count, targets) in enumerate([(3, 1), (4, 1), (2, 1), (8, 1), (4, 1), (6, 2), (5, 1), (9, 3)]):
    ob, made = make_case(rng, [7, 9, 6, 4, 2, 8, 3, 16][n], count, n == 0, 0.4 if targets > 1 else 0.0, targets, 500)
    size = reach(ob)
    phase = [rng.uniform(0, 6) for _ in made]
    frames = []
    for f in range(24):
        t = f / 24 * 2 * math.pi
        for (con, _), a in zip(made, phase):
            con.target.location = Vector((math.sin(t + a), math.cos(t + a) * 0.6, 0.4 + 0.3 * math.sin(2 * t))) * size * 0.6
            con.target.rotation_quaternion = Matrix.Rotation(t, 3, (0.3, 0.5, 0.8)).to_quaternion()
            if con.pole_target:
                con.pole_target.location = Vector((2, math.sin(t), 1)) * size
        frames.append(frame(ob, made))
    cases.append(record(ob, made, frames))
dump("ik_frames.json", cases)
