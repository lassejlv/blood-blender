# SPDX-License-Identifier: GPL-3.0-or-later
"""fixtures/legacy_surface.txt: NURBS surfaces of every order, with every flag in both directions."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from legacy_lib import *

r = random.Random(3)
w = Writer("legacy_surface.txt")


def grid(nu, nv, rational=False):
    """A surface of nu by nv points. Python cannot add rows, so rows are joined in edit mode."""
    ob = curve("s", "SURFACE")
    for v in range(nv):
        pts = [(u + r.uniform(-0.2, 0.2), v + r.uniform(-0.2, 0.2), r.uniform(-0.6, 0.6)) for u in range(nu)]
        spline(ob.data, "NURBS", [[round(x, 3) for x in p] for p in pts], order=min(4, nu))
    bpy.context.view_layer.objects.active = ob
    if nv > 1:
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.curve.select_all(action="SELECT")
        bpy.ops.curve.make_segment()
        bpy.ops.object.mode_set(mode="OBJECT")
    s = ob.data.splines[0]
    assert len(ob.data.splines) == 1 and s.point_count_u * s.point_count_v == nu * nv, (s.point_count_u, s.point_count_v)
    if rational:
        for p in s.points:
            p.co[3] = round(r.uniform(0.4, 2.5), 3)
    return ob, s


for order_u in (2, 3, 4, 5, 6):
    for order_v in (2, 3, 4):
        for k in ((order_u + order_v) % 2,):
            ob, s = grid(6, 4, k == 1)
            s.order_u, s.order_v = order_u, order_v
            s.resolution_u, s.resolution_v = r.choice([1, 2]), 1
            s.use_cyclic_u, s.use_cyclic_v = r.random() < 0.4, r.random() < 0.4
            s.use_endpoint_u, s.use_endpoint_v = r.random() < 0.5, r.random() < 0.5
            s.use_smooth = k == 0
            s.material_index = k
            write_object(w, f"order_{order_u}_{order_v}_{k}", ob)
for flags in range(64):
    ob, s = grid(3 + flags % 2, 3 + flags // 8 % 2, flags % 5 == 0)
    s.order_u, s.order_v = 3, 3
    s.resolution_u, s.resolution_v = 1, 1 + (flags % 7 == 1)
    for i, key in enumerate(("use_cyclic_u", "use_endpoint_u", "use_bezier_u", "use_cyclic_v", "use_endpoint_v", "use_bezier_v")):
        setattr(s, key, bool(flags >> i & 1))
    write_object(w, f"flags_{flags:06b}", ob)
for cyclic in (False, True):
    ob, s = grid(5, 1)
    s.use_cyclic_u = cyclic
    s.resolution_u = 3
    write_object(w, f"line_{cyclic}".lower(), ob)
for name in ("curve", "circle", "surface", "cylinder", "sphere", "torus"):
    getattr(bpy.ops.surface, f"primitive_nurbs_surface_{name}_add")()
    ob = bpy.context.active_object
    for s in ob.data.splines:
        s.resolution_u = s.resolution_v = 2
    write_object(w, "primitive_" + name, ob)
w.close()
