# SPDX-License-Identifier: GPL-3.0-or-later
"""Records the iTaSC solver: animation mode with every constraint and joint type, and simulation mode
over frame ranges of a moving target."""
import math
import os
import random
import sys

import bpy
import numpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import dump, flat
from ik_rig import (add_object, bones_of, channels_of, fresh_scene, ik_settings, in_armature, matrices_of, quat,
                    random_rig)


def make_rig(rng, n, count, straight, branch, simulation):
    fresh_scene()
    prefix = "bone" if n % 12 == 6 else "B"
    ob = random_rig(rng, count, straight, branch, prefix=prefix)
    if n % 7 == 3:
        ob.location = [rng.uniform(-1, 1) for _ in range(3)]
        ob.rotation_quaternion = quat(rng)
        ob.scale = [rng.choice([0.5, 2.0])] * 3
    limits, locks = n % 4 == 1, n % 5 == 2
    for p in ob.pose.bones:
        p.rotation_mode = "QUATERNION"
        p.rotation_quaternion = quat(rng, 0.3)
        if n % 8 == 5:
            p.location = [rng.uniform(-0.1, 0.1) for _ in range(3)]
        for axis in "xyz":
            if limits and rng.random() < 0.6:
                setattr(p, "use_ik_limit_" + axis, True)
                setattr(p, "ik_min_" + axis, rng.uniform(-1.5, 0) if rng.random() < 0.85 else 0.0)
                setattr(p, "ik_max_" + axis, rng.uniform(0, 1.5) if rng.random() < 0.85 else 0.0)
            if locks and rng.random() < 0.4:
                setattr(p, "lock_ik_" + axis, True)
            if n % 3 == 1 and rng.random() < 0.5:
                setattr(p, "ik_stiffness_" + axis, rng.uniform(0, 0.9))
        if n % 4 == 2 and rng.random() < 0.7:
            p.ik_stretch = rng.uniform(0.1, 1)
        if n % 6 == 4 and rng.random() < 0.6:
            p.use_ik_rotation_control = True
            p.ik_rotation_weight = rng.uniform(0.02, 0.6)
    bpy.context.view_layer.update()
    ob.pose.ik_solver = "ITASC"
    s = ob.pose.ik_param
    s.mode = "SIMULATION" if simulation else "ANIMATION"
    s.solver = "DLS" if n % 3 == 2 else "SDLS"
    s.precision = 0.0005 if n % 2 else 0.005
    s.iterations = 100 if n % 5 else rng.randint(1, 6)
    s.translate_root_bones = n % 9 == 7
    s.damping_max = rng.choice([0.5, 0.2])
    s.damping_epsilon = rng.choice([0.15, 0.05])
    s.feedback = rng.choice([20, 60]) if simulation else rng.choice([0.5, 0.8, 0.8, 20])
    s.velocity_max = rng.choice([50, 3])
    s.use_auto_step = n % 3 != 1
    s.step_count = rng.randint(1, 6)
    s.reiteration_method = ["INITIAL", "NEVER", "ALWAYS"][n % 7 % 3]
    return ob


def constrain(rng, n, ob, targets):
    count = len(ob.pose.bones)
    leaves = [i for i, p in enumerate(ob.pose.bones) if not p.children]
    others = [i for i in range(count) if i not in leaves]
    rng.shuffle(leaves)
    rng.shuffle(others)
    made = []
    for k, i in enumerate((leaves + others)[:targets]):
        con = ob.pose.bones[i].constraints.new("IK")
        con.target = add_object("Target%d" % k)
        con.use_stretch = n % 4 == 2 and k == 0
        con.chain_count = rng.choice([0, 0, 2, 3, count]) if count > 1 else 0
        con.use_tail = count == 1 or rng.random() < 0.85
        if targets > 1 or n % 9 == 5:
            con.weight = rng.uniform(0.1, 1)
        if n % 5 == 3 and k == 0:
            con.ik_type = "DISTANCE"
            con.limit_mode = ["LIMITDIST_INSIDE", "LIMITDIST_OUTSIDE", "LIMITDIST_ONSURFACE"][n // 5 % 3]
            con.distance = rng.uniform(0.2, 1.5)
        else:
            if n % 5 == 1:
                con.use_rotation = True
                con.orient_weight = rng.uniform(0.2, 1)
                con.use_location = rng.random() < 0.7
            if n % 10 in (4, 6):
                for axis in "xyz":
                    if rng.random() < 0.4:
                        setattr(con, "lock_location_" + axis, False)
                        setattr(con, "lock_rotation_" + axis, rng.random() < 0.5)
                con.reference_axis = "TARGET" if n % 20 > 9 else "BONE"
        if n % 8 == 7:
            con.influence = rng.choice([0.3, 0.75])
        if n % 6 == 0:
            con.pole_target = add_object("Pole%d" % k)
            con.pole_angle = rng.uniform(-3, 3)
        made.append((con, i))
    made.sort(key=lambda m: m[1])
    return made


def path_of(rng, ob, made, frames):
    """Where the targets are in each frame."""
    size = sum(p.bone.length for p in ob.pose.bones)
    path = []
    for con, _ in made:
        a, b = rng.uniform(0, 6), rng.uniform(0.3, 0.7)
        steps = []
        for f in range(frames):
            t = f / 24 * 2 * math.pi
            at = Vector((math.sin(t + a), math.cos(t + a) * 0.6, 0.6 + 0.3 * math.sin(2 * t))) * size * b
            steps.append((ob.matrix_world @ at, Matrix.Rotation(t + a, 3, (0.3, 0.5, 0.8)).to_quaternion()))
        path.append(steps)
        if con.pole_target:
            con.pole_target.location = ob.matrix_world @ (Vector([rng.uniform(-1, 1) for _ in range(3)]) * 2 * size)
    return path


def record(ob, made, path, frames, bits, scrub):
    scene = bpy.context.scene
    out = []
    order = list(range(frames))
    if scrub:
        # Back in time and forward again, over what the simulation has stored.
        order = order[:8] + [3, 4, 5, 10, 11, 9]
    for f in order:
        for (con, _), steps in zip(made, path):
            at = numpy.array(steps[f][0], dtype=numpy.float32)
            con.target.location = at + bits * numpy.spacing(at)
            turn = numpy.array(steps[f][1], dtype=numpy.float32)
            con.target.rotation_quaternion = turn + bits * numpy.spacing(turn)
        # Only the targets change, and only one evaluation happens: Blender keeps its scene.
        if out:
            scene.frame_set(f)
        else:
            bpy.context.view_layer.update()
        got = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        errors = []
        for con, i in made:
            c = got.pose.bones[i].constraints[con.name]
            errors += [c.error_location, c.error_rotation]
        out.append({
            "at": f,
            "targets": [in_armature(ob, c.target) for c, _ in made],
            "poles": [in_armature(ob, c.pole_target)[9:12] for c, _ in made],
            "errors": errors,
            # The original object can get its copy before the solver is through.
            "pose": matrices_of(got),
        })
    s = ob.pose.ik_param
    return {
        "prefix": ob.pose.bones[0].name[:-1], "armature": flat(ob.matrix_world),
        "bones": bones_of(ob), "channels": channels_of(ob), "constraints": [ik_settings(ob, c, i) for c, i in made],
        "settings": {
            "simulation": s.mode == "SIMULATION", "precision": s.precision, "iterations": s.iterations,
            "step_count": s.step_count, "auto_step": s.use_auto_step, "step_min": s.step_min, "step_max": s.step_max,
            "solver": {"SDLS": "Sdls", "DLS": "Dls"}[s.solver],
            "reiterate_initial": s.reiteration_method == "INITIAL", "reiterate_always": s.reiteration_method == "ALWAYS",
            "translate_roots": s.translate_root_bones, "feedback": s.feedback, "velocity_max": s.velocity_max,
            "damping_max": s.damping_max, "damping_epsilon": s.damping_epsilon,
        },
        "frame_time": scene.render.fps_base / scene.render.fps, "frames": out,
    }


def make(seed, n, count, simulation, frames, bits=0):
    rng = random.Random(seed * 1000 + n)
    many = n % 7 in (1, 5) and count > 3
    ob = make_rig(rng, n, count, n % 10 == 9, 0.4 if many else 0.0, simulation)
    for p in ob.pose.bones:
        turn = numpy.array(p.rotation_quaternion, dtype=numpy.float32)
        p.rotation_quaternion = turn + bits * numpy.spacing(turn)
    # Blender starts from the pose it had without IK.
    bpy.context.scene.frame_set(0)
    made = constrain(rng, n, ob, rng.randint(2, 3) if many else 1)
    path = path_of(rng, ob, made, frames)
    return record(ob, made, path, frames, bits, simulation and n % 4 == 3)


def case(*args):
    """A case, with how far each frame moves when bones and targets move by the last bits of
    their place and turn."""
    got = make(*args)
    for frame in got["frames"]:
        frame["spread"] = 0.0
    for bits in (1, -1, 3, -6, 12):
        for frame, other in zip(got["frames"], make(*args, bits)["frames"]):
            off = max(abs(a - b) / max(1, abs(a)) for a, b in zip(frame["pose"], other["pose"]))
            frame["spread"] = max(frame["spread"], off)
    return got


dump("itasc.json", [case(31, n, [1, 2, 3, 4, 5, 7][n % 6 if n < 90 else 5], False, 2) for n in range(86)])
dump("itasc_sim.json", [case(32, n, [2, 3, 4, 5, 3, 6, 4][n % 7], True, 14) for n in range(28)])
