# SPDX-License-Identifier: GPL-3.0-or-later
"""fixtures/primitives.txt: the curve primitive nodes, Sample Curve, and converting with handles."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fixture_lib import *

w = Writer("primitives.txt")
r = random.Random(5)
holder = make_curves([dict(type="POLY", points=[(0, 0, 0), (1, 0, 0)])])


def f(lo=-2.0, hi=2.0):
    return round(r.uniform(lo, hi), 3)


def v():
    return (f(), f(), f())


def write(name, kind, inputs, **props):
    """`inputs` are written in the order the test reads them."""
    t = Tree(holder)
    node = t.node(kind, inputs=dict((k, x) for k, x in inputs), **props)
    curves = t.run(node.outputs[0]).curves
    w.case(name)
    flat = []
    for _, x in inputs:
        flat += list(x) if isinstance(x, tuple) else [float(x)]
    w.f("in", flat)
    write_curves(w, curves, "o_")


for _ in range(4):
    n = r.randint(2, 12)
    write("circle", "GeometryNodeCurvePrimitiveCircle", [("Resolution", n + 1), ("Radius", f())], mode="RADIUS")
    write("circle_through", "GeometryNodeCurvePrimitiveCircle", [("Resolution", n + 1), ("Point 1", v()), ("Point 2", v()), ("Point 3", v())], mode="POINTS")
    for back in (False, True):
        center = r.random() > 0.5
        write("arc", "GeometryNodeCurveArc", [("Resolution", n), ("Radius", f(0.1)), ("Start Angle", f()), ("Sweep Angle", f(-6, 6)), ("Connect Center", center), ("Invert Arc", back)], mode="RADIUS")
        write("arc_through", "GeometryNodeCurveArc", [("Resolution", n), ("Start", v()), ("Middle", v()), ("End", v()), ("Offset Angle", f()), ("Connect Center", center), ("Invert Arc", back)], mode="POINTS")
    write("line_along", "GeometryNodeCurvePrimitiveLine", [("Start", v()), ("Direction", v()), ("Length", f(0))], mode="DIRECTION")
    write("rectangle", "GeometryNodeCurvePrimitiveQuadrilateral", [("Width", f()), ("Height", f(0))], mode="RECTANGLE")
    write("parallelogram", "GeometryNodeCurvePrimitiveQuadrilateral", [("Width", f(0)), ("Height", f(0)), ("Offset", f())], mode="PARALLELOGRAM")
    write("trapezoid", "GeometryNodeCurvePrimitiveQuadrilateral", [("Bottom Width", f(0)), ("Top Width", f(0)), ("Offset", f()), ("Height", f(0))], mode="TRAPEZOID")
    write("kite", "GeometryNodeCurvePrimitiveQuadrilateral", [("Width", f(0)), ("Bottom Height", f(0)), ("Top Height", f())], mode="KITE")
    write("quadratic_bezier", "GeometryNodeCurveQuadraticBezier", [("Resolution", n + 1), ("Start", v()), ("Middle", v()), ("End", v())])
    write("spiral", "GeometryNodeCurveSpiral", [("Resolution", n), ("Rotations", f(0.2, 3)), ("Start Radius", f()), ("End Radius", f()), ("Height", f()), ("Reverse", r.random() > 0.5)])
    write("star", "GeometryNodeCurveStar", [("Points", n + 1), ("Inner Radius", f(0)), ("Outer Radius", f(0)), ("Twist", f())])
    for relative in (False, True):
        write("bezier_relative" if relative else "bezier", "GeometryNodeCurvePrimitiveBezierSegment", [("Resolution", n), ("Start", v()), ("Start Handle", v()), ("End Handle", v()), ("End", v())], mode="OFFSET" if relative else "POSITION")
write("arc_through", "GeometryNodeCurveArc", [("Resolution", 5), ("Start", (0, 0, 0)), ("Middle", (2, 0, 0)), ("End", (1, 0, 0)), ("Offset Angle", 0.0), ("Connect Center", False), ("Invert Arc", False)], mode="POINTS")
write("arc_through", "GeometryNodeCurveArc", [("Resolution", 5), ("Start", (0, 0, 0)), ("Middle", (0, 0, 0)), ("End", (1, 0, 1)), ("Offset Angle", 0.0), ("Connect Center", True), ("Invert Arc", False)], mode="POINTS")

# Sample Curve: one mesh vertex for each sample
specs = [dict(type=k, points=spread(i, 5), cyclic=i % 2 == 1, res=4, tilt=[0.1, 1, 2, -1, 0], tl=[1] * 5, tr=[1] * 5)
         for i, k in enumerate(("POLY", "CATMULL_ROM", "BEZIER", "NURBS"))] + [dict(type="POLY", points=[(1, 2, 3)])]
source = make_curves(specs, "source")
for mode in ("FACTOR", "LENGTH"):
    for i in range(len(specs)):
        xs = [f(-0.2, 1.2) * (1 if mode == "FACTOR" else 6) for _ in range(12)]
        mesh = bpy.data.meshes.new("m")
        mesh.from_pydata([(x, 0, 0) for x in xs], [], [])
        put(mesh, "x", "FLOAT", "POINT", xs)
        ob = bpy.data.objects.new("m", mesh)
        bpy.context.scene.collection.objects.link(ob)
        t = Tree(ob)
        g = next(o for o in t.node("GeometryNodeObjectInfo", inputs={"Object": source}).outputs if o.type == "GEOMETRY")
        s = t.node("GeometryNodeSampleCurve", g, {mode.capitalize(): t.field("x"), "Curve Index": i}, mode=mode)
        g = t.input
        for key in ("Position", "Tangent", "Normal"):
            g = t.store(g, "o_" + key.lower(), s.outputs[key], "FLOAT_VECTOR")
        out = t.run(g).mesh
        w.case("sample_" + mode.lower())
        write_curves(w, source.data)
        w.i("curve", [i])
        w.f("x", xs)
        for key in ("position", "tangent", "normal"):
            w.f("o_" + key, get(out, "o_" + key))

# the Set Curve Type operator, whose option turns Bezier handles into points and keeps shapes as NURBS
for use in (False, True):
    for kind in ("CATMULL_ROM", "POLY", "BEZIER", "NURBS"):
        specs = [dict(type=k, points=spread(i + 9, 4), cyclic=i % 2 == 1, order=4, knots=i % 3, tl=[0, 1, 2, 3], tr=[0, 1, 2, 3],
                      left=spread(i + 20, 4), right=spread(i + 30, 4)) for i, k in enumerate(("POLY", "CATMULL_ROM", "BEZIER", "NURBS", "BEZIER"))]
        ob = make_curves(specs, "edit")
        w.case("%s_%s" % ("handles" if use else "plain", kind.lower()))
        write_curves(w, ob.data)
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.curves.select_all(action="SELECT")
        bpy.ops.curves.curve_type_set(type=kind, use_handles=use)
        bpy.ops.object.mode_set(mode="OBJECT")
        write_curves(w, ob.data, "o_")
w.close()
