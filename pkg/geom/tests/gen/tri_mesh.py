# SPDX-License-Identifier: GPL-3.0-or-later
"""Mesh.loop_triangles, geometry nodes' Triangulate with every method and selections, the
Triangulate modifier, and bmesh.ops.triangulate with every method, on the same meshes.
~/blender/blender --background --python pkg/geom/tests/gen/tri_mesh.py"""
import os
import sys

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fix  # noqa: E402
import tri_tess  # noqa: E402

QUAD = ['BEAUTY', 'FIXED', 'ALTERNATE', 'SHORT_EDGE', 'LONG_EDGE']
QUAD_NODE = ['Beauty', 'Fixed', 'Fixed Alternate', 'Shortest Diagonal', 'Longest Diagonal']
NGON = ['BEAUTY', 'EAR_CLIP']
NGON_NODE = ['Beauty', 'Clip']


def node_group():
    g = bpy.data.node_groups.new("tri", 'GeometryNodeTree')
    g.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    g.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    i, o = g.nodes.new('NodeGroupInput'), g.nodes.new('NodeGroupOutput')
    t = g.nodes.new('GeometryNodeTriangulate')
    a = g.nodes.new('GeometryNodeInputNamedAttribute')
    a.data_type = 'BOOLEAN'
    a.inputs['Name'].default_value = "pick"
    g.links.new(i.outputs[0], t.inputs['Mesh'])
    g.links.new(a.outputs['Attribute'], t.inputs['Selection'])
    g.links.new(t.outputs['Mesh'], o.inputs[0])
    return g, t


def write_mesh(out, me, tag):
    out.tag(tag)
    out.ints([p.loop_start for p in me.polygons] + [len(me.loops)])
    out.ints([l.vertex_index for l in me.loops])
    out.ints([l.edge_index for l in me.loops])
    out.ints([v for e in me.edges for v in e.vertices])


def write_attrs(out, me):
    out.ints([d.value for d in me.attributes["face"].data])
    out.ints([d.value for d in me.attributes["corner"].data])


def bm_triangulate(out, me, quad, ngon):
    bm = bmesh.new()
    bm.from_mesh(me)
    layer = bm.faces.layers.int["face"]
    res = bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method=quad, ngon_method=ngon)
    bm.verts.index_update()
    bm.faces.index_update()
    corner = bm.loops.layers.int["corner"]
    out.tag("bmesh")
    out.ints([v.index for f in bm.faces for v in f.verts])
    out.ints([f[layer] for f in bm.faces])
    out.ints([l[corner] for f in bm.faces for l in f.loops])
    out.ints(sorted(f.index for f in res["face_map_double"].keys()))
    bm.free()


def main():
    r = fix.rng(5)
    out = fix.Fixture("tri_mesh.txt", "Meshes, their loop triangles, and what each way to triangulate makes of them")
    scene = bpy.context.scene
    group, node = node_group()
    cases = tri_tess.meshes(r)
    for c, (verts, faces) in enumerate(cases):
        me = bpy.data.meshes.new("m")
        me.from_pydata(verts, [], faces)
        n = len(me.polygons)
        pick = [c % 3 != 0 or r.random() < 0.6 for _ in range(n)]
        me.attributes.new("face", 'INT', 'FACE').data.foreach_set("value", list(range(n)))
        me.attributes.new("corner", 'INT', 'CORNER').data.foreach_set("value", list(range(len(me.loops))))
        me.attributes.new("pick", 'BOOLEAN', 'FACE').data.foreach_set("value", pick)
        write_mesh(out, me, "mesh")
        out.vecs([v.co for v in me.vertices])
        out.ints(pick)
        me.calc_loop_triangles()
        out.ints([l for t in me.loop_triangles for l in t.loops])
        out.ints([v for t in me.loop_triangles for v in t.vertices])
        out.ints([t.polygon_index for t in me.loop_triangles])

        ob = bpy.data.objects.new("o", me)
        scene.collection.objects.link(ob)
        mod = ob.modifiers.new("n", 'NODES')
        mod.node_group = group
        methods = [(q, g) for q in range(5) for g in range(2)]
        for q, g in methods if c % 2 else methods[c % 5::5] + [(1, 1)]:
            node.inputs['Quad Method'].default_value = QUAD_NODE[q]
            node.inputs['N-gon Method'].default_value = NGON_NODE[g]
            dg = bpy.context.evaluated_depsgraph_get()
            ev = ob.evaluated_get(dg).data
            write_mesh(out, ev, "node")
            out.i(q, g)
            write_attrs(out, ev)
        out.tag("end")
        mod.node_group = None
        ob.modifiers.clear()
        for q, g in [(r.randrange(5), r.randrange(2)) for _ in range(2)]:
            mod = ob.modifiers.new("t", 'TRIANGULATE')
            mod.quad_method = ['BEAUTY', 'FIXED', 'FIXED_ALTERNATE', 'SHORTEST_DIAGONAL', 'LONGEST_DIAGONAL'][q]
            mod.ngon_method = ['BEAUTY', 'CLIP'][g]
            mod.min_vertices = r.choice([4, 4, 5, 6])
            ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            write_mesh(out, ev, "modifier")
            out.i(q, g, mod.min_vertices)
            write_attrs(out, ev)
            ob.modifiers.clear()
        for q in range(5):
            g = r.randrange(2)
            bm_triangulate(out, me, QUAD[q], NGON[g])
            out.i(q, g)
        bpy.data.objects.remove(ob)
    out.save()


main()
