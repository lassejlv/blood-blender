# SPDX-License-Identifier: GPL-3.0-or-later
"""Records shape keys on meshes, lattices and curves, relative and absolute, and what Blender makes of them."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from common import dump
from mathutils import Vector

random.seed(6)
from armature_rig import clear, evaluated, new_object, u, vec

KINDS = ["KEY_LINEAR", "KEY_CARDINAL", "KEY_BSPLINE", "KEY_CATMULL_ROM"]


def make(kind):
    if kind == "mesh":
        data = bpy.data.meshes.new("m")
        data.from_pydata([vec(2) for _ in range(12)], [], [])
    elif kind == "lattice":
        data = bpy.data.lattices.new("l")
        data.points_u, data.points_v, data.points_w = 3, 2, 2
    else:
        data = bpy.data.curves.new("c", "CURVE")
        data.dimensions = "3D"
        s = data.splines.new("BEZIER")
        s.bezier_points.add(2)
        for p in s.bezier_points:
            p.handle_left_type = p.handle_right_type = "FREE"
            p.co, p.handle_left, p.handle_right = vec(), vec(), vec()
        s = data.splines.new("POLY")
        s.points.add(2)
        for p in s.points:
            p.co = vec() + [1]
    return new_object(kind, data)


def triples(points):
    r = []
    for p in points:
        if hasattr(p, "handle_left"):
            r += [*p.handle_left, *p.co, *p.handle_right, p.tilt, p.radius, 0.0]
        elif hasattr(p, "tilt"):
            r += [*list(p.co)[:3], p.tilt, p.radius, 0.0]
        else:
            r += list(p.co)
    return r


def final(ob, kind):
    got = evaluated(ob)
    if kind == "mesh":
        return [x for v in got.data.vertices for x in v.co]
    if kind == "lattice":
        return [x for p in got.data.points for x in p.co_deform]
    curve = got.to_curve(bpy.context.evaluated_depsgraph_get(), apply_modifiers=True)
    r = [x for s in curve.splines for x in triples(s.bezier_points if s.type == "BEZIER" else s.points)]
    got.to_curve_clear()
    return r


cases = []
for n in range(18):
    clear()
    kind = ["mesh", "lattice", "curve"][n % 3]
    ob = make(kind)
    relative = n < 9
    count = 2 if n in (12, 13) else 6
    group = {}
    if kind != "curve":
        g = ob.vertex_groups.new(name="g")
        for i in range(12):
            if u(0, 1) < 0.7:
                g.add([i], u(0, 1), "REPLACE")
    ob.shape_key_add(name="Basis")
    keys = ob.data.shape_keys
    keys.use_relative = relative
    order = [0]
    for k in range(1, count):
        if not relative:
            keys.eval_time = random.choice([10, 20, 35, 47, 80, 3]) + k
        kb = ob.shape_key_add(name="K%d" % k, from_mix=False)
        for p in kb.data:
            p.co = vec(2, len(p.co)) if len(p.co) == 3 else vec(2) + [1]
            if hasattr(p, "handle_left"):
                p.handle_left, p.handle_right = vec(2), vec(2)
            if hasattr(p, "tilt"):
                p.tilt, p.radius = u(-1, 1), u(0, 2)
    blocks = keys.key_blocks
    for k, kb in enumerate(blocks):
        kb.slider_min, kb.slider_max = random.choice([(0, 1), (-2, 3), (0.2, 0.5)])
        kb.value = u(-1, 2) if k % 4 != 3 else 0
        kb.relative_key = blocks[random.randrange(k)] if k > 1 and u(0, 1) < 0.6 else blocks[0]
        kb.interpolation = random.choice(KINDS) if n % 2 else KINDS[n // 2 % 4]
        kb.mute = k == 4 and n % 2 == 0
        if kind != "curve" and u(0, 1) < 0.5:
            kb.vertex_group = "g"
    weights = [0.0] * 12
    if kind != "curve":
        source = ob.data.vertices if kind == "mesh" else ob.data.points
        for i, v in enumerate(source):
            for e in v.groups:
                weights[i] = e.weight
    stored = [{"points": triples(kb.data), "value": kb.value, "relative_to": blocks.find(kb.relative_key.name), "mute": kb.mute,
               "weighted": kb.vertex_group == "g", "pos": kb.frame / 100, "frame": kb.frame, "kind": KINDS.index(kb.interpolation)} for kb in blocks]
    results = []
    last = blocks[-1].frame
    times = [0.0] if relative else [0.0, blocks[0].frame, blocks[1].frame, last, last + 10] + [u(blocks[0].frame, last) for _ in range(9)]
    for t in times:
        keys.eval_time = t
        results.append({"time": keys.eval_time, "only": -1, "out": final(ob, kind)})
    ob.show_only_shape_key = True
    for only in range(count):
        ob.active_shape_key_index = only
        results.append({"time": keys.eval_time, "only": only, "out": final(ob, kind)})
    cases.append({"relative": relative, "weights": weights, "keys": stored, "results": results})
dump("shapekey.json", cases)
