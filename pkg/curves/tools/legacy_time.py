# SPDX-License-Identifier: GPL-3.0-or-later
"""Times the objects of legacy/benches.blood in Blender. It counts one evaluation of the object, dependency graph
included. Use -t 1 to compare with one thread:

    blender -t 1 --background --factory-startup --python pkg/curves/tools/legacy_time.py
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from legacy_lib import *

wobble = lambda i, k: ((i * 7919 + k * 104729) % 1000) / 1000 - 0.5


def measure(name, data, ob):
    spent = []
    for _ in range(25):
        data.update_tag()
        t = time.perf_counter()
        bpy.context.view_layer.update()
        spent.append(time.perf_counter() - t)
    e = evaluated(ob)
    me = e.to_mesh()
    print("%-14s %8.2f ms median, %8.2f ms best, %d vertices, %d faces" % (
        name, sorted(spent)[12] * 1000, min(spent) * 1000, len(me.vertices), len(me.polygons)))


clear()
ob = curve(bevel_depth=0.05)
for k in range(100):
    spline(ob.data, "BEZIER", [(i, wobble(i, k), wobble(i, k + 500) + k) for i in range(10)], res=12)
measure("tubes", ob.data, ob)
for solver in ("SWEEP_LINE", "CDT"):
    clear()
    ob = curve(dimensions="2D", fill_mode="BOTH", fill_solver=solver)
    for k in range(200):
        x, y = k % 20 * 3, k // 20 * 3
        for q in (1, 0.5):
            spline(ob.data, "BEZIER", [(x + q, y, 0), (x, y + q, 0), (x - q, y, 0), (x, y - q, 0)], True, 24)
    measure("fill " + solver.lower(), ob.data, ob)
clear()
ob = curve("s", "SURFACE")
for v in range(20):
    spline(ob.data, "NURBS", [(u, v, wobble(u, v)) for u in range(20)], order=4)
bpy.context.view_layer.objects.active = ob
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.curve.select_all(action="SELECT")
bpy.ops.curve.make_segment()
bpy.ops.object.mode_set(mode="OBJECT")
s = ob.data.splines[0]
s.use_endpoint_u = s.use_endpoint_v = True
s.resolution_u = s.resolution_v = 12
s.order_u = s.order_v = 4
measure("surface", ob.data, ob)
clear()
ob = curve()
spline(ob.data, "BEZIER", [(i, wobble(i, 1), wobble(i, 2)) for i in range(10)], res=12)
me = bpy.data.meshes.new("m")
me.from_pydata([(i % 9000 / 1000, wobble(i, 3), wobble(i, 4)) for i in range(100000)], [], [])
mo = bpy.data.objects.new("m", me)
bpy.context.scene.collection.objects.link(mo)
mod = mo.modifiers.new("c", "CURVE")
mod.object = ob
measure("deform", ob.data, mo)
