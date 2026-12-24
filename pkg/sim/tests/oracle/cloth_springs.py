# SPDX-License-Identifier: GPL-3.0-or-later
"""Springs, pins, weights, time, sewing and pressure, without collisions."""
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cloth_common import *

f = Fix()
OFF = {"use_collision": False}


def corners(nx, ny):
    return [1.0 if i in (nx * (ny - 1), nx * ny - 1) else 0.0 for i in range(nx * ny)]


def ramp(n, a, b, skip=()):
    return [None if i in skip else a + (b - a) * i / (n - 1) for i in range(n)]


# Hanging from two corners, with both kinds of bending.
for name, model in (("hang", "ANGULAR"), ("hang_linear", "LINEAR")):
    reset()
    ob = mesh_object("c", *sheet(9, 9, triangles=True, wave=0.02))
    cloth(ob, {"bending_model": model}, OFF, {"pin": corners(9, 9)})
    record(f, name, ob, 40, keep=3)

# Every stiffness group, soft pins, shrinking and damping, on faces of three to six corners.
for name, model in (("weights", "ANGULAR"), ("weights_linear", "LINEAR")):
    reset()
    verts, faces = sheet(7, 7, triangles=True, wave=0.05)
    faces = [q for q in faces if not ({24} & set(q))] + [(16, 17, 25, 32, 31, 23), (16, 23, 24)]
    ob = mesh_object("c", verts, faces)
    pin = ramp(49, 0.0, 0.95, skip=(0, 3))
    pin[42] = 1.0
    cloth(ob, {"bending_model": model, "tension_stiffness_max": 60, "compression_stiffness_max": 40,
               "shear_stiffness_max": 30, "bending_stiffness_max": 12, "shrink_min": -0.2, "shrink_max": 0.3,
               "goal_friction": 5.0, "goal_default": 0.4, "pin_stiffness": 2.5, "air_damping": 3.0, "quality": 7},
          OFF, {"pin": pin, "structural": ramp(49, 0, 1), "shear": ramp(49, 1, 0), "bending": ramp(49, 0.2, 0.9),
                "shrink": ramp(49, 0, 1)})
    record(f, name, ob, 25, keep=3)

# Pins that travel and turn with the object, at another speed of time.
reset()
ob = mesh_object("c", *sheet(8, 8))
cloth(ob, {"time_scale": 0.7}, OFF, {"pin": corners(8, 8)})
for fr in range(1, 26):
    ob.location = (0.05 * fr, 0.3 * math.sin(fr * 0.4), 0.02 * fr)
    ob.rotation_euler = (0.03 * fr, 0.0, 0.05 * fr)
    ob.scale = (1.0, 1.2, 0.8)
    for p in ("location", "rotation_euler", "scale"):
        ob.keyframe_insert(p, frame=fr)
record(f, "travel", ob, 25, keep=3)

# A rest shape that follows the mesh, and one from a shape key.
def shaped(ob):
    ob.shape_key_add(name="Basis")
    k = ob.shape_key_add(name="Wide")
    k.value = 0.0
    for i, p in enumerate(k.data):
        p.co = (p.co.x * 1.4, p.co.y * 0.8, p.co.z + 0.1 * math.sin(i))
    return k


reset()
ob = mesh_object("c", *sheet(8, 8))
src = mesh_object("s", *sheet(8, 8))
for o in (ob, src):
    k = shaped(o)
    for fr, v in ((1, 0.0), (12, 1.0), (24, 0.3)):
        k.value = v
        k.keyframe_insert("value", frame=fr)
cloth(ob, {"use_dynamic_mesh": True}, OFF, {"pin": corners(8, 8)})
record(f, "dynamic", ob, 25, source=src, keep=3)

reset()
ob = mesh_object("c", *sheet(8, 8))
k = shaped(ob)
# Blender 5.3.1 reads the rest shape key only behind a modifier that makes a new mesh.
ob.modifiers.new("Same mesh", "WEIGHTED_NORMAL")
md = cloth(ob, {}, OFF, {"pin": corners(8, 8)})
md.settings.rest_shape_key = k
record(f, "rest", ob, 25, keep=3)

# Two sheets sewn together by loose edges, with and without a limit.
for name, most in (("sewing", 0.0), ("sewing_limit", 3.0)):
    reset()
    v0, f0 = sheet(6, 6, z=0.0)
    v1, f1 = sheet(6, 6, z=0.35, triangles=True)
    rim = [i for i in range(36) if i % 6 in (0, 5) or i // 6 in (0, 5)]
    ob = mesh_object("c", v0 + v1, f0 + [[i + 36 for i in q] for q in f1], [(i, i + 36) for i in rim])
    cloth(ob, {"use_sewing_springs": True, "sewing_force_max": most}, OFF, {"pin": [1.0] * 6 + [0.0] * 66})
    record(f, name, ob, 25, keep=3)

f.save("tests/data/cloth_springs.fix")
f = Fix()

# Balls with springs inside.
for name, props in (("inside", {}),
                    ("inside_far", {"internal_spring_max_length": 1.9, "internal_spring_max_diversion": 0.3,
                                    "internal_spring_normal_check": False, "internal_tension_stiffness_max": 40,
                                    "internal_compression_stiffness": 0.0, "internal_compression_stiffness_max": 0.0}),
                    # Half the faces point inwards, so many rays are refused.
                    ("inside_checked", {})):
    reset()
    verts, faces = ball(2, 1.0, jitter=0.1)
    n = len(verts)
    if name == "inside_checked":
        faces = [q if verts[q[0]][0] > 0 else q[::-1] for q in faces]
    ob = mesh_object("c", verts, faces)
    groups = {"pin": [1.0 if v[2] < -0.8 else 0.0 for v in verts]}
    if props:
        groups["internal"] = ramp(n, 0, 1)
    cloth(ob, {"use_internal_springs": True, "tension_stiffness": 1.0, "compression_stiffness": 1.0, "shear_stiffness": 1.0,
               "bending_stiffness": 0.1, "internal_tension_stiffness": 2.0, "internal_compression_stiffness": 2.0,
               "mass": 1.5, **props}, OFF, groups)
    record(f, name, ob, 20, keep=4)

# Balls under pressure: against the first volume, a given one, a fluid inside, a fluid outside.
heavy = {"use_pressure": True, "tension_stiffness": 5, "compression_stiffness": 5}
for name, props in (("pressure", {"uniform_pressure_force": 5.0}),
                    ("pressure_volume", {"use_pressure_volume": True, "target_volume": 6.0, "pressure_factor": 8.0}),
                    ("pressure_inside", {"uniform_pressure_force": 2.0, "fluid_density": 0.05}),
                    ("pressure_outside", {"uniform_pressure_force": 1.0, "fluid_density": -0.3})):
    reset()
    verts, faces = ball(2, 0.8, jitter=0.05)
    ob = mesh_object("c", verts, faces)
    groups = {"pin": [1.0 if v[2] > 0.7 else 0.0 for v in verts]}
    if name == "pressure_volume":
        groups["pressure"] = [0.0 if v[0] > 0.6 else 1.0 - 0.5 * abs(v[1]) for v in verts]
    cloth(ob, {**heavy, **props}, OFF, groups)
    record(f, name, ob, 25, keep=4)

# A rope: no faces at all.
reset()
ob = mesh_object("c", [(i * 0.1, 0.02 * (i % 3), 1.0) for i in range(12)], [], [(i, i + 1) for i in range(11)])
cloth(ob, {"bending_stiffness": 3.0}, OFF, {"pin": [1.0] + [0.0] * 11, "bending": [0.5] * 12})
record(f, "rope", ob, 25, keep=3)

# The presets of the interface.
for p in ("Cotton", "Denim", "Leather", "Rubber", "Silk"):
    reset()
    ob = mesh_object("c", *sheet(5, 5))
    md = cloth(ob, {}, OFF, {"pin": corners(5, 5)})
    bpy.context.view_layer.objects.active = ob
    code = open(os.path.join(bpy.utils.preset_paths("cloth")[0], p + ".py")).read()
    for line in code.splitlines():
        if line.startswith("bpy.context.cloth.settings."):
            k, v = line[len("bpy.context.cloth.settings."):].split(" = ")
            setattr(md.settings, k, eval(v))
    record(f, "preset." + p, ob, 20, keep=19)

# What a new modifier holds.
reset()
ob = mesh_object("c", *sheet(3, 3))
md = cloth(ob)
dump_settings(f, "defaults", md.settings, md.collision_settings)

f.save("tests/data/cloth_volume.fix")
