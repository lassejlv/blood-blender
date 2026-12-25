# SPDX-License-Identifier: GPL-3.0-or-later
"""~/blender/blender --background --python pkg/geom/tests/gen/deform_fair.py"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
from deform_common import build, clear, cylinder, write_topology
from fix import Fixture, rng

w = Fixture("deform_fair.txt", "sculpt.face_set_edit: mesh, then depth (1 FAIR_POSITIONS, 2 FAIR_TANGENCY), the vertices it moves, the positions after it")
r = rng(12)


def bumps(bm):
    bmesh.ops.create_grid(bm, x_segments=13, y_segments=11, size=1.0)
    for v in bm.verts:
        v.co.z = 0.4 * math.exp(-4 * (v.co.x ** 2 + v.co.y ** 2))


def fans(bm):
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=True, segments=9, radius1=1, radius2=0.4, depth=1)


cases = [
    ("bumps", bumps, None, lambda c: abs(c.x) < 0.7 and abs(c.y) < 0.7),
    ("noisy", bumps, r, lambda c: abs(c.x) < 0.8 and abs(c.y) < 0.6),
    ("ico", lambda bm: bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0), None, lambda c: c.z > 0.2),
    ("tube", lambda bm: cylinder(bm, 12, 8, triangles=True), None, lambda c: 0.4 < c.z < 1.7),
    ("cube", lambda bm: bmesh.ops.create_cube(bm, size=2.0), None, lambda c: c.z > -0.5),
    ("monkey", lambda bm: bmesh.ops.create_monkey(bm), None, lambda c: c.y < 0.1),
    ("cone", fans, None, lambda c: c.z > -0.4),
]
for name, make, wob, inside in cases:
    for depth, mode in ((1, "FAIR_POSITIONS"), (2, "FAIR_TANGENCY")):
        clear()
        ob = build(name, make, wob)
        me = ob.data
        w.tag("mesh")
        write_topology(w, me)
        sets = [2 if inside(p.center) else 1 for p in me.polygons]
        me.attributes.new(".sculpt_face_set", "INT", "FACE").data.foreach_set("value", sets)
        uses = [0] * len(me.edges)
        for l in me.loops:
            uses[l.edge_index] += 1
        border = {i for e in me.edges if uses[e.index] == 1 for i in e.vertices}
        every = [True] * len(me.vertices)
        some = [False] * len(me.vertices)
        for p in me.polygons:
            for i in p.vertices:
                every[i] &= sets[p.index] == 2
                some[i] = True
        moved = [i for i in range(len(me.vertices)) if every[i] and some[i] and i not in border]
        before = [tuple(v.co) for v in me.vertices]
        bpy.ops.object.mode_set(mode="SCULPT")
        # Without an undo stack the operator crashes in background mode.
        bpy.ops.ed.undo_push()
        for axis in "xyz":
            setattr(me, "use_mirror_" + axis, False)
        res = bpy.ops.sculpt.face_set_edit(active_face_set=2, mode=mode, strength=1.0)
        bpy.ops.object.mode_set(mode="OBJECT")
        after = [tuple(v.co) for v in me.vertices]
        changed = [i for i in range(len(before)) if before[i] != after[i]]
        print("CASE", name, depth, res, len(before), "moves", len(moved), "changed", len(changed), set(changed) <= set(moved))
        w.tag("fair")
        w.i(depth)
        w.ints(moved)
        w.vecs(after)
w.save()
