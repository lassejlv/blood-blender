# SPDX-License-Identifier: GPL-3.0-or-later
"""~/blender/blender --background --python pkg/geom/tests/gen/hull_3d.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
from fix import Fixture, f32, rng, vec

w = Fixture("hull_3d_node.txt", "The Convex Hull node's mesh, and the triangles of bmesh.ops.convex_hull")
r = rng(41)
g = bpy.data.node_groups.new("g", "GeometryNodeTree")
g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
i, o, h = g.nodes.new("NodeGroupInput"), g.nodes.new("NodeGroupOutput"), g.nodes.new("GeometryNodeConvexHull")
g.links.new(i.outputs[0], h.inputs[0])
g.links.new(h.outputs[0], o.inputs[0])


def cloud(kind, n):
    if kind == 0:
        return [vec(r) for _ in range(n)]
    if kind == 1:
        return [tuple(float(r.randrange(3)) for _ in range(3)) for _ in range(n)]
    if kind == 2:
        return [vec(r)[:2] + (0.0,) for _ in range(n)]
    if kind == 3:
        return [(f32(k * 0.1), 0.0, 0.0) for k in range(n)]
    return [tuple(f32(x * 1e-22) for x in vec(r)) for _ in range(n)]


def monkey():
    bm = bmesh.new()
    bmesh.ops.create_monkey(bm)
    out = [tuple(v.co) for v in bm.verts]
    bm.free()
    return out


for pts in [cloud(k, n) for k in range(5) for n in (1, 2, 3, 4, 6, 15, 90)] + [monkey()]:
    m = bpy.data.meshes.new("m")
    m.from_pydata(pts, [], [])
    ob = bpy.data.objects.new("o", m)
    bpy.context.collection.objects.link(ob)
    ob.modifiers.new("g", "NODES").node_group = g
    out = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    w.tag("cloud")
    w.vecs(pts)
    w.vecs([tuple(v.co) for v in out.vertices])
    w.ints([x for e in out.edges for x in e.vertices])
    w.ints([p.loop_total for p in out.polygons])
    w.ints([l.vertex_index for l in out.loops])
    w.ints([l.edge_index for l in out.loops])
    bm = bmesh.new()
    bm.from_mesh(m)
    if len(pts) >= 3:
        bmesh.ops.convex_hull(bm, input=bm.verts[:])
    bm.verts.index_update()
    w.ints([l.vert.index for f in bm.faces for l in f.loops])
    bm.free()
    bpy.data.objects.remove(ob)
w.tag("end")
w.save()
