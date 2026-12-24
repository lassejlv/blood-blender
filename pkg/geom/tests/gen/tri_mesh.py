# SPDX-License-Identifier: GPL-3.0-or-later
"""Geometry nodes' Triangulate with every method and selections, the Triangulate modifier, and
bmesh.ops.triangulate with every method, on the meshes of tri_tess.py.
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
MODIFIER = ['BEAUTY', 'FIXED', 'FIXED_ALTERNATE', 'SHORTEST_DIAGONAL', 'LONGEST_DIAGONAL']
NGON_MODIFIER = ['BEAUTY', 'CLIP']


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


def write_tail(out, me, count):
    """The edges of the corners, and the edges after the first `count`, which the source has."""
    out.ints([l.edge_index for l in me.loops])
    out.i(len(me.edges))
    out.ints([v for e in me.edges[count:] for v in e.vertices])


def write_mesh(out, me, tag, count):
    out.tag(tag)
    out.ints([p.loop_start for p in me.polygons] + [len(me.loops)])
    out.ints([d.value for d in me.attributes["face"].data])
    out.ints([d.value for d in me.attributes["corner"].data])
    write_tail(out, me, count)


def bm_triangulate(out, me, quad, ngon):
    count = len(me.edges)
    bm = bmesh.new()
    bm.from_mesh(me)
    pick = bm.faces.layers.bool["pick"]
    res = bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if f[pick]], quad_method=quad, ngon_method=ngon)
    bm.faces.index_update()
    doubles = sorted(f.index for f in res["face_map_double"].keys())
    done = bpy.data.meshes.new("b")
    bm.to_mesh(done)
    bm.free()
    write_mesh(out, done, "bmesh", count)
    out.ints(doubles)
    bpy.data.meshes.remove(done)


def main():
    r = fix.rng(5)
    out = fix.Fixture("tri_mesh.txt", "Meshes, and what the Triangulate node and modifier and bmesh.ops.triangulate make of them")
    scene = bpy.context.scene
    group, node = node_group()
    for c, (verts, faces) in enumerate(tri_tess.meshes(r)):
        me = bpy.data.meshes.new("m")
        # A loose edge that may later be a diagonal, too.
        loose = [(faces[0][2], faces[0][0])] if c % 4 == 1 and faces else []
        me.from_pydata(verts, loose, faces)
        n = len(me.polygons)
        pick = [c % 3 != 0 or r.random() < 0.6 for _ in range(n)]
        me.attributes.new("face", 'INT', 'FACE').data.foreach_set("value", list(range(n)))
        me.attributes.new("corner", 'INT', 'CORNER').data.foreach_set("value", list(range(len(me.loops))))
        me.attributes.new("pick", 'BOOLEAN', 'FACE').data.foreach_set("value", pick)
        out.tag("mesh")
        out.ints([p.loop_start for p in me.polygons] + [len(me.loops)])
        out.ints([l.vertex_index for l in me.loops])
        out.ints([l.edge_index for l in me.loops])
        out.ints([v for e in me.edges for v in e.vertices])
        out.vecs([v.co for v in me.vertices])
        out.ints(pick)

        ob = bpy.data.objects.new("o", me)
        scene.collection.objects.link(ob)
        mod = ob.modifiers.new("n", 'NODES')
        mod.node_group = group
        for k in range(3):
            q, g = (c + k * 2) % 5, (c + k) % 2
            node.inputs['Quad Method'].default_value = QUAD_NODE[q]
            node.inputs['N-gon Method'].default_value = NGON_NODE[g]
            ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            write_mesh(out, ev, "node", len(me.edges))
            out.i(q, g)
        ob.modifiers.clear()
        for k in range(2):
            q, g = (c + k * 3 + 1) % 5, (c + k) % 2
            mod = ob.modifiers.new("t", 'TRIANGULATE')
            mod.quad_method = MODIFIER[q]
            mod.ngon_method = NGON_MODIFIER[g]
            mod.min_vertices = r.choice([4, 4, 5, 6])
            ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            write_mesh(out, ev, "modifier", len(me.edges))
            out.i(q, g, mod.min_vertices)
            ob.modifiers.clear()
        for k in range(2):
            q, g = (c + k * 2) % 5, (c + k + 1) % 2
            bm_triangulate(out, me, QUAD[q], NGON[g])
            out.i(q, g)
        bpy.data.objects.remove(ob)
    out.save()


main()
