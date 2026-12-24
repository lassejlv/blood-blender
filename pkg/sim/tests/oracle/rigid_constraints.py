# SPDX-License-Identifier: GPL-3.0-or-later
"""Every kind of constraint with its limits, springs and motors, chains, and breaking.

Run it with the C library's plain sin, cos, asin and atan2, which are the ones rigid/trig.blood ports:
    GLIBC_TUNABLES=glibc.cpu.hwcaps=-FMA,-AVX2,-FMA4 ~/blender/blender ...
With the variants for processors with fused multiply-add, two scenes differ: "limits" by 7e-18 in
the last frame and "springs" by 8e-9.
"""
import os
import sys

assert "-FMA" in os.environ.get("GLIBC_TUNABLES", ""), "see the top of this file"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rigid_scene import *

fix = Fix()
FLOOR = dict(kind="PASSIVE", shape="BOX", loc=(0, 0, -4))
HOOK = dict(kind="PASSIVE", shape="BOX")
TILT = (0.2, 0.3, 0.1)
CUBE = box(0.3, 0.3, 0.3)
PLANK = box(0.8, 0.2, 0.1)

s = Scene("pendulums", 100)
for i, kind in enumerate(["POINT", "HINGE", "FIXED"]):
    hook = s.body(CUBE, loc=(0, 2 * i, 0), **HOOK)
    a = s.body(PLANK, loc=(1, 2 * i, 0), rot=TILT, shape="BOX")
    b = s.body(PLANK, loc=(2.6, 2 * i, 0.1), shape="BOX", mass=2)
    s.constraint(kind, hook, a, loc=(0.2, 2 * i, 0), rot=(1.3, 0.1, 0))
    s.constraint(kind, a, b, loc=(1.8, 2 * i, 0), rot=(1.6, 0, 0.2))
s.run(fix, keep=3)

s = Scene("limits", 80)
s.body(box(12, 12, 0.5), **FLOOR)
half = dict(use_limit_ang_z=True, limit_ang_z_lower=-0.4, limit_ang_z_upper=0.7)
held = dict(use_limit_lin_x=True, limit_lin_x_lower=-0.5, limit_lin_x_upper=0.8)
turns = dict(use_limit_ang_x=True, limit_ang_x_lower=-0.6, limit_ang_x_upper=0.3)
stuck = dict(use_limit_lin_x=True, limit_lin_x_lower=0.2, limit_lin_x_upper=0.2)
KINDS = [("HINGE", half), ("SLIDER", held), ("SLIDER", {}), ("PISTON", {**held, **turns}), ("PISTON", {}),
         ("PISTON", stuck),
         ("GENERIC", {**held, **turns, **half}), ("GENERIC", {**held, **{"use_limit_" + a: True for a in AXES}}),
         ("GENERIC", stuck), ("GENERIC", {})]
for i, (kind, settings) in enumerate(KINDS):
    x, y = 4 * (i % 4) - 6, 3 * (i // 4) - 3
    hook = s.body(CUBE, loc=(x, y, 0), **HOOK)
    a = s.body(PLANK, loc=(x + 1, y, 0), rot=TILT, shape="BOX")
    s.constraint(kind, hook, a, loc=(x + 0.2, y, 0), rot=(1.2, 0.8, 0.3), **settings)
s.run(fix, keep=3)

on = lambda *axes: {"use_spring_" + a: True for a in axes}
stiff = lambda k, d: {**{"spring_stiffness_" + a: k for a in SPRINGS}, **{"spring_damping_" + a: d for a in SPRINGS}}
KINDS = [("SPRING2", {**on(*SPRINGS), **stiff(60, 0.5)}), ("SPRING1", {**on(*SPRINGS), **stiff(60, 0.5)}),
         ("SPRING2", {**on("x", "z", "ang_y"), **stiff(20, 2.0), **held, **turns}),
         ("SPRING1", {**on("x", "z", "ang_y"), **stiff(20, 2.0), **held, **turns}),
         ("SPRING2", {**on(*SPRINGS), **stiff(1e6, 1e4)}), ("SPRING2", {**on("y"), **stiff(30, 0), **stuck, **half}),
         ("SPRING2", {**{"use_limit_" + a: True for a in AXES}, **held}), ("SPRING1", {})]
s = Scene("springs", 80)
s.body(box(12, 12, 0.5), **FLOOR)
for i, (kind, settings) in enumerate(KINDS):
    x, y = 4 * (i % 4) - 6, 5 * (i // 4) - 2
    hook = s.body(CUBE, loc=(x, y, 0), **HOOK)
    a = s.body(PLANK, loc=(x + 1, y, 0), rot=TILT, shape="BOX")
    b = s.body(PLANK, loc=(x + 1, y + 1, 0.4), shape="BOX", mass=0.5)
    s.constraint("GENERIC_SPRING", hook, a, loc=(x + 0.2, y, 0), rot=(0.2, 0.4, 0.3), spring_type=kind, **settings)
    s.constraint("GENERIC_SPRING", b, a, loc=(x + 1, y + 0.6, 0.2), rot=(1, 0, 0.3), spring_type=kind, **settings)
s.run(fix, keep=4)

s = Scene("motors", 60)
s.body(box(12, 12, 0.5), kind="PASSIVE", shape="BOX", loc=(0, 0, -0.8))
for i, settings in enumerate([
        dict(use_motor_lin=True, motor_lin_target_velocity=2, motor_lin_max_impulse=20),
        dict(use_motor_ang=True, motor_ang_target_velocity=-3, motor_ang_max_impulse=5),
        dict(use_motor_lin=True, use_motor_ang=True, motor_ang_target_velocity=4)]):
    hook = s.body(CUBE, loc=(-3, 2 * i, 0), **HOOK)
    a = s.body(CUBE, loc=(-2, 2 * i, 0), shape="BOX")
    b = s.body(CUBE, loc=(-1, 2 * i, 0), shape="BOX")
    s.constraint("MOTOR", hook, a, loc=(-2, 2 * i, 0), rot=(0, 0.1, 0.2), **settings)
    s.constraint("MOTOR", a, b, loc=(-1, 2 * i, 0), rot=(0, 0.1, 0.2), **settings)
s.run(fix, keep=3)

s = Scene("bridge", 100, solver_iterations=20)
planks = [s.body(box(0.24, 0.5, 0.05), loc=(0.5 * i, 0, 0), shape="BOX", mass=0.5,
                 **(dict(kind="PASSIVE") if i in (0, 11) else {})) for i in range(12)]
for i in range(11):
    s.constraint("HINGE" if i % 2 else "POINT", planks[i], planks[i + 1], loc=(0.5 * i + 0.25, 0, 0),
                 rot=(1.5707964, 0, 0), use_override_solver_iterations=i % 3 == 0, solver_iterations=40,
                 disable_collisions=i % 4 != 0)
s.body(ico(0.4, 1), loc=(2.6, 0.1, 1.5), mass=4)
s.run(fix, keep=6)

s = Scene("breaking", 70)
s.body(box(12, 12, 0.5), **FLOOR)
wall = []
for i in range(9):
    wall.append(s.body(CUBE, loc=(0.6 * (i % 3), 0, 0.6 * (i // 3) - 3.2), shape="BOX", use_deactivation=True))
for i in range(9):
    for j in ([i + 1] if i % 3 < 2 else []) + ([i + 3] if i < 6 else []):
        s.constraint("FIXED", wall[i], wall[j], loc=(0.6 * (i % 3), 0, 0.6 * (i // 3) - 3.2), use_breaking=True,
                     breaking_threshold=2.0 + 0.5 * i, enabled=(i, j) != (0, 1))
s.body(ico(0.5, 2), loc=(0.5, -4, -2.4), shape="SPHERE", mass=5, kinematic=False)
ram = s.body(ico(0.4, 1), kinematic=True, keys=[
    (1, (0.6, -3, -2.6), (0, 0, 0), (1, 1, 1)), (25, (0.6, 1.5, -2.6), (0, 0, 0), (1, 1, 1))])
s.run(fix, keep=5)

fix.save("tests/data/rigid_constraints.fix")
