# SPDX-License-Identifier: GPL-3.0-or-later
"""Times in Blender what `ik_timing.blood` times: `blender -t 1 --background --factory-startup --python` this.

A frame is a whole `view_layer.update()`. The time of the same update without influence is taken off, so
that the dependency graph does not count, only the solver and what it needs."""
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from ik_rig import add_object, build, fresh_scene
from mathutils import Vector

STEPS, ROUNDS = 48, 20


def wave(i):
    return Vector((0.1 * math.sin(i * 0.9), 0.1 * math.cos(i * 0.7) - 0.1, 0.3 * i))


def chain(count):
    fresh_scene()
    points = [(wave(i), wave(i + 1)) for i in range(count)]
    return build([i - 1 for i in range(count)], points, [i > 0 for i in range(count)], [0] * count)


def place(target, count, step):
    t = step / STEPS * 2 * math.pi
    size = 0.3 * count * 0.6
    target.location = (size * math.sin(t), size * math.cos(t) * 0.6, size * (0.4 + 0.3 * math.sin(2 * t)))


def loop(move, simulation):
    """Microseconds a frame, the best of all rounds."""
    best = 1e9
    scene = bpy.context.scene
    for _ in range(ROUNDS):
        if simulation:
            scene.frame_set(1)
        took = 0
        for s in range(STEPS):
            move(s)
            start = time.perf_counter()
            if simulation:
                scene.frame_set(s + 2)
            else:
                bpy.context.view_layer.update()
            took += time.perf_counter() - start
        best = min(best, took)
    return best / STEPS * 1e6


def solver_time(move, con, simulation=False, off="influence"):
    bpy.context.view_layer.update()
    whole = loop(move, simulation)
    if off == "influence":
        con.influence = 0
    else:
        con.mute = True
    bpy.context.view_layer.update()
    return whole - loop(move, simulation)


def ik(count, solver, mode="ANIMATION"):
    ob = chain(count)
    ob.pose.ik_solver = solver
    if solver == "ITASC":
        ob.pose.ik_param.mode = mode
    con = ob.pose.bones[-1].constraints.new("IK")
    con.target = add_object("Target")
    return solver_time(lambda s: place(con.target, count, s), con, mode == "SIMULATION", "influence" if solver == "LEGACY" else "mute")


def spline(count):
    ob = chain(count)
    data = bpy.data.curves.new("Path", "CURVE")
    data.dimensions = "3D"
    s = data.splines.new("POLY")
    s.points.add(99)
    for i, p in enumerate(s.points):
        t = i / 99
        p.co = (math.sin(t * 5), math.cos(t * 5), t * 0.2 * count, 1)
    con = ob.pose.bones[-1].constraints.new("SPLINE_IK")
    con.target = add_object("Path", data)
    con.chain_count = count
    con.y_scale_mode, con.xz_scale_mode = "NONE", "VOLUME_PRESERVE"
    return solver_time(lambda s: ob.update_tag(), con)


print("microseconds a frame: bones, standard, iTaSC animation, iTaSC simulation, spline")
for n in (3, 10, 30):
    print(n, *("%.1f" % x for x in (ik(n, "LEGACY"), ik(n, "ITASC"), ik(n, "ITASC", "SIMULATION"), spline(n))))
