# SPDX-License-Identifier: GPL-3.0-or-later
"""Particles that push each other, push another system, and fly through every kind of force field.

The settings of each case stand twice: here, and in particles/sources_tests.blood.
"""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fix
from particles_common import add_mesh, add_system, clear, drop_systems, matrix, run

f = Fix()
scene = clear()
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.2, location=(0.1, -0.2, 0.5), rotation=(0.2, 0.1, 0))
ob = bpy.context.object
add_mesh(f, ob)
f.add("matrix", "f", matrix(ob))

T = [3, 6, 10, 17, 25, 30]
M = dict(count=20, frame_start=1, frame_end=12, lifetime=24, lifetime_random=0.4, normal_factor=0.3, factor_random=0.4)


def field(s, slot, kind, **props):
    fs = getattr(s, f"force_field_{slot}")
    fs.type = kind
    fs.seed = slot
    for k, v in props.items():
        setattr(fs, k, v)


def alone(name, fields, full=False, **settings):
    scene.frame_set(1)
    ps = add_system(ob, **{**M, **settings})
    for i, (kind, props) in enumerate(fields):
        field(ps.settings, i + 1, kind, **props)
    ps.settings.use_self_effect = True
    ps.settings.effector_weights.gravity = 0.05
    run(f, ob, name, T, full)
    drop_systems(ob)


alone("charge", [("CHARGE", dict(strength=1.5, falloff_power=2.0))], seed=1)
alone("springs", [("HARMONIC", dict(strength=6.0, harmonic_damping=0.2, rest_length=0.7, use_multiple_springs=True))],
      seed=2, integrator="RK4")
alone("spring", [("HARMONIC", dict(strength=30.0, harmonic_damping=0.1, rest_length=0.3))], seed=3, use_dead=True)
alone("lennard", [("LENNARDJ", dict(strength=4.0, falloff_power=1.0))], seed=4, particle_size=0.5, size_random=0.5,
      effector_amount=8, subframes=2)
alone("both", [("CHARGE", dict(strength=-1.0, falloff_power=1.0, noise=1.0)),
               ("FORCE", dict(strength=2.0, falloff_power=2.0, use_max_distance=True, distance_max=1.5))],
      True, seed=5, subframes=1, use_rotations=True, use_dynamic_rotation=True, angular_velocity_mode="RAND",
      angular_velocity_factor=2.0, show_unborn=True, integrator="EULER")

# One system pushes another that has another pace.
scene.frame_set(1)
a = add_system(ob, seed=6, **M)
field(a.settings, 1, "FORCE", strength=3.0, falloff_power=1.0)
a.settings.effector_weights.gravity = 0.05
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.5, location=(0.1, -0.2, 0.5))
other = bpy.context.object
add_mesh(f, other, "other")
f.add("other.matrix", "f", matrix(other))
b = add_system(other, seed=7, count=15, frame_start=1, frame_end=8, lifetime=30, time_tweak=0.8, subframes=1)
b.settings.effector_weights.gravity = 0.05
run(f, other, "pushed", T)
drop_systems(other)
bpy.data.objects.remove(other)
drop_systems(ob)

# Every other kind of field, one after the other in the list of objects.
FIELDS = [
    ("VORTEX", dict(strength=1.5, flow=0.2)),
    ("MAGNET", dict(strength=3.0)),
    ("TURBULENCE", dict(strength=6.0, size=0.7, flow=0.3)),
    ("DRAG", dict(strength=0.4, quadratic_drag=0.3)),
    ("FORCE", dict(strength=-5.0, use_gravity_falloff=True)),
    ("HARMONIC", dict(strength=2.0, harmonic_damping=0.1, rest_length=1.0)),
    ("LENNARDJ", dict(strength=2.0)),
    ("CHARGE", dict(strength=2.0, falloff_power=1.0)),
]
objects = []
poses = []
for i, (kind, props) in enumerate(FIELDS):
    bpy.ops.object.effector_add(type=kind, location=(0.4 * i - 1.2, 0.9 - 0.3 * i, 1.5 - 0.2 * i),
                                rotation=(0.3 * i, 0.2, -0.1 * i))
    o = bpy.context.object
    o.field.seed = i + 1
    for k, v in props.items():
        setattr(o.field, k, v)
    objects.append(o)
    poses.append(matrix(o))
import numpy as np
f.add("fields.matrices", "f", np.concatenate(poses))
scene.frame_set(1)
ps = add_system(ob, seed=8, use_rotations=True, use_dynamic_rotation=True, particle_size=0.2,
                angular_velocity_mode="GLOBAL_X", angular_velocity_factor=1.0, **M)
field(ps.settings, 1, "CHARGE", strength=0.8)
ps.settings.use_self_effect = False
w = ps.settings.effector_weights
w.all, w.vortex, w.lennardjones = 0.9, 0.5, 0.3
run(f, ob, "fields", T, True)
f.save("tests/data/particles_fields.fix")
