# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs inside Blender: writes the inputs that checks share.

    blender --background --factory-startup --python make.py -- .

Both sides read these files, so a check of the bevel does not depend on who made the cube.
"""
import json
import math
import os
import random
import sys

import bpy

OUT = sys.argv[sys.argv.index("--") + 1]


def write(name, data):
    with open(os.path.join(OUT, name + ".json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, separators=(",", ":"))
        f.write("\n")


def flat(me, attributes=False):
    out = {
        "positions": [x for v in me.vertices for x in v.co],
        "edges": [i for e in me.edges for i in e.vertices],
        "face_offsets": [p.loop_start for p in me.polygons] + [len(me.loops)],
        "corner_verts": [c.vertex_index for c in me.loops],
        "corner_edges": [c.edge_index for c in me.loops],
    }
    if attributes and me.uv_layers:
        out["attributes"] = {"UVMap": {"domain": "corner", "size": 2, "type": "FLOAT2",
                                       "data": [x for u in me.uv_layers[0].uv for x in u.vector]}}
    return out


def shape(name, make, attributes=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    make()
    write(name, flat(bpy.context.object.data, attributes))


def pydata(name, verts, edges, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, edges, faces)
    write(name, flat(me))


m = bpy.ops.mesh
shape("cube", lambda: m.primitive_cube_add(calc_uvs=False))
shape("cube_uv", lambda: m.primitive_cube_add(), True)
shape("plane", lambda: m.primitive_plane_add(calc_uvs=False))
shape("grid", lambda: m.primitive_grid_add(x_subdivisions=8, y_subdivisions=8, calc_uvs=False))
shape("ico_sphere", lambda: m.primitive_ico_sphere_add(subdivisions=3, calc_uvs=False))
shape("uv_sphere", lambda: m.primitive_uv_sphere_add(segments=16, ring_count=8, calc_uvs=False))
shape("cylinder", lambda: m.primitive_cylinder_add(vertices=12, calc_uvs=False))
shape("torus", lambda: m.primitive_torus_add(major_segments=24, minor_segments=8, generate_uvs=False))
shape("suzanne", lambda: m.primitive_monkey_add(calc_uvs=False))
shape("suzanne_uv", lambda: m.primitive_monkey_add(), True)
# Two quads that share one vertex position but no vertex, a loose edge and a loose vertex.
pydata("loose_parts", [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (1, 1, 0), (2, 1, 0), (2, 2, 0), (1, 2, 0), (3, 0, 0),
                       (3, 0, 1), (4, 0, 0)], [(8, 9)], [(0, 1, 2, 3), (4, 5, 6, 7)])
# An edge with three faces.
pydata("three_fins", [(0, 0, 0), (0, 0, 1), (1, 0, 0), (1, 0, 1), (0, 1, 0), (0, 1, 1), (-1, -1, 0), (-1, -1, 1)], [],
       [(0, 1, 3, 2), (0, 1, 5, 4), (0, 1, 7, 6)])
# One concave face with eight corners.
pydata("concave", [(0, 0, 0), (3, 0, 0), (3, 1, 0), (2, 1, 0), (2, 3, 0), (1, 3, 0), (1, 1, 0), (0, 1, 0)], [],
       [(0, 1, 2, 3, 4, 5, 6, 7)])


def picture(name, width, height, f):
    write(name, {"width": width, "height": height, "channels": 4,
                 "pixels": [round(c, 6) for y in range(height) for x in range(width) for c in f(x, y)]})


rnd = random.Random(1)
picture("gradient", 32, 32, lambda x, y: (x / 31, y / 31, (x + y) / 62, 1.0))
picture("noise", 32, 32, lambda x, y: (rnd.random(), rnd.random(), rnd.random(), 1.0))
# Bright spots on a dark ground, one of them over white, and an edge in the alpha.
picture("lights", 48, 32, lambda x, y: (*[(6.0 if math.hypot(x - cx, y - cy) < 3 else 0.02) * k for cx, cy, k in (
    (12, 10, 1.0), (30, 20, 0.4), (40, 8, 0.1))], 1.0 if x < 40 else 0.5))
