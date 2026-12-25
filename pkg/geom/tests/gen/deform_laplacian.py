# SPDX-License-Identifier: GPL-3.0-or-later
"""~/blender/blender --background --python pkg/geom/tests/gen/deform_laplacian.py"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
from deform_common import build, clear, cylinder, evaluated, write_topology
from fix import Fixture, f32, rng

w = Fixture("deform_laplacian.txt", "The Laplacian Deform modifier: mesh, then anchors, repeat, and for two poses after the bind: input positions, triangles as vertices, result")
r = rng(11)


def grid(bm):
    bmesh.ops.create_grid(bm, x_segments=9, y_segments=7, size=1.0)
    for v in bm.verts:
        v.co.z = 0.3 * math.sin(v.co.x * 3) * v.co.y


def ico(bm):
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)


def two(bm):
    ico2 = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)["verts"]
    bmesh.ops.translate(bm, verts=ico2, vec=(4, 0, 0))
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)


def wires(bm):
    grid(bm)
    bm.verts.ensure_lookup_table()
    a = bm.verts.new((2, 2, 1))
    b = bm.verts.new((2, 3, 1))
    bm.verts.ensure_lookup_table()
    bm.edges.new((bm.verts[0], a))
    bm.edges.new((a, b))


def fan(bm):
    """Repeated points and a triangle without area."""
    vs = [bm.verts.new(c) for c in ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0.5), (0, 1, 0.5), (2, 0, 0))]
    for f in ((0, 1, 2), (0, 2, 3), (0, 3, 4), (1, 5, 2)):
        bm.faces.new([vs[i] for i in f])


cases = [
    ("grid", grid, lambda c: abs(c.x) > 0.95, 1),
    ("tube", lambda bm: cylinder(bm, 12, 8, triangles=True), lambda c: c.z < 0.1 or c.z > 1.9, 3),
    ("ico", ico, lambda c: abs(c.z) > 0.93, 1),
    ("apart", two, lambda c: c.x < 0 or abs(c.x - 4) > 0.8, 2),
    ("free", two, lambda c: c.x < -0.5, 1),
    ("monkey", lambda bm: bmesh.ops.create_monkey(bm), lambda c: c.z > 0.8 or c.z < -0.8, 1),
    ("wires", wires, lambda c: abs(c.x) > 0.95, 1),
    ("fan", fan, lambda c: c.x == 0 or c.x == 2, 1),
]
for name, make, anchor, repeat in cases:
    clear()
    ob = build(name, make, r if name in ("grid", "tube", "wires") else None)
    me = ob.data
    w.tag("mesh")
    write_topology(w, me)
    ids = [v.index for v in me.vertices if anchor(v.co)]
    ob.vertex_groups.new(name="a").add(ids, 1.0, "REPLACE")
    w.tag("anchors")
    w.ints(ids)
    w.i(repeat)
    rest = [tuple(v.co) for v in me.vertices]
    md = ob.modifiers.new("d", "LAPLACIANDEFORM")
    md.vertex_group = "a"
    md.iterations = repeat
    bpy.ops.object.laplaciandeform_bind(modifier="d")
    assert md.is_bind
    for pose in (1, 2):
        ang = 0.7 * pose
        posed = list(rest)
        for i in ids:
            x, y, z = rest[i]
            s = ang * (1 if x + z > 0 else -0.5)
            posed[i] = (f32(x * math.cos(s) - z * math.sin(s)), f32(y + 0.2 * pose), f32(x * math.sin(s) + z * math.cos(s)))
        me.vertices.foreach_set("co", [c for p in posed for c in p])
        me.update()
        w.tag("pose")
        w.vecs(posed)
        # The modifier takes the triangles of the mesh as it is now, and quads may split the other way.
        me.calc_loop_triangles()
        w.ints([i for t in me.loop_triangles for i in t.vertices])
        w.vecs(evaluated(ob))
        print("CASE", name, len(me.vertices), pose, md.is_bind)
w.save()
