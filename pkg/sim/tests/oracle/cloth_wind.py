# SPDX-License-Identifier: GPL-3.0-or-later
"""Cloth in force fields, and one cloth large enough for Blender's threads."""
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cloth_common import *

f = Fix()
KINDS = ["NONE", "FORCE", "VORTEX", "MAGNET", "WIND", "GUIDE", "TEXTURE", "HARMONIC", "CHARGE", "LENNARDJ", "BOID",
         "TURBULENCE", "DRAG"]
SHAPES = ["POINT", "PLANE", "SURFACE", "POINTS", "LINE"]
FIELD = ["strength", "flow", "wind_factor", "size", "falloff_power", "noise"]


def field(kind, at, turn=(0, 0, 0), **props):
    ob = bpy.data.objects.new("field", None)
    bpy.context.scene.collection.objects.link(ob)
    ob.location, ob.rotation_euler = at, turn
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.forcefield_toggle()
    ob.field.type = kind
    ob.field.seed = 7
    for k, v in props.items():
        setattr(ob.field, k, v)
    return ob


def fields(name, obs):
    bpy.context.view_layer.update()
    f.add(name + ".fields", "i", [[KINDS.index(o.field.type), SHAPES.index(o.field.shape), o.field.use_absorption]
                                  for o in obs])
    f.add(name + ".field_floats", "f", [[getattr(o.field, k) for k in FIELD] for o in obs])
    f.add(name + ".field_matrix", "f", [matrix(o) for o in obs])


def hung(n):
    v, q = sheet(n, n, triangles=True)
    ob = mesh_object("c", [(x, 0.0, y) for x, y, _ in v], q)
    return ob, [1.0 if i >= n * (n - 1) else 0.0 for i in range(n * n)]


reset()
ob, pin = hung(9)
cloth(ob, {}, {"use_collision": False}, {"pin": pin})
fields("wind", [field("WIND", (0, -2, 0), (-1.3, 0.2, 0), strength=600, noise=40)])
record(f, "wind", ob, 30, keep=3)

# Forces that act across the surface, along it, and half and half.
reset()
ob, pin = hung(9)
md = cloth(ob, {"quality": 8}, {"use_collision": False}, {"pin": pin})
fields("fields", [field("TURBULENCE", (0.3, 0.1, 0.2), (0.3, 0.2, 0.1), strength=300, size=0.6, flow=0.5),
                  field("FORCE", (0.2, 0.6, -0.3), strength=-250, falloff_power=1.5, wind_factor=0.5),
                  field("VORTEX", (0.1, 0.2, 0.0), (1.2, 0.0, 0.3), strength=3)])
record(f, "fields", ob, 30, keep=3)

# A field that a wall half hides, and a rope in the wind.
reset()
ob, pin = hung(7)
cloth(ob, {}, {}, {"pin": pin})
wall = collider(mesh_object("wall", [(-0.8, 0.5, -0.8), (0.0, 0.5, -0.8), (0.0, 0.5, 0.8), (-0.8, 0.5, 0.8)],
                            [(0, 1, 2, 3)]), absorption=0.7)
fields("hidden", [field("FORCE", (0.0, 1.5, 0.0), strength=500, use_absorption=True)])
record(f, "hidden", ob, 25, [wall], keep=3)

reset()
ob = mesh_object("c", [(i * 0.1, 0.0, 1.0) for i in range(12)], [], [(i, i + 1) for i in range(11)])
cloth(ob, {}, {"use_collision": False}, {"pin": [1.0] + [0.0] * 11})
fields("rope_wind", [field("WIND", (0, -2, 0), (-1.3, 0.2, 0), strength=30, wind_factor=0.6)])
record(f, "rope_wind", ob, 25, keep=3)

f.save("tests/data/cloth_wind.fix")


def fix_edges(ob):
    """Blender numbers the edges of a large mesh by thread, and springs follow that order. Sorting
    them makes the scene the same with any number of threads."""
    me = ob.data
    order = sorted(range(len(me.edges)), key=lambda i: tuple(sorted(me.edges[i].vertices)))
    pairs = [tuple(sorted(me.edges[i].vertices)) for i in order]
    new = {old: i for i, old in enumerate(order)}
    corners = [new[l.edge_index] for l in me.loops]
    me.attributes[".edge_verts"].data.foreach_set("value", [i for p in pairs for i in p])
    me.attributes[".corner_edge"].data.foreach_set("value", corners)
    me.update()


# More than 1024 vertices and triangles: the solver and the trees use threads.
f = Fix()
reset()
v, q = sheet(36, 36, size=2.0, z=0.7, wave=0.01)
ob = mesh_object("c", v, q)
fix_edges(ob)
cloth(ob, {"bending_stiffness": 0.05}, {"use_self_collision": True, "self_distance_min": 0.02})
g = collider(mesh_object("globe", *ball(4, 0.5, (0.05, 0.02, 0.0))))
record(f, "large", ob, 40, [g], keep=13)
f.save("tests/data/cloth_large.fix")
