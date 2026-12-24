# SPDX-License-Identifier: GPL-3.0-or-later
"""Particle hair with dynamics: springs, the grid that hairs share, and collisions."""
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cloth_common import *

f = Fix()
# Unit squares along the axes, far apart: the frame of a root on them has no rounding.
SIDES = [((0, 0, 1), (1, 0, 0)), ((1, 0, 0), (0, 1, 0)), ((0, -1, 0), (1, 0, 0)), ((0, 1, 0), (0, 0, 1))]


def scalp(gap):
    verts, faces = [], []
    for n, t in SIDES:
        n, t = np.array(n, float), np.array(t, float)
        b = np.cross(n, t)
        c = n * gap
        at = len(verts)
        verts += [c - t / 2 - b / 2, c + t / 2 - b / 2, c + t / 2 + b / 2, c - t / 2 + b / 2]
        faces.append((at, at + 1, at + 2, at + 3))
    return mesh_object("scalp", verts, faces)


def face_matrix(co, me):
    """`psys_face_mat` for the face a root is on: normal, first edge, and their cross product."""
    for p in me.polygons:
        v = [np.array(me.vertices[i].co[:]) for i in p.vertices]
        n = np.cross(v[1] - v[0], v[2] - v[0])
        d = np.array(co) - v[0]
        if abs(d @ n) < 1e-5 and np.abs(d).max() < 1.001:
            y = v[1] - v[0]
            return np.round(np.array([np.cross(y, n), y, n]))
    raise ValueError(co)


def record_hair(name, count, frames, keep=3, gap=0.6, cloth=None, collide=None, gravity=1.0, move=None, colliders=()):
    sc = bpy.context.scene
    ob = scalp(gap)
    ob.modifiers.new("Hair", "PARTICLE_SYSTEM")
    ps = ob.particle_systems[0]
    st = ps.settings
    st.type = "HAIR"
    st.count, st.hair_step, st.hair_length = count, 6, 0.8
    st.use_advanced_hair = True
    st.normal_factor, st.tangent_factor, st.brownian_factor, st.factor_random = 0.05, 0.01, 0.4, 0.01
    st.emit_from, st.use_emit_random, st.distribution, st.userjit = "FACE", False, "JIT", 0
    st.effector_weights.gravity = gravity
    if move:
        for fr in range(1, frames + 1):
            move(ob, fr)
            for p in ("location", "rotation_euler"):
                ob.keyframe_insert(p, frame=fr)
    bpy.context.view_layer.objects.active = ob
    sc.frame_set(1)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    keys, held, mats = [], [], []
    for p in ev.particle_systems[0].particles:
        local = np.array([k.co_local[:] for k in p.hair_keys], "f4")
        there = np.array([k.co_object(ev, ev.modifiers[0], p)[:] for k in p.hair_keys], "f4")
        m = np.zeros((4, 4), "f4")
        m[:3, :3] = face_matrix(there[0], ob.data)
        m[3] = [*there[0], 1]
        assert (to_world(m.ravel(), local) == there).all(), (name, to_world(m.ravel(), local) - there)
        keys.append(local); held.append([k.weight for k in p.hair_keys]); mats.append(m.ravel())
    ps.use_hair_dynamics = True
    for k, v in (cloth or {}).items():
        setattr(ps.cloth.settings, k, v)
    for k, v in (collide or {}).items():
        setattr(ps.cloth.collision_settings, k, v)
    dump_settings(f, name, ps.cloth.settings, ps.cloth.collision_settings)
    f.add(name + ".world", "f", [*sc.gravity[:], gravity])
    f.add(name + ".keys", "f", keys)
    f.add(name + ".held", "f", held)
    f.add(name + ".roots", "f", mats)
    f.add(name + ".counts", "i", [len(keys), len(keys[0])])
    out, places = [], []
    walls = [[] for _ in colliders]
    for fr in range(1, frames + 1):
        sc.frame_set(fr)
        dg = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(dg)
        out.append([[k.co_object(ev, ev.modifiers[0], p)[:] for k in p.hair_keys] for p in ev.particle_systems[0].particles])
        places.append(matrix(ev))
        for w, c in zip(walls, colliders):
            w.append(to_world(matrix(c.evaluated_get(dg)), coordinates(c, dg)))
    f.add(name + ".keep", "i", [keep, frames])
    f.add(name + ".frames", "f", np.array(out, "f4")[::keep])
    f.add(name + ".matrix", "f", places if move else places[:1])
    for i, (w, c) in enumerate(zip(walls, colliders)):
        p = c.collision
        still = all((x == w[0]).all() for x in w)
        f.add(f"{name}.wall{i}.verts", "f", w[:1] if still else w)
        f.add(f"{name}.wall{i}.tris", "i", triangles(c.data))
        f.add(f"{name}.wall{i}.floats", "f", [p.thickness_outer, p.cloth_friction, p.absorption])
        f.add(f"{name}.wall{i}.flags", "i", [p.use_culling, p.use_normal])
    out = np.array(out)
    print(f"{name}: {len(keys)} hairs of {len(keys[0])} keys, moved {np.abs(out[-1] - out[0]).max():.3f}")


reset()
record_hair("strands", 8, 40)

reset()
record_hair("stiff", 8, 25, cloth={"bending_stiffness": 40.0, "bending_damping": 2.0, "quality": 8, "pin_stiffness": 0.4})

def swing(ob, fr):
    ob.location = (0.4 * math.sin(0.5 * fr), 0.0, 0.1 * math.sin(0.3 * fr))
    ob.rotation_euler = (0.0, 0.08 * fr, 0.05 * fr)

reset()
record_hair("swing", 8, 30, move=swing)

# The grid: friction between hairs, and pressure where they crowd.
reset()
record_hair("friction", 24, 30, gap=0.3, cloth={"internal_friction": 0.4, "voxel_cell_size": 0.15})
reset()
record_hair("crowd", 24, 30, gap=0.3, cloth={"internal_friction": 0.7, "density_target": 1.0, "density_strength": 0.6,
                                             "voxel_cell_size": 0.2})

# Hair on a ball below it.
reset()
g = collider(mesh_object("globe", *ball(2, 0.35, (0.1, 0.05, -0.1))), cloth_friction=15)
record_hair("hair_ball", 12, 30, gap=0.6, collide={"collision_quality": 3}, colliders=[g])

# Gusts of wind on hair, whose vertices each have a frame of their own.
reset()
dump_fields(f, "hair_wind", [field("WIND", (0, -2, 0), (-1.3, 0.2, 0), strength=40, noise=10)])
record_hair("hair_wind", 8, 25)

f.save("tests/data/cloth_hair.fix")
