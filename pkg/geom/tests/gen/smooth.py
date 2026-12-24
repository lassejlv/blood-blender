# SPDX-License-Identifier: GPL-3.0-or-later
"""The Smooth, Corrective Smooth and Laplacian Smooth modifiers, and bmesh.ops.smooth_vert and
smooth_laplacian_vert, on small meshes. Writes smooth.txt and laplacian.txt.
~/blender/blender --background --python pkg/geom/tests/gen/smooth.py"""
import math
import os
import sys

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fixture, f32, rng  # noqa: E402

AXES = [(1, 1, 1), (1, 1, 1), (1, 0, 1), (0, 1, 0), (1, 1, 0)]


def shake(r, verts, by):
    return [tuple(f32(x + r.uniform(-by, by)) for x in v) for v in verts]


def from_ops(r, by, fill):
    bm = bmesh.new()
    fill(bm)
    bm.verts.index_update()
    out = [tuple(v.co) for v in bm.verts], [], [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return shake(r, out[0], by), out[1], out[2]


def meshes(r):
    yield "ball", from_ops(r, 0.08, lambda bm: bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0))
    yield "tube", from_ops(r, 0.05, lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=9, radius1=1, radius2=0.6, depth=2))
    n = 7
    grid = [(x * 0.4 - 1.2, y * 0.4 - 1.2, 0.0) for y in range(n) for x in range(n)]
    faces = [[y * n + x, y * n + x + 1, (y + 1) * n + x + 1, (y + 1) * n + x] for y in range(n - 1) for x in range(n - 1)]
    yield "open grid", (shake(r, grid, 0.12), [], [f for i, f in enumerate(faces) if i not in (14, 15, 21)])
    # A loose edge, a loose vertex, a pair of vertices at one place, a triangle without area, an
    # edge with three faces and a corner that goes straight on.
    v = shake(r, [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0.5, 0, 1), (0.5, -1, 0.2), (2, 0, 0), (3, 1, 0), (5, 5, 5)], 0.05)
    v += [v[2], (2.0, 2.0, 0.0), (3.0, 2.0, 0.0), (4.0, 2.0, 0.0), (3.0, 3.0, 0.5)]
    yield "bad", (v, [(6, 7), (2, 9)], [[0, 1, 2, 3], [0, 1, 4], [1, 0, 5], [10, 11, 12], [10, 11, 12, 13], [9, 3, 4]])
    yield "torus", from_torus(r, 8, 6)
    # So small that every vertex counts as being at an edge without length.
    yield "tiny", ([tuple(f32(x * 1e-6) for x in p) for p in shake(r, grid[:21], 0.1)], [], faces[:12])


def from_torus(r, a, b):
    verts = []
    for i in range(a):
        for j in range(b):
            u, w = 2 * math.pi * i / a, 2 * math.pi * j / b
            verts.append(((1 + 0.4 * math.cos(w)) * math.cos(u), (1 + 0.4 * math.cos(w)) * math.sin(u), 0.4 * math.sin(w)))
    faces = [[i * b + j, (i + 1) % a * b + j, (i + 1) % a * b + (j + 1) % b, i * b + (j + 1) % b] for i in range(a) for j in range(b)]
    return shake(r, verts, 0.04), [], faces


def evaluated(ob):
    return [v.co[:] for v in ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices]


def vecs(out, tag, vs):
    out.tag(tag)
    out.vecs(vs)


def set_axes(mod, axes):
    mod.use_x, mod.use_y, mod.use_z = [bool(a) for a in axes]


def bm_of(me, r, share):
    bm = bmesh.new()
    bm.from_mesh(me)
    for f in bm.faces:
        f.select_set(r.random() < share)
    return bm


def write_mesh(out, name, me, weights):
    out.tag("mesh")
    out.tag(name.replace(" ", "_"))
    out.vecs([v.co for v in me.vertices])
    out.ints([v for e in me.edges for v in e.vertices])
    out.ints([p.loop_start for p in me.polygons] + [len(me.loops)])
    out.ints([l.vertex_index for l in me.loops])
    out.ints([l.edge_index for l in me.loops])
    out.i(len(weights))
    out.f(*weights)


def smooth_cases(out, r, ob, group):
    for k in range(4):
        mod = ob.modifiers.new("s", 'SMOOTH')
        mod.factor, mod.iterations = f32(r.choice([0.5, 1.0, r.uniform(-1, 2)])), [1, 3, 5, 2][k]
        set_axes(mod, AXES[k + 1])
        if k % 2:
            mod.vertex_group, mod.invert_vertex_group = group, k == 3
        out.tag("smooth")
        out.i(k if k % 2 else 0, mod.iterations, *AXES[k + 1])
        out.f(mod.factor)
        out.vecs(evaluated(ob))
        ob.modifiers.clear()


def corrective_cases(out, r, ob, group):
    for k in range(6):
        twist = ob.modifiers.new("t", 'SIMPLE_DEFORM')
        twist.deform_method, twist.angle, twist.deform_axis = 'TWIST', 1.2, 'XYZ'[k % 3]
        now = evaluated(ob)
        mod = ob.modifiers.new("c", 'CORRECTIVE_SMOOTH')
        mod.factor, mod.iterations = f32([0.5, 0.9, r.uniform(0, 1)][k % 3]), [5, 1, 8, 3, 5, 20][k]
        mod.smooth_type = ['SIMPLE', 'LENGTH_WEIGHTED'][k % 2]
        mod.scale = f32([1.0, 1.0, 0.6, 1.5, 1.0, 1.0][k])
        mod.use_pin_boundary = k in (1, 2, 4)
        mod.use_only_smooth = k == 4
        if k in (2, 3):
            mod.vertex_group, mod.invert_vertex_group = group, k == 3
        out.tag("corrective")
        out.i([0, 0, 1, 3, 0, 0][k], mod.iterations, k % 2, mod.use_pin_boundary, mod.use_only_smooth)
        out.f(mod.factor, mod.scale)
        out.vecs(now)
        out.vecs(evaluated(ob))
        ob.modifiers.clear()


def smooth_vert_cases(out, r, me):
    for k in range(3):
        bm = bm_of(me, r, 1.0)
        pick = [k == 0 or r.random() < 0.6 for _ in bm.verts]
        clip, axes = [(0, 0, 0), (1, 0, 1), (1, 1, 1)][k], AXES[k + 1]
        factor, dist = f32([0.5, 1.0, 0.3][k]), f32(0.2)
        bmesh.ops.smooth_vert(
            bm, verts=[v for v, p in zip(bm.verts, pick) if p], factor=factor, clip_dist=dist,
            mirror_clip_x=clip[0], mirror_clip_y=clip[1], mirror_clip_z=clip[2],
            use_axis_x=axes[0], use_axis_y=axes[1], use_axis_z=axes[2])
        out.tag("smooth_vert")
        out.ints([int(p) for p in pick])
        out.i(*clip, *axes)
        out.f(factor, dist)
        out.vecs([v.co for v in bm.verts])
        bm.free()


def laplacian_cases(out, r, ob, group):
    for k in range(6):
        mod = ob.modifiers.new("l", 'LAPLACIANSMOOTH')
        mod.lambda_factor = f32([0.01, 0.5, 2.0, -0.05, 0.3, 1.0][k])
        mod.lambda_border = f32([0.01, 0.2, 0.0, 0.1, -0.1, 0.5][k])
        mod.iterations = [1, 2, 1, 1, 3, 2][k]
        mod.use_normalized, mod.use_volume_preserve = k not in (2, 5), k % 2 == 0
        axes = AXES[[0, 0, 2, 4, 0, 1][k]]
        set_axes(mod, axes)
        if k in (1, 4):
            mod.vertex_group, mod.invert_vertex_group = group, k == 4
        out.tag("laplacian")
        out.i([0, 1, 0, 0, 3, 0][k], mod.iterations, *axes, mod.use_normalized, mod.use_volume_preserve)
        out.f(mod.lambda_factor, mod.lambda_border)
        out.vecs(evaluated(ob))
        ob.modifiers.clear()


def smooth_laplacian_vert_cases(out, r, me):
    for k in range(4):
        bm = bm_of(me, r, [1.0, 0.7, 1.0, 0.7][k])
        # Edit mode hands over the selected vertices; the operator takes any.
        pick = [v.select if k < 3 else r.random() < 0.7 for v in bm.verts]
        axes, keep = AXES[[0, 0, 2, 0][k]], k % 2 == 0
        factor, border = f32([0.0001, 0.02, 0.5, 0.05][k]), f32([0.00005, 0.1, 0.2, 0.05][k])
        bmesh.ops.smooth_laplacian_vert(
            bm, verts=[v for v, p in zip(bm.verts, pick) if p], lambda_factor=factor, lambda_border=border,
            use_x=axes[0], use_y=axes[1], use_z=axes[2], preserve_volume=keep)
        out.tag("laplacian_vert")
        out.ints([int(p) for p in pick])
        out.ints([int(e.select) for e in bm.edges])
        out.ints([int(f.select) for f in bm.faces])
        out.i(*axes, keep)
        out.f(factor, border)
        out.vecs([v.co for v in bm.verts])
        bm.free()


def main():
    r = rng(11)
    a = Fixture("smooth.txt", "Smooth and Corrective Smooth modifiers, bmesh.ops.smooth_vert")
    b = Fixture("laplacian.txt", "Laplacian Smooth modifier, bmesh.ops.smooth_laplacian_vert")
    for name, (verts, edges, faces) in meshes(r):
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, edges, faces)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        group = ob.vertex_groups.new(name="g")
        weights = [r.choice([0, 1024, r.randrange(1025)]) / 1024 for _ in verts]
        for i, w in enumerate(weights):
            if w > 0:
                group.add([i], w, 'REPLACE')
        for out in (a, b):
            write_mesh(out, name, me, weights)
        smooth_cases(a, r, ob, "g")
        corrective_cases(a, r, ob, "g")
        smooth_vert_cases(a, r, me)
        laplacian_cases(b, r, ob, "g")
        smooth_laplacian_vert_cases(b, r, me)
    a.save()
    b.save()


main()
