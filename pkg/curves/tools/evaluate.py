# SPDX-License-Identifier: GPL-3.0-or-later
"""fixtures/evaluate.txt: evaluated points, tangents, normals, lengths and attributes of every curve type."""
import os
import random
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fixture_lib import *


def write(w, name, specs, blend=False):
    ob = make_curves(specs)
    data = ob.data
    n = len(data.points)
    extra = []
    if blend:
        r = random.Random(name)
        put(data, "a_float", "FLOAT", "POINT", [r.uniform(-3, 3) for _ in range(n)])
        put(data, "a_vec2", "FLOAT2", "POINT", [r.uniform(-3, 3) for _ in range(n * 2)])
        put(data, "a_color", "FLOAT_COLOR", "POINT", [r.random() for _ in range(n * 4)])
        put(data, "a_int", "INT", "POINT", [r.randint(-90, 90) for _ in range(n)])
        put(data, "a_int8", "INT8", "POINT", [r.randint(-90, 90) for _ in range(n)])
        put(data, "a_bool", "BOOLEAN", "POINT", [r.random() > 0.5 for _ in range(n)])
        extra = [("a_float", "f"), ("a_vec2", "f"), ("a_color", "f"), ("a_int", "i"), ("a_int8", "i"), ("a_bool", "i")]
    t = Tree(ob)
    moved = t.node("GeometryNodeSetPosition", t.input, {"Offset": (0.25, 0, 0)}).outputs[0]
    points = t.node("GeometryNodeCurveToPoints", moved, mode="EVALUATED")
    g = t.store(points.outputs[0], "out_tangent", points.outputs["Tangent"], "FLOAT_VECTOR")
    g = t.store(g, "out_normal", points.outputs["Normal"], "FLOAT_VECTOR")
    cloud = t.run(g).pointcloud
    w.case(name)
    write_curves(w, data, extra=extra, mask_unused=False)
    w.f("e_positions", get(cloud, "position"))
    w.f("e_tangents", get(cloud, "out_tangent"))
    w.f("e_normals", get(cloud, "out_normal"))
    for key, kind in extra:
        (w.i if kind == "i" else w.f)("e_" + key, get(cloud, key))
    t = Tree(ob)
    # moving the points makes Blender recalculate the automatic handles
    moved = t.node("GeometryNodeSetPosition", t.input, {"Offset": (0.25, 0, 0)}).outputs[0]
    g = t.store(moved, "out_length", t.node("GeometryNodeSplineLength").outputs[0], "FLOAT", "CURVE")
    g = t.node("GeometryNodeResampleCurve", g, {"Mode": "Evaluated"}).outputs[0]
    curves = t.run(g).curves
    w.i("e_offsets", offsets(curves))
    w.f("e_lengths", get(curves, "out_length"))
    if any(x["type"] == "BEZIER" for x in specs):
        t = Tree(ob)
        curves = t.run(t.node("GeometryNodeSetPosition", t.input, {"Offset": (0.25, 0, 0)}).outputs[0]).curves
        w.f("m_left", get(curves, "handle_left"))
        w.f("m_right", get(curves, "handle_right"))


w = Writer("evaluate.txt")
modes = [0, 1, 2]
seed = 0


def variants(kind, extra=lambda n, r: {}, counts=(1, 2, 3, 6)):
    global seed
    out = []
    for n in counts:
        for cyclic in (False, True):
            seed += 1
            r = random.Random(seed)
            s = dict(type=kind, points=spread(seed, n), cyclic=cyclic, res=r.choice([1, 2, 3, 5]),
                     normal_mode=modes[seed % 3])
            s["normal"] = [np.array(v) / np.linalg.norm(v) for v in
                           ([r.uniform(-1, 1) for _ in range(3)] for _ in range(n))]
            if seed % 2:
                s["tilt"] = [r.uniform(-4, 4) for _ in range(n)]
            s.update(extra(n, r))
            out.append(s)
    return out


def handles(n, r):
    pts = spread(seed, n)
    return dict(tl=[r.randint(0, 3) for _ in range(n)], tr=[r.randint(0, 3) for _ in range(n)],
                left=[[c + r.uniform(-0.6, 0.2) for c in p] for p in pts],
                right=[[c + r.uniform(-0.2, 0.6) for c in p] for p in pts])


write(w, "poly", variants("POLY"), True)
write(w, "large_tilt", [
    dict(type="POLY", points=spread(90, 8), normal_mode=0,
         tilt=[120, -127.125, 1e8, -1e12, 1e18, -1e25, 1e30, -3e38]),
])
write(w, "catmull", variants("CATMULL_ROM"), True)
write(w, "bezier_mixed", variants("BEZIER", handles) + variants("BEZIER", handles), True)
write(w, "bezier_auto", variants("BEZIER", lambda n, r: dict(tl=[1] * n, tr=[1] * n)))
write(w, "bezier_vector", variants("BEZIER", lambda n, r: dict(tl=[2] * n, tr=[2] * n)))
nurbs = []
for order in (2, 3, 4, 5, 6):
    for knots in (0, 1, 2, 3):
        nurbs += variants("NURBS", lambda n, r: dict(order=order, knots=knots, res=r.choice([1, 3])), counts=(3, 7))
write(w, "nurbs", nurbs)
write(w, "nurbs_rational", variants("NURBS", lambda n, r: dict(
    order=r.choice([2, 3, 4]), knots=r.randint(0, 3), weights=[r.uniform(0.2, 4) for _ in range(n)]),
    counts=(4, 6, 9, 12)), True)
everything = variants("POLY") + variants("CATMULL_ROM") + variants("BEZIER", handles) + variants(
    "NURBS", lambda n, r: dict(order=3, weights=[r.uniform(0.2, 4) for _ in range(n)]))
random.Random(1).shuffle(everything)
write(w, "every_type", everything)
a, b, c = (0, 0, 0), (1, 0, 0), (1, 1, 0)
hard = [
    [a, a, a], [a, b, a], [a, b, a, b], [a, a, b, c], [a, b, b, c], [a, b, c, c], [a, b, c, a],
    [a, (0, 0, 1), (0, 0, 2)], [a, (0, 0, -1)], [a, b, (1e-5, 1e-5, 0)], [a, b, (0, 0.1, 0)],
    [a, (1e-6, 0, 0), b], [a, b, (2, 0, 0), (3, 0, 0)], [(0, 0, 5), a, (0, 0, 5)],
]
for kind in ("POLY", "CATMULL_ROM", "BEZIER"):
    write(w, "hard_" + kind.lower(), [dict(type=kind, points=p, cyclic=cyc, res=4, normal_mode=m)
                                      for p in hard for cyc in (False, True) for m in (0, 1)])
w.close()
