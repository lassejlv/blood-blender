# SPDX-License-Identifier: GPL-3.0-or-later
"""Force fields, seen through twelve particles that Blender steps with the Euler integrator.

One frame of Euler with mass 1 is `vel += force * 0.04`, so the test repeats that single line
around `sim.effect.apply`.
"""
import json
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fix

f = Fix()
FRAMES = 3
KINDS = ["NONE", "FORCE", "VORTEX", "MAGNET", "WIND", "GUIDE", "TEXTURE", "HARMONIC", "CHARGE", "LENNARDJ", "BOID",
         "TURBULENCE", "DRAG", "FLUID_FLOW"]
SHAPES = ["POINT", "PLANE", "SURFACE", "POINTS", "LINE"]
FALLOFFS = ["SPHERE", "TUBE", "CONE"]
ZDIRS = ["BOTH", "POSITIVE", "NEGATIVE"]
MODES = ["RGB", "GRADIENT", "CURL"]
FLOATS = ["strength", "damping", "flow", "wind_factor", "size", "falloff_power", "distance_max", "distance_min",
          "radial_falloff", "radial_max", "radial_min", "noise", "texture_nabla"]
FLAGS = ["use_max_distance", "use_min_distance", "use_radial_max", "use_radial_min", "apply_to_location",
         "apply_to_rotation", "use_absorption", "use_global_coords", "use_object_coords", "use_2d_force",
         "use_gravity_falloff", "use_multiple_springs"]
RNA = {"damping": "harmonic_damping"}


def world_mesh(ob):
    me = ob.data
    m = [list(r) for r in ob.matrix_world]
    co = np.array([v.co[:] for v in me.vertices], "f4")
    m = np.array(m, "f4")
    # mul_m4_v3, in its order of additions.
    w = np.stack([co[:, 0] * m[i, 0] + co[:, 1] * m[i, 1] + co[:, 2] * m[i, 2] + m[i, 3] for i in range(3)], 1)
    n = np.array([v.vector[:] for v in me.vertex_normals], "f4")
    wn = np.stack([n[:, 0] * m[i, 0] + n[:, 1] * m[i, 1] + n[:, 2] * m[i, 2] for i in range(3)], 1)
    me.calc_loop_triangles()
    return w, wn, np.array([t.vertices[:] for t in me.loop_triangles], "i4")


def case(name, kind, wall=None, weights=None, at=(-0.6, 0.2, -0.3), size=0.05, **props):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.use_gravity = False
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.7, location=(0.4, 0.3, 0.5))
    em = bpy.context.object
    em.modifiers.new("p", "PARTICLE_SYSTEM")
    ps = em.particle_systems[0]
    s = ps.settings
    s.count, s.frame_start, s.frame_end, s.lifetime = 12, 1, 1, 100
    s.emit_from, s.normal_factor, s.factor_random = "VERT", 1.2, 0.8
    s.physics_type, s.integrator, s.mass, s.particle_size = "NEWTON", "EULER", 1.0, size
    s.use_dynamic_rotation = False
    for k, v in (weights or {}).items():
        setattr(s.effector_weights, k, v)
    shape = props.get("shape", None)
    if shape in ("SURFACE", "POINTS"):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=6, ring_count=4, radius=0.9)
        src = bpy.context.object
    else:
        src = bpy.data.objects.new("field", None)
        sc.collection.objects.link(src)
    src.location = at
    src.rotation_euler = (0.4, 0.3, 0.8)
    src.scale = (1.0, 1.1, 0.9)
    bpy.context.view_layer.objects.active = src
    if src.field is None or src.field.type == "NONE":
        bpy.ops.object.forcefield_toggle()
    fs = src.field
    fs.type = kind
    fs.seed = 7
    for k, v in props.items():
        setattr(fs, RNA.get(k, k), v)
    if kind == "CHARGE":
        s.force_field_1.type = "CHARGE"
        s.force_field_1.strength = 0.6
        s.use_self_effect = False
    if kind == "TEXTURE":
        t = bpy.data.textures.new("t", "BLEND")
        fs.texture = t
    if wall:
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=wall, rotation=(0.3, 1.1, 0.2))
        w = bpy.context.object
        w.modifiers.new("c", "COLLISION")
        w.collision.absorption = 0.4
        w.collision.thickness_outer = 0.05
    co, vel = [], []
    for fr in range(1, FRAMES + 1):
        sc.frame_set(fr)
        dg = bpy.context.evaluated_depsgraph_get()
        pa = em.evaluated_get(dg).particle_systems[0].particles
        assert all(p.alive_state == "ALIVE" for p in pa)
        co.append([p.location[:] for p in pa])
        vel.append([p.velocity[:] for p in pa])
    values = {"strength": fs.strength, "damping": fs.harmonic_damping, "size": fs.size}
    f.add(f"{name}.floats", "f", [values.get(k, getattr(fs, k, 0.0)) for k in FLOATS])
    f.add(f"{name}.flags", "i", [int(getattr(fs, k)) if k != "use_gravity_falloff" else int(fs.use_gravity_falloff)
                                 for k in FLAGS])
    f.add(f"{name}.enums", "i", [KINDS.index(fs.type), SHAPES.index(fs.shape), FALLOFFS.index(fs.falloff_type),
                                 ZDIRS.index(fs.z_direction), MODES.index(fs.texture_mode)])
    f.add(f"{name}.matrix", "f", [[r[c] for r in src.matrix_world] for c in range(4)])
    ew = s.effector_weights
    f.add(f"{name}.weight", "f", [ew.all, getattr(ew, {"LENNARDJ": "lennardjones"}.get(kind, kind.lower()), 1.0)])
    f.add(f"{name}.size", "f", [size])
    if shape in ("SURFACE", "POINTS"):
        v, n, t = world_mesh(src)
        f.add(f"{name}.verts", "f", v); f.add(f"{name}.normals", "f", n); f.add(f"{name}.tris", "i", t)
    if wall:
        v, n, t = world_mesh(w)
        f.add(f"{name}.wall", "f", v); f.add(f"{name}.wall_tris", "i", t)
    f.add(f"{name}.co", "f", co); f.add(f"{name}.vel", "f", vel)
    moved = float(np.abs(np.array(vel[1]) - np.array(vel[0])).max())
    print(name, "change in a frame", round(moved, 4))
    NAMES.append(name)


NAMES = []
case("force", "FORCE", strength=3.0)
case("force_power", "FORCE", strength=-4.0, falloff_power=1.5, flow=0.4)
case("force_gravity", "FORCE", strength=5.0, use_gravity_falloff=True)
case("force_distance", "FORCE", strength=3.0, falloff_power=2.0, use_min_distance=True, distance_min=1.2,
     use_max_distance=True, distance_max=1.8)
case("force_tube", "FORCE", strength=3.0, falloff_type="TUBE", falloff_power=1.0, radial_falloff=1.3,
     use_radial_max=True, radial_max=1.5, use_radial_min=True, radial_min=0.4)
case("force_cone", "FORCE", strength=3.0, falloff_type="CONE", falloff_power=0.5, radial_falloff=0.2,
     use_radial_max=True, radial_max=70.0)
case("force_up", "FORCE", strength=3.0, z_direction="POSITIVE", at=(0.4, 0.3, 0.4))
case("force_down", "FORCE", strength=3.0, z_direction="NEGATIVE", falloff_type="TUBE", at=(0.4, 0.3, 0.4))
case("force_plane", "FORCE", strength=3.0, shape="PLANE", falloff_power=1.0)
case("force_line", "FORCE", strength=3.0, shape="LINE", falloff_power=1.0)
case("force_surface", "FORCE", strength=3.0, shape="SURFACE", falloff_power=1.0)
case("force_points", "FORCE", strength=1.0, shape="POINTS", falloff_power=2.0)
case("force_weights", "FORCE", strength=3.0, weights={"all": 0.7, "force": 0.4})
case("force_wall", "FORCE", strength=3.0, use_absorption=True, wall=(-0.35, 0.2, -0.1))
case("noise", "FORCE", strength=3.0, noise=2.0)
case("vortex_plane", "VORTEX", strength=2.0)
case("vortex_point", "VORTEX", strength=2.0, shape="POINT", flow=0.3)
case("vortex_surface", "VORTEX", strength=1.1, shape="SURFACE")
case("magnet", "MAGNET", strength=4.0)
case("magnet_plane", "MAGNET", strength=4.0, shape="PLANE")
case("wind", "WIND", strength=5.0)
case("wind_noise", "WIND", strength=5.0, noise=1.5, flow=0.0)
case("harmonic", "HARMONIC", strength=6.0, damping=0.5, rest_length=0.8)
case("harmonic_points", "HARMONIC", strength=6.0, damping=0.5, shape="POINTS")
case("charge", "CHARGE", strength=3.0, falloff_power=2.0)
case("lennard", "LENNARDJ", strength=2.0, falloff_power=1.0, size=1.1)
case("turbulence", "TURBULENCE", strength=8.0, size=0.6)
case("turbulence_global", "TURBULENCE", strength=8.0, size=0.9, use_global_coords=True, flow=0.5)
case("turbulence_plain", "TURBULENCE", strength=8.0, size=0.0, noise=0.7)
case("drag", "DRAG", strength=1.5, damping=0.8)
case("texture", "TEXTURE", strength=20.0, texture_mode="GRADIENT", texture_nabla=0.03)
case("texture_object", "TEXTURE", strength=20.0, texture_mode="GRADIENT", texture_nabla=0.05, use_object_coords=True,
     use_2d_force=True)
f.add("names", "b", list(",".join(NAMES).encode()))
f.save("tests/data/effect.fix")
