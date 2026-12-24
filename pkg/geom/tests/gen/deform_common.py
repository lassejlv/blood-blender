# SPDX-License-Identifier: GPL-3.0-or-later
"""Meshes shared by the deform_*.py scripts."""
import math

import bmesh
import bpy
from fix import f32


def clear():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)


def build(name, make, wobble=None):
    """An object from a function on a BMesh, active and selected."""
    bm = bmesh.new()
    make(bm)
    if wobble:
        for v in bm.verts:
            v.co = [f32(c + wobble.uniform(-0.04, 0.04)) for c in v.co]
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    activate(ob)
    return ob


def activate(ob):
    bpy.context.view_layer.update()
    for o in bpy.context.view_layer.objects:
        o.select_set(o == ob)
    bpy.context.view_layer.objects.active = ob


def write_topology(w, me):
    """Vertices, edges, faces as offsets, corners, corner edges, corner triangles."""
    me.calc_loop_triangles()
    w.vecs([v.co for v in me.vertices])
    w.ints([i for e in me.edges for i in e.vertices])
    w.ints([p.loop_start for p in me.polygons] + [len(me.loops)])
    w.ints([l.vertex_index for l in me.loops])
    w.ints([l.edge_index for l in me.loops])
    w.ints([i for t in me.loop_triangles for i in t.loops])


def evaluated(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    return [tuple(v.co) for v in ob.evaluated_get(dg).data.vertices]


def cylinder(bm, rings, segments, height=2.0, radius=0.3, triangles=False):
    """An open tube along Z."""
    rows = []
    for i in range(rings):
        z = height * i / (rings - 1)
        rows.append([bm.verts.new((radius * math.cos(2 * math.pi * k / segments), radius * math.sin(2 * math.pi * k / segments), z))
                     for k in range(segments)])
    for a, b in zip(rows, rows[1:]):
        for k in range(segments):
            n = (k + 1) % segments
            quad = (a[k], a[n], b[n], b[k])
            if triangles and k % 2:
                bm.faces.new((quad[0], quad[1], quad[2]))
                bm.faces.new((quad[0], quad[2], quad[3]))
            else:
                bm.faces.new(quad)
    return rows
