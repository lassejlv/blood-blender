# SPDX-License-Identifier: GPL-3.0-or-later
"""fixtures/operations.txt: resample, subdivide, fillet, trim, reverse, type conversion, curve to points."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fixture_lib import *

EXTRA = [("a_float", "f"), ("a_int", "i"), ("a_bool", "i"), ("a_curve", "f")]


def mixed(seed, counts=(1, 2, 3, 5)):
    """Curves of every type, some cyclic, with attributes and a selection."""
    r = random.Random(seed)
    specs = []
    for kind in ("POLY", "CATMULL_ROM", "BEZIER", "NURBS"):
        for n in counts:
            for cyclic in (False, True):
                pts = spread(r.randint(0, 9999), n)
                s = dict(type=kind, points=pts, cyclic=cyclic, res=r.choice([1, 2, 3, 6]), normal_mode=r.randint(0, 1),
                         tilt=[r.uniform(-2, 2) for _ in range(n)], order=r.choice([2, 3, 4]), knots=r.randint(0, 3))
                if kind == "NURBS":
                    s["weights"] = [r.uniform(0.3, 3) for _ in range(n)]
                if kind == "BEZIER":
                    s.update(tl=[r.randint(0, 3) for _ in range(n)], tr=[r.randint(0, 3) for _ in range(n)],
                             left=[[c + r.uniform(-0.6, 0.2) for c in p] for p in pts],
                             right=[[c + r.uniform(-0.2, 0.6) for c in p] for p in pts])
                specs.append(s)
    r.shuffle(specs)
    ob = make_curves(specs)
    data = ob.data
    n, k = len(data.points), len(data.curves)
    put(data, "a_float", "FLOAT", "POINT", [r.uniform(-3, 3) for _ in range(n)])
    put(data, "a_int", "INT", "POINT", [r.randint(-90, 90) for _ in range(n)])
    put(data, "a_bool", "BOOLEAN", "POINT", [r.random() > 0.5 for _ in range(n)])
    put(data, "a_curve", "FLOAT", "CURVE", [r.random() for _ in range(k)])
    put(data, "sel", "BOOLEAN", "CURVE", [r.random() > 0.25 for _ in range(k)])
    put(data, "p_int", "INT", "POINT", [r.randint(0, 4) for _ in range(n)])
    put(data, "p_float", "FLOAT", "POINT", [r.choice([0, 0.1, 0.3, 2]) for _ in range(n)])
    put(data, "c_int", "INT", "CURVE", [r.randint(1, 9) for _ in range(k)])
    put(data, "c_float", "FLOAT", "CURVE", [r.uniform(0.05, 1.5) for _ in range(k)])
    put(data, "c_start", "FLOAT", "CURVE", [r.choice([0, 0.2, r.random(), 1]) for _ in range(k)])
    put(data, "c_end", "FLOAT", "CURVE", [r.choice([0.1, r.random(), r.random(), 1]) for _ in range(k)])
    return ob


w = Writer("operations.txt")
PARAMS = [("sel", "i"), ("p_int", "i"), ("p_float", "f"), ("c_int", "i"), ("c_float", "f"), ("c_start", "f"), ("c_end", "f")]


def write(op, seed, build, params=(), counts=(1, 2, 3, 5)):
    ob = mixed(seed, counts)
    w.case(op)
    write_curves(w, ob.data, extra=EXTRA)
    for name, kind in PARAMS:
        if name in params:
            (w.i if kind == "i" else w.f)(name, get(ob.data, name))
    t = Tree(ob)
    result = t.run(build(t)).curves
    write_curves(w, result, "o_", extra=EXTRA)


def sel(t):
    return {"Selection": t.field("sel", "BOOLEAN")}


# SEEDS=20 makes a much larger file, to look for rare differences without committing it
for s in range(int(os.environ.get("SEEDS", "1"))):
    write("resample_count", s, lambda t: t.node("GeometryNodeResampleCurve", t.input, {
        "Mode": "Count", "Count": t.field("c_int", "INT"), **sel(t)}).outputs[0], ("sel", "c_int"))
    for keep in (False, True):
        write("resample_length_keep" if keep else "resample_length", 10 + s, lambda t: t.node(
            "GeometryNodeResampleCurve", t.input, {"Mode": "Length", "Length": t.field("c_float"), **sel(t)},
            keep_last_segment=keep).outputs[0], ("sel", "c_float"))
    write("resample_evaluated", 20 + s, lambda t: t.node("GeometryNodeResampleCurve", t.input, {
        "Mode": "Evaluated", **sel(t)}).outputs[0], ("sel",))
    write("subdivide", 30 + s, lambda t: t.node("GeometryNodeSubdivideCurve", t.input, {
        "Cuts": t.field("p_int", "INT")}).outputs[0], ("p_int",))
    for limit in (False, True):
        for mode, name in (("Bézier", "bezier"), ("Poly", "poly")):
            write("fillet_%s%s" % (name, "_limit" if limit else ""), 40 + s, lambda t: t.node(
                "GeometryNodeFilletCurve", t.input, {"Mode": mode, "Limit Radius": limit, "Radius": t.field("p_float"),
                    **({"Count": t.field("p_int", "INT")} if name == "poly" else {})}).outputs[0], ("p_int", "p_float"))
    for mode in ("FACTOR", "LENGTH"):
        write("trim_" + mode.lower(), 50 + s, lambda t: t.node("GeometryNodeTrimCurve", t.input, {
            "Start": t.field("c_start"), "End": t.field("c_end"), **sel(t)}, mode=mode).outputs[0], ("sel", "c_start", "c_end"))
    write("reverse", 60 + s, lambda t: t.node("GeometryNodeReverseCurve", t.input, sel(t)).outputs[0], ("sel",))
    for kind in ("CATMULL_ROM", "POLY", "BEZIER", "NURBS"):
        write("convert_" + kind.lower(), 70 + s, lambda t: t.node(
            "GeometryNodeCurveSplineType", t.input, sel(t), spline_type=kind).outputs[0], ("sel",),
            # Blender crashes when it makes a Bezier curve from one NURBS point with Bezier knots
            counts=(2, 3, 4, 7))
for name, props, inputs in (("count", dict(mode="COUNT"), lambda t: {"Count": t.field("c_int", "INT")}),
                            ("length", dict(mode="LENGTH"), lambda t: {"Length": t.field("c_float")})):
    ob = mixed(80)
    t = Tree(ob)
    n = t.node("GeometryNodeCurveToPoints", t.input, inputs(t), **props)
    g = t.store(n.outputs[0], "o_tangent", n.outputs["Tangent"], "FLOAT_VECTOR")
    g = t.store(g, "o_normal", n.outputs["Normal"], "FLOAT_VECTOR")
    g = t.store(g, "o_rotation", n.outputs["Rotation"], "QUATERNION")
    cloud = t.run(g).pointcloud
    w.case("points_" + name)
    write_curves(w, ob.data, extra=EXTRA)
    w.i("c_int", get(ob.data, "c_int"))
    w.f("c_float", get(ob.data, "c_float"))
    for key in ("position", "o_tangent", "o_normal", "o_rotation"):
        w.f(key, get(cloud, key))
w.close()
