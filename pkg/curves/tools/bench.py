# SPDX-License-Identifier: GPL-3.0-or-later
"""Times in Blender what benches.blood times here: blender -t 1 --background --factory-startup --python bench.py

The numbers are for the same 1000 curves."""
import math
import os
import sys
import time as clock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fixture_lib import *


def many(kind, num=1000):
    pts, state = [], 1
    for i in range(num):
        for k in range(8):
            state = (state * 1664525 + 1013904223) & 0xFFFFFFFF
            r = (state >> 16) / 65536.0
            pts.append((k * 0.5 + r, math.sin(k + i), r * 0.7))
    data = bpy.data.hair_curves.new("m")
    data.add_curves([8] * num)
    data.set_types(type=kind)
    data.position_data.foreach_set("vector", np.asarray(pts, np.float32).ravel())
    if kind == "BEZIER":
        for side in ("left", "right"):
            put(data, "handle_type_" + side, "INT8", "POINT", [1] * len(pts))
            put(data, "handle_" + side, "FLOAT_VECTOR", "POINT", np.asarray(pts))
    ob = bpy.data.objects.new("m", data)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def measure(ob, t, geometry):
    """The best of fifty updates in milliseconds, wall clock and all threads together."""
    t.run(geometry)
    best = (1e9, 0)
    for _ in range(50):
        ob.data.update_tag()
        wall, cpu = clock.perf_counter(), clock.process_time()
        bpy.context.view_layer.update()
        best = min(best, ((clock.perf_counter() - wall) * 1e3, (clock.process_time() - cpu) * 1e3))
    return best


def time(name, kind, build=None):
    """The object finds its bounds after every update, which evaluates curves. Poly curves have nothing to
    evaluate, so what they take is taken off."""
    ob, t = many(kind), None
    t = Tree(ob)
    # moving the points makes sure nothing is left over from the last update
    g = t.node("GeometryNodeSetPosition", t.input, {"Offset": (0.001, 0, 0)}).outputs[0]
    whole = measure(ob, t, build(t, g).outputs[0] if build else g)
    print("%-12s %8.3f ms wall, %8.3f ms cpu" % (name, whole[0] - FLOOR[0], whole[1] - FLOOR[1]))


def ring(t, g):
    c = t.node("GeometryNodeCurvePrimitiveCircle", inputs={"Resolution": 8, "Radius": 1.0})
    return t.node("GeometryNodeCurveToMesh", g, {"Profile Curve": c.outputs[0], "Fill Caps": True})


poly = many("POLY")
tree = Tree(poly)
FLOOR = measure(poly, tree, tree.node("GeometryNodeSetPosition", tree.input, {"Offset": (0.001, 0, 0)}).outputs[0])
time("catmull", "CATMULL_ROM")
time("bezier", "BEZIER")
time("nurbs", "NURBS")
time("resample", "BEZIER", lambda t, g: t.node("GeometryNodeResampleCurve", g, {"Mode": "Count", "Count": 50}))
time("sweep", "BEZIER", ring)
