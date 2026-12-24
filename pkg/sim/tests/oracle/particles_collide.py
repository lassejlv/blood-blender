# SPDX-License-Identifier: GPL-3.0-or-later
"""Particles that hit still, moving, turning and bending objects.

The settings of each case stand twice: here, and in particles/collide_tests.blood.
"""
import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fix
from particles_common import Collider, add_mesh, add_system, clear, drop_systems, matrix, run

f = Fix()
clear()

# A dome that sprays downwards.
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.2, location=(0.1, -0.2, 3.5), rotation=(0.2, 0.1, 0))
ob = bpy.context.object
add_mesh(f, ob)
f.add("matrix", "f", matrix(ob))

# A box that sweeps through the spray and turns about two axes.
bpy.ops.mesh.primitive_cube_add(size=1.6, location=(-2, 0.3, 1.5))
box = Collider(bpy.context.object)
box.ob.keyframe_insert("location", frame=1)
box.ob.keyframe_insert("rotation_euler", frame=1)
box.ob.location = (2.5, -0.2, 1.9)
box.ob.rotation_euler = (3.0, 1.5, 7.0)
box.ob.keyframe_insert("location", frame=41)
box.ob.keyframe_insert("rotation_euler", frame=41)

# A floor that ripples.
bpy.ops.mesh.primitive_grid_add(x_subdivisions=6, y_subdivisions=6, size=9, location=(0, 0, 0))
floor = Collider(bpy.context.object)
floor.ob.shape_key_add(name="Basis")
key = floor.ob.shape_key_add(name="wave")
for v in floor.ob.data.vertices:
    key.data[v.index].co.z = 0.7 * math.sin(1.3 * v.co.x) * math.cos(1.1 * v.co.y)
for frame, value in ((1, 0.0), (12, 1.0), (23, -0.8), (41, 1.0)):
    key.value = value
    key.keyframe_insert("value", frame=frame)
key.slider_min = -1

T = [4, 9, 13, 18, 24, 31, 40]
M = dict(count=30, frame_start=1, frame_end=16, lifetime=40, lifetime_random=0.3, normal_factor=1.0, factor_random=0.6)
first = True


def add(name, full=False, seed=0, on_box=None, on_floor=None, **settings):
    global first
    bpy.context.scene.frame_set(1)
    box.set(**(on_box or {}))
    floor.set(**(on_floor or {}))
    add_system(ob, seed=seed, **{**M, **settings})

    def watch(frame):
        if first:
            box.watch(frame)
            floor.watch(frame)

    run(f, ob, name, T, full, watch)
    first = False
    drop_systems(ob)


add("bounce", seed=1)
add("rough", True, seed=2, use_rotations=True, use_dynamic_rotation=True, particle_size=0.15, size_random=0.5,
    use_size_deflect=True, angular_velocity_mode="GLOBAL_Y", angular_velocity_factor=2.0,
    on_box=dict(damping_factor=0.3, damping_random=0.4, friction_factor=0.5, friction_random=0.3),
    on_floor=dict(damping_factor=0.5, damping_random=0.6, friction_factor=0.8, friction_random=0.5))
add("slide", seed=3, integrator="RK4", drag_factor=0.3, particle_size=0.1, use_size_deflect=True,
    on_box=dict(friction_factor=0.6), on_floor=dict(damping_factor=1.0, friction_factor=0.2))
add("sticky", seed=4, subframes=2, brownian_factor=3.0,
    on_box=dict(stickiness=3.0, damping_factor=0.9), on_floor=dict(stickiness=1.0, permeability=0.4, damping_factor=0.4))
add("kill", True, seed=5, use_rotations=True, use_dynamic_rotation=True, angular_velocity_mode="RAND",
    angular_velocity_factor=4.0, on_box=dict(use_particle_kill=True), on_floor=dict(permeability=0.5))
add("die", seed=6, use_die_on_collision=True, integrator="VERLET", on_box=dict(permeability=0.7))
add("large", seed=7, integrator="EULER", particle_size=0.5, use_size_deflect=True, time_tweak=1.5)
add("early", seed=8, frame_start=-9, frame_end=9, particle_size=0.05, use_size_deflect=True)
box.save(f, "box")
floor.save(f, "floor")
f.save("tests/data/particles_collide.fix")
