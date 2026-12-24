# SPDX-License-Identifier: GPL-3.0-or-later
"""~/blender/blender --background --python pkg/geom/tests/gen/weld.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
from fix import Fixture, f32, rng, vec

w = Fixture("weld.txt", "The Merge by Distance node on meshes and point clouds, with attributes on every domain")
r = rng(17)


def group(mode, points):
    g = bpy.data.node_groups.new("g", "GeometryNodeTree")
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n = g.nodes
    i, o, m = n.new("NodeGroupInput"), n.new("NodeGroupOutput"), n.new("GeometryNodeMergeByDistance")
    sel = n.new("GeometryNodeInputNamedAttribute")
    sel.data_type = "BOOLEAN"
    sel.inputs["Name"].default_value = "sel"
    m.inputs["Mode"].default_value = mode
    g.links.new(sel.outputs[0], m.inputs["Selection"])
    last = i.outputs[0]
    if points:
        p = n.new("GeometryNodeMeshToPoints")
        g.links.new(last, p.inputs[0])
        last = p.outputs[0]
    g.links.new(last, m.inputs[0])
    last = m.outputs[0]
    if points:
        v = n.new("GeometryNodePointsToVertices")
        g.links.new(last, v.inputs[0])
        last = v.outputs[0]
    g.links.new(last, o.inputs[0])
    return g, m


groups = {(mode, points): group(mode, points) for mode, points in (("All", False), ("Connected", False), ("All", True))}


def soup(n, faces, grid):
    v = [tuple(float(r.randrange(grid)) for _ in range(3)) if grid else vec(r) for _ in range(n)]
    f = [tuple(r.sample(range(n), r.choice((3, 4, 5, 6, 8)))) for _ in range(faces)]
    return v, f


def prim(make, times):
    bm = bmesh.new()
    for k in range(times):
        made = make(bm)["verts"]
        bmesh.ops.translate(bm, verts=made, vec=(k * 2.0, 0, 0))
    bm.verts.index_update()
    out = [tuple(x.co) for x in bm.verts], [tuple(l.index for l in f.verts) for f in bm.faces]
    bm.free()
    return out


def flower():  # a face that comes back to its middle, so that welding splits it
    v, f = [], []
    for k in range(4):
        for p in ((0, 0), (1, 0), (1.5, 1), (0.5, 1.5)):
            c, s = ((1, 0), (0, 1), (-1, 0), (0, -1))[k]
            v.append((p[0] * c - p[1] * s, p[0] * s + p[1] * c, 0.0))
    return v + [(5, 5, 5)], [tuple(range(16))]


def eight():
    return [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 0, 0.001), (-1, 0, 0), (-1, -1, 0), (0, 0, 0.002), (3, 0, 0)], [(0, 1, 2, 3, 4, 5), (0, 1, 2, 6), (6, 2, 1)]


cases = [
    (prim(lambda bm: bmesh.ops.create_cube(bm, size=2.0), 3), 0.01),
    (prim(lambda bm: bmesh.ops.create_grid(bm, x_segments=5, y_segments=5, size=1.0), 3), 0.01),
    (prim(lambda bm: bmesh.ops.create_grid(bm, x_segments=6, y_segments=6, size=1.0), 1), 0.35),
    (prim(lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=9, v_segments=6, radius=1.0), 1), 0.3),
    (flower(), 0.01), (eight(), 0.01), (soup(40, 30, 3), 0.1), (soup(60, 60, 4), 1.0), (soup(80, 60, 0), 0.35),
    (soup(30, 40, 2), 0.5), (soup(120, 60, 4), 0.1), (soup(12, 0, 2), 0.5), (soup(20, 9, 0), 0.0), (soup(20, 9, 2), 9.0),
]


def layout(m):
    w.vecs([tuple(v.co) for v in m.vertices])
    w.i(len(m.edges))
    for e in m.edges:
        w.i(*e.vertices)
    w.i(len(m.polygons))
    for p in m.polygons:
        w.i(p.loop_total)
    w.i(len(m.loops))
    for x in m.loops:
        w.i(x.vertex_index, x.edge_index)


def attributes(m, names):
    for name in names:
        a = m.attributes[name]
        w.i(len(a.data))
        for x in a.data:
            if a.data_type == "FLOAT2":
                w.f(*x.vector)
            elif a.data_type == "FLOAT":
                w.f(x.value)
            else:
                w.i(int(x.value))


def kinds(m):
    for name, kind, domain in (("p_f", "FLOAT", "POINT"), ("p_b", "BOOLEAN", "POINT"), ("p_i", "INT", "POINT"),
                               ("e_i", "INT", "EDGE"), ("c_uv", "FLOAT2", "CORNER"), ("f_i", "INT", "FACE")):
        a = m.attributes.new(name, kind, domain)
        for x in a.data:
            if kind == "FLOAT":
                x.value = r.uniform(-1, 1)
            elif kind == "FLOAT2":
                x.vector = vec(r, 1.0, 2)
            elif kind == "BOOLEAN":
                x.value = r.random() < 0.3
            else:
                x.value = r.randrange(-1000, 1000)


NAMES = ("p_f", "p_b", "p_i", "e_i", "c_uv", "f_i")
for k, ((v, f), dist) in enumerate(cases):
    m = bpy.data.meshes.new("m")
    m.from_pydata(v, [], f)
    kinds(m)
    s = m.attributes.new("sel", "BOOLEAN", "POINT")
    for x in s.data:
        x.value = k % 3 != 2 or r.random() < 0.7
    ob = bpy.data.objects.new("o", m)
    bpy.context.collection.objects.link(ob)
    w.tag("mesh")
    w.f(dist)
    layout(m)
    attributes(m, NAMES + ("sel",))
    mod = ob.modifiers.new("g", "NODES")
    for (mode, points), (g, node) in groups.items():
        node.inputs["Distance"].default_value = dist
        mod.node_group = g
        dg = bpy.context.evaluated_depsgraph_get()
        out = ob.evaluated_get(dg).to_mesh()
        w.tag("points" if points else mode)
        if points:
            w.vecs([tuple(x.co) for x in out.vertices])
            attributes(out, ("p_f", "p_b", "p_i"))
        else:
            layout(out)
            attributes(out, NAMES)
        ob.evaluated_get(dg).to_mesh_clear()
    bpy.data.objects.remove(ob)
w.tag("end")
w.save()
