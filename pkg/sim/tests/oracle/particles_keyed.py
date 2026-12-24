# SPDX-License-Identifier: GPL-3.0-or-later
"""Keyed physics, children of particles that are not hair, and the objects drawn in their place.

Blender shows where keyed particles and children are only through instances: a point object takes
their place, their rotation and their size.

The settings of each case stand twice: here, and in particles/keyed_tests.blood.
"""
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import particles_hair as hair
from fix import Fix
from particles_common import add_mesh, add_system, drop_systems, matrix, run

f = Fix()
scene = bpy.context.scene
ob = hair.turned
add_mesh(f, hair.plain)
f.add("mesh.group", "f", [hair.group.weight(i) for i in range(len(hair.me.vertices))])
f.add("matrix", "f", matrix(ob))
point = bpy.data.objects.new("point", None)
scene.collection.objects.link(point)
T = [4, 9, 14, 20, 27]


def show(ps):
    s = ps.settings
    s.render_type = "OBJECT"
    s.instance_object = point
    s.use_rotation_instance = True


def watch(name, frames, count, at=None):
    """The matrices of all instances: a flag and 4 by 4 numbers each, on each frame."""
    ob_ = at or ob
    flags, places = [], []
    bpy.context.view_layer.update()
    for frame in range(1, max(frames) + 1):
        scene.frame_set(frame)
        if frame not in frames:
            continue
        dg = bpy.context.evaluated_depsgraph_get()
        there, m = np.zeros(count, "u1"), np.zeros((count, 16), "f4")
        for i in dg.object_instances:
            if i.is_instance and i.particle_system and i.parent.original == ob_:
                k = i.persistent_id[0]
                there[k] = 1
                m[k] = np.array(i.matrix_world, "f4").T.ravel()
        flags.append(there)
        places.append(m)
    f.add(f"{name}.frames", "i", frames)
    f.add(f"{name}.there", "b", np.concatenate(flags))
    f.add(f"{name}.places", "f", np.concatenate(places))
    print(name, [int(x.sum()) for x in flags])


M = dict(count=8, frame_start=1, frame_end=8, lifetime=16, lifetime_random=0.3, factor_random=0.4, particle_size=0.3,
         size_random=0.5, use_rotations=True)

# Children around particles that fly.
for name, seed, more in (
        ("around", 1, dict(child_radius=0.4, child_roundness=0.6, child_size=0.5, child_size_random=0.4, kink="CURL",
                           clump_factor=0.5, use_parent_particles=True)),
        ("rough", 2, dict(roughness_1=0.2, roughness_2=0.1, roughness_endpoint=0.3, use_dead=True, kink="RADIAL",
                          show_unborn=True))):
    scene.frame_set(1)
    ps = add_system(ob, seed=seed, child_type="SIMPLE", child_percent=3, **{**M, **more})
    show(ps)
    n = 8 + 8 * 3
    watch(name, T, n)
    drop_systems(ob)

# Two systems to pass, one of them flying, and a keyed one on another object.
scene.frame_set(1)
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.7, location=(3, 1, 2), rotation=(0.4, 0.2, 0))
ball = bpy.context.object
add_mesh(f, ball, "ball")
f.add("ball.matrix", "f", matrix(ball))
add_system(ball, seed=5, count=5, physics_type="NO", frame_start=1, frame_end=1, lifetime=100, normal_factor=0.5,
           use_rotations=True)
add_system(ball, seed=6, count=7, frame_start=1, frame_end=5, lifetime=40, normal_factor=1.0, use_rotations=True,
           rotation_mode="NOR")


def keyed(name, seed, targets, timing=False, **settings):
    scene.frame_set(1)
    ps = add_system(ob, seed=seed, physics_type="KEYED", **{**M, **settings})
    show(ps)
    ps.use_keyed_timing = timing
    for at, system, time, duration in targets:
        bpy.context.view_layer.objects.active = ob
        with bpy.context.temp_override(object=ob, particle_system=ps):
            bpy.ops.particle.new_target()
        t = ps.targets[-1]
        t.object = at
        t.system = system
        t.time = time
        t.duration = duration
    s = ps.settings
    watch(name, T, 8 + (0 if s.child_type == "NONE" else 8 * s.child_percent))
    drop_systems(ob)


# Python cannot remove the target that a new system starts with, so it is always the first.
ALL = [(ball, 1, 0, 0), (ball, 2, 0, 0)]
keyed("pass", 7, ALL)
keyed("loop", 8, ALL, keyed_loops=2, time_tweak=1.3, use_dead=True)
keyed("timed", 9, [(ball, 1, 4, 3), (ball, 2, 11, 0)], timing=True)
keyed("keyed_simple", 10, ALL, child_type="SIMPLE", child_percent=3, kink="WAVE", kink_amplitude=0.3, clump_factor=0.4,
      roughness_2=0.1, use_parent_particles=True)
keyed("keyed_between", 11, ALL, child_type="INTERPOLATED", child_percent=3, kink="CURL", kink_amplitude=0.1,
      use_parent_particles=True)

# Objects along hair.
def along(name, seed, **settings):
    scene.frame_set(1)
    ps = add_system(ob, seed=seed)
    s = ps.settings
    s.type = "HAIR"
    for k, v in {**dict(count=8, normal_factor=0.12, factor_random=0.05, hair_step=4, display_step=3, particle_size=0.4), **settings}.items():
        setattr(s, k, v)
    show(ps)
    watch(name, [1], 8 + (0 if s.child_type == "NONE" else 8 * s.child_percent))
    drop_systems(ob)


along("hair", 12, size_random=0.5, phase_factor=0.7, phase_factor_random=0.5, child_type="SIMPLE", child_percent=2,
      child_size_random=0.4, use_parent_particles=True)
along("hair_turned", 13, rotation_mode="GLOB_X", use_rotations=True)
f.save("tests/data/particles_keyed.fix")
