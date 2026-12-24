# SPDX-License-Identifier: GPL-3.0-or-later
"""Records the weights Parent > With Automatic Weights and With Envelope Weights give, with and without X mirror."""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
from common import dump, flat
from mathutils import Matrix, Vector

random.seed(7)
from armature_rig import *


def rig_of(chains):
    ob = new_object("rig", bpy.data.armatures.new("rig"))
    eb = edit(ob)
    for name, points, segments in chains:
        parent = None
        for i in range(len(points) - 1):
            b = eb.new("%s%s" % (name.replace("#", str(i)), "") if "#" in name else "%s%d" % (name, i))
            b.head, b.tail = points[i], points[i + 1]
            b.parent, b.use_connect = parent, parent is not None
            b.bbone_segments = segments
            b.bbone_curveinx = 0.05 if segments > 1 else 0
            b.envelope_distance, b.head_radius, b.tail_radius = u(0.05, 0.3), u(0.05, 0.3), u(0.05, 0.3)
            parent = b
    done()
    return ob


def mesh_of(build):
    bm = bmesh.new()
    build(bm)
    data = bpy.data.meshes.new("skin")
    bm.to_mesh(data)
    bm.free()
    return new_object("skin", data)


def tube(bm, a, b, radius, rings, sides=8, caps=True):
    a, b = Vector(a), Vector(b)
    turn = (b - a).to_track_quat("Z", "X")
    loops = []
    for r in range(rings + 1):
        c = a.lerp(b, r / rings)
        s = radius * (1 + 0.15 * math.sin(r))
        loops.append([bm.verts.new(c + turn @ Vector((math.cos(k * 2 * math.pi / sides) * s, math.sin(k * 2 * math.pi / sides) * s, 0))) for k in range(sides)])
    for p, q in zip(loops, loops[1:]):
        for k in range(sides):
            bm.faces.new((p[k], p[(k + 1) % sides], q[(k + 1) % sides], q[k]))
    if caps:
        bm.faces.new(loops[0][::-1])
        bm.faces.new(loops[-1])


def box(bm, at, size):
    bmesh.ops.create_cube(bm, size=size, matrix=Matrix.Translation(at))


def body(bm):
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((0.8, 0.5, 1.4, 1)))
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=5, use_grid_fill=True)
    for s in (1, -1):
        tube(bm, (s * 0.35, 0, 0.5), (s * 1.6, 0, 0.45), 0.12, 9)
        tube(bm, (s * 0.2, 0, -0.6), (s * 0.25, 0, -1.9), 0.15, 9)


def monkey(bm):
    bmesh.ops.create_monkey(bm)


def sheet(bm):
    bmesh.ops.create_grid(bm, x_segments=12, y_segments=8, size=1)
    for v in bm.verts:
        v.co.z = 0.2 * math.sin(3 * v.co.x)


def ball(bm):
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.1, matrix=Matrix.Translation((0.9, 0, 1.5)))


def speck(bm):
    bm.faces.new([bm.verts.new((0.9, 0, 1.5)) for _ in range(3)])


LIMB = [("limb", [(0, 0, 0), (0.05, 0, 1), (0, 0.05, 2), (0, 0, 3)], 1)]
BODY = [("spine", [(0, 0, -0.6), (0, 0, 0), (0, 0, 0.7)], 1), ("arm#.L", [(0.3, 0, 0.5), (0.9, 0, 0.47), (1.6, 0, 0.45)], 1), ("arm#.R", [(-0.3, 0, 0.5), (-0.9, 0, 0.47), (-1.6, 0, 0.45)], 1),
        ("leg#.L", [(0.2, 0, -0.6), (0.22, 0, -1.2), (0.25, 0, -1.9)], 1), ("leg#.R", [(-0.2, 0, -0.6), (-0.22, 0, -1.2), (-0.25, 0, -1.9)], 1)]


def limb_with(*more):
    def build(bm):
        tube(bm, (0, 0, 0), (0, 0, 3), 0.3, 14)
        for f in more:
            f(bm)
    return build


SCENES = [
    ("limb", limb_with(), LIMB, {}),
    ("body", body, BODY, {}),
    ("body moved", body, BODY, {"rig": True}),
    ("monkey", monkey, [("head", [(0, 0, -0.8), (0, 0, 0), (0, -0.2, 0.7)], 1), ("ear", [(0.6, 0, 0.1), (1.2, 0.1, 0.3)], 1)], {}),
    ("curved", limb_with(), [("limb", [(0, 0, 0), (0, 0, 1.4), (0, 0, 3)], 5)], {}),
    ("sheet", sheet, [("up", [(-0.8, 0, 0.3), (0, 0, 0.5), (0.9, 0.2, 0.1)], 1)], {}),
    ("box behind", limb_with(lambda bm: box(bm, (1.5, 0, 1.5), 0.3)), LIMB, {}),
    ("box hidden", limb_with(lambda bm: box(bm, (0.9, 0, 1.5), 0.2), lambda bm: box(bm, (0.9, 0, 1.5), 0.5)), LIMB, {}),
    ("ball hidden", limb_with(ball, lambda bm: box(bm, (0.9, 0, 1.5), 0.5)), LIMB, {}),
    ("speck hidden", limb_with(speck, lambda bm: box(bm, (0.9, 0, 1.5), 0.5)), LIMB, {}),
    ("loose point", limb_with(lambda bm: bm.verts.new((1, 1, 1))), LIMB, {}),
    ("body mirrored", body, BODY, {"paint": "AUTOMATIC"}),
    ("curved mirrored", body, [(n, p, 3) for n, p, _ in BODY], {"paint": "AUTOMATIC"}),
    ("body envelopes", body, BODY, {"envelope": True, "rig": True}),
    ("envelopes mirrored", body, BODY, {"paint": "ENVELOPES"}),
]

cases = []
for name, build, chains, options in SCENES:
    clear()
    rig = rig_of(chains)
    skin = mesh_of(build)
    if options.get("rig"):
        m = Matrix.LocRotScale(Vector((1, 2, 3)), Matrix.Rotation(0.7, 3, "Y"), Vector((1.5, 1.5, 1.5)))
        rig.matrix_world, skin.matrix_world = m, m @ Matrix.Rotation(0.02, 4, "Z")
        bpy.context.view_layer.update()
    selected = [True] * len(rig.data.bones)
    bpy.ops.object.select_all(action="DESELECT")
    error = ""
    if "paint" in options:
        mod = skin.modifiers.new("Armature", "ARMATURE")
        mod.object = rig
        skin.data.use_mirror_x = True
        rig.select_set(True)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="POSE")
        for i, p in enumerate(rig.pose.bones):
            selected[i] = p.select = not p.name.endswith(".R") and p.name != "leg0.L"
        skin.select_set(True)
        bpy.context.view_layer.objects.active = skin
        for b in rig.data.bones:
            skin.vertex_groups.new(name=b.name)
        bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
        bpy.ops.paint.weight_from_bones(type=options["paint"])
        bpy.ops.object.mode_set(mode="OBJECT")
    else:
        skin.select_set(True)
        rig.select_set(True)
        bpy.context.view_layer.objects.active = rig
        try:
            bpy.ops.object.parent_set(type="ARMATURE_ENVELOPE" if options.get("envelope") else "ARMATURE_AUTO")
        except RuntimeError as e:
            error = str(e)
    names = [b.name for b in rig.data.bones]
    offsets, groups, weights = [0], [], []
    for v in skin.data.vertices:
        for g, w in sorted((names.index(skin.vertex_groups[g.group].name), g.weight) for g in v.groups):
            groups.append(g)
            weights.append(w)
        offsets.append(len(groups))
    print(name, len(skin.data.vertices), "points", len(weights), "weights", error)
    skin.data.calc_loop_triangles()
    cases.append({"name": name, "bones": bones(rig.data), "rig_world": flat(rig.matrix_world), "world": flat(skin.matrix_world), "envelope": "envelope" in options or options.get("paint") == "ENVELOPES",
                  "mirror": "paint" in options, "selected": selected, "co": [x for v in skin.data.vertices for x in v.co],
                  "tris": [i for t in skin.data.loop_triangles for i in t.vertices], "offsets": offsets, "groups": groups, "weights": weights})
dump("heat.json", cases)
