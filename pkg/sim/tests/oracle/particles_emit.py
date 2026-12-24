# SPDX-License-Identifier: GPL-3.0-or-later
"""Emission and Newtonian motion of particle systems, particle by particle and frame by frame.

The settings of each case stand twice: here, and in particles/system_tests.blood.
"""
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fix

f = Fix()
scene = bpy.context.scene
scene.frame_end = 500
bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
bpy.ops.mesh.primitive_monkey_add(location=(1, 2, 3), rotation=(0.3, -0.5, 1.1))
ob = bpy.context.object
ob.scale = (1.0, 1.3, 0.8)
me = ob.data
for p in me.polygons:
    p.use_smooth = p.index % 3 != 0
group = ob.vertex_groups.new(name="density")
for v in me.vertices:
    group.add([v.index], max(0.0, min(1.0, v.co.x + 0.4)), "REPLACE")


def get(coll, attr, n, kind):
    a = np.empty(len(coll) * n, kind)
    coll.foreach_get(attr, a)
    return a


f.add("mesh.positions", "f", get(me.vertices, "co", 3, "f4"))
f.add("mesh.offsets", "i", list(get(me.polygons, "loop_start", 1, "i4")) + [len(me.loops)])
f.add("mesh.corners", "i", get(me.loops, "vertex_index", 1, "i4"))
f.add("mesh.sharp", "i", [not p.use_smooth for p in me.polygons])
f.add("mesh.uv", "f", get(me.uv_layers[0].data, "uv", 2, "f4"))
f.add("mesh.density", "f", [group.weight(i) for i in range(len(me.vertices))])
bpy.context.view_layer.update()


def matrix():
    dg = bpy.context.evaluated_depsgraph_get()
    return np.array(ob.evaluated_get(dg).matrix_world, "f4").T.ravel()


f.add("matrix", "f", matrix())
ALIVE = {"DEAD": 0, "UNBORN": 1, "ALIVE": 2, "DYING": 3}


def add(name, frames, full, density=False, seed=0, matrices=False, **settings):
    """Steps every frame up to the last and keeps `frames`. `full` adds rotations and spin.

    The system is made and evaluated on frame 1 before the run. Without that evaluation, or when it
    is made on frame 0, Blender takes frame 1 from the point cache. The cache gives unborn particles
    a time, and Verlet then does not start with its step of Euler for those born before frame 2.
    """
    scene.frame_set(1)
    mod = ob.modifiers.new("p", "PARTICLE_SYSTEM")
    ps = ob.particle_systems[-1]
    s = ps.settings
    for k, v in settings.items():
        setattr(s, k, v)
    ps.seed = seed
    if density:
        ps.vertex_group_density = "density"
    out = {k: [] for k in ("location", "velocity", "rotation", "angular_velocity", "alive", "matrices")}
    births = None
    bpy.context.view_layer.update()
    for frame in range(1, max(frames) + 1):
        scene.frame_set(frame)
        dg = bpy.context.evaluated_depsgraph_get()
        parts = ob.evaluated_get(dg).particle_systems[-1].particles
        if matrices:
            out["matrices"].append(matrix())
        if frame not in frames:
            continue
        for k, n in (("location", 3), ("velocity", 3), ("rotation", 4), ("angular_velocity", 3)):
            out[k].append(get(parts, k, n, "f4"))
        out["alive"].append([ALIVE[p.alive_state] for p in parts])
        births = get(parts, "birth_time", 1, "f4")
        if frame == max(frames):
            f.add(f"{name}.birth", "f", births)
            f.add(f"{name}.die", "f", get(parts, "die_time", 1, "f4"))
            f.add(f"{name}.size", "f", get(parts, "size", 1, "f4"))
    f.add(f"{name}.frames", "i", frames)
    keep = ["location", "velocity"] + (["rotation", "angular_velocity"] if full else [])
    for k in keep:
        f.add(f"{name}.{k}", "f", np.concatenate(out[k]))
    f.add(f"{name}.alive", "b", np.concatenate(out["alive"]))
    if matrices:
        f.add(f"{name}.matrices", "f", np.concatenate(out["matrices"]))
        at = []
        for t in births:
            scene.frame_set(int(t), subframe=float(t) - int(t))
            at.append(matrix())
        f.add(f"{name}.birth_matrices", "f", np.concatenate(at))
        scene.frame_set(1)
    ob.modifiers.remove(mod)


# Distribution: where particles are born, on the first frame.
D = dict(count=60, frame_start=1, frame_end=1)
add("jittered", [1], False, **D)
add("jittered_many", [1], False, count=90, frame_start=1, frame_end=1, userjit=40, seed=3)
add("one_a_face", [1], False, userjit=1, use_emit_random=False, seed=5, **D)
add("uneven", [1], False, distribution="RAND", use_even_distribution=False, seed=7, **D)
add("random", [1], False, distribution="RAND", seed=8, **D)
add("in_order", [1], False, distribution="RAND", use_emit_random=False, seed=9, **D)
add("density", [1], False, density=True, seed=11, **D)
add("vertices", [1], False, emit_from="VERT", seed=12, **D)
add("vertices_density", [1], False, emit_from="VERT", density=True, use_emit_random=False, seed=13, **D)
add("volume", [1], False, emit_from="VOLUME", seed=14, **D)
add("volume_random", [1], False, emit_from="VOLUME", distribution="RAND", seed=15, **D)
G = dict(distribution="GRID", grid_resolution=7, frame_start=1, frame_end=1)
add("grid", [1], False, grid_random=0.4, seed=16, **G)
add("grid_volume", [1], False, emit_from="VOLUME", hexagonal_grid=True, **G)
add("grid_inverted", [1], False, emit_from="VOLUME", invert_grid=True, distribution="GRID", grid_resolution=4,
    frame_start=1, frame_end=1)

# Motion.
T = [2, 5, 9, 20, 29, 40]
M = dict(count=24, frame_start=1, frame_end=20, lifetime=18, lifetime_random=0.6)
for name, kind in (("euler", "EULER"), ("midpoint", "MIDPOINT"), ("rk4", "RK4"), ("verlet", "VERLET")):
    add(name, T, False, integrator=kind, drag_factor=0.4, brownian_factor=2.0, damping=0.05, particle_size=0.9,
        size_random=0.7, factor_random=1.5, use_multiply_size_mass=True, mass=2.0, seed=21, **M)
add("subframes", T, False, subframes=3, brownian_factor=1.0, time_tweak=1.7, seed=22, **M)
add("early", T, False, count=24, frame_start=-12, frame_end=6, lifetime=30, drag_factor=0.2, seed=23)
R = dict(use_rotations=True, seed=24, **M)
add("rot_velocity", T, True, rotation_mode="VEL", rotation_factor_random=0.3, phase_factor=0.4,
    phase_factor_random=0.9, angular_velocity_mode="VELOCITY", angular_velocity_factor=2.0,
    use_dynamic_rotation=True, **R)
add("rot_normal", T, True, rotation_mode="NOR", angular_velocity_mode="RAND", angular_velocity_factor=3.0,
    use_dynamic_rotation=True, rotation_factor_random=0.2, **R)
add("rot_tangent", T, True, rotation_mode="NOR_TAN", tangent_factor=1.5, tangent_phase=0.3,
    angular_velocity_mode="GLOBAL_Y", angular_velocity_factor=1.0, use_dynamic_rotation=True, **R)
add("rot_object", T, True, rotation_mode="OB_Y", object_align_factor=(1.0, -2.0, 0.5),
    angular_velocity_mode="VERTICAL", angular_velocity_factor=-2.0, use_dynamic_rotation=True, **R)
add("rot_global", T, True, rotation_mode="GLOB_Z", angular_velocity_mode="HORIZONTAL", angular_velocity_factor=4.0, **R)
add("still", T, True, physics_type="NO", rotation_mode="VEL", factor_random=0.5, use_rotations=True, seed=25, **M)

# A noisy wind that also turns the particles, in half frames.
bpy.ops.object.effector_add(type="WIND", rotation=(0.9, 0.3, 0.0))
wind = bpy.context.object
wind.field.strength = 4.0
wind.field.flow = 0.5
wind.field.noise = 2.0
wind.field.seed = 3
wind.field.falloff_power = 0.0
bpy.context.view_layer.update()
f.add("wind.matrix", "f", np.array(wind.matrix_world, "f4").T.ravel())
add("wind", T, True, subframes=1, angular_velocity_mode="GLOBAL_X", angular_velocity_factor=1.0,
    use_dynamic_rotation=True, **R)
bpy.data.objects.remove(wind)

# An emitter on the move: particles leave from where it is at the moment they are born.
ob.keyframe_insert("location", frame=1)
ob.keyframe_insert("rotation_euler", frame=1)
ob.location = (6, -1, 5)
ob.rotation_euler = (1.2, 0.4, -0.7)
ob.keyframe_insert("location", frame=41)
ob.keyframe_insert("rotation_euler", frame=41)
add("moving", T, True, object_factor=0.8, matrices=True, rotation_mode="VEL", use_rotations=True, seed=26, **M)

f.save("tests/data/particles_emit.fix")
