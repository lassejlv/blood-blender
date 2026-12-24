# SPDX-License-Identifier: GPL-3.0-or-later
"""Object checks for tools/parity. Compare all public attributes as well as topology."""
import os
import sys

import bpy
import items

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fixture_lib import Tree, get, make_curves
from legacy_lib import curve, evaluated, spline


def evaluated_points(case, writer):
    count = len(case["points"])
    spec = dict(type=case["kind"], points=case["points"], tilt=case["tilt"],
                res=4, cyclic=case.get("cyclic", False))
    if spec["type"] == "BEZIER":
        spec.update(tl=[1] * count, tr=[1] * count)
    ob = make_curves([spec])
    t = Tree(ob)
    moved = t.node("GeometryNodeSetPosition", t.input, {"Offset": (0.25, 0, 0)}).outputs[0]
    points = t.node("GeometryNodeCurveToPoints", moved, mode="EVALUATED")
    g = t.store(points.outputs[0], "tangent", points.outputs["Tangent"], "FLOAT_VECTOR")
    g = t.store(g, "normal", points.outputs["Normal"], "FLOAT_VECTOR")
    cloud = t.run(g).pointcloud
    return {"points": {"kind": "points", "positions": writer.array(get(cloud, "position")),
                       "attributes": items.attributes(cloud, writer)}}


def evaluate(case, writer):
    feature = case["feature"]
    cyclic = case.get("cyclic", False)
    if feature == "object.CURVES":
        return evaluated_points(case, writer)
    if feature == "object.CURVE":
        ob = curve(bevel_depth=case["depth"], bevel_resolution=1, use_fill_caps=case.get("caps", False))
        spline(ob.data, case["kind"], case["points"], cyclic, res=4, order=4, use_smooth=True)
    elif feature == "object.SURFACE":
        bpy.ops.surface.primitive_nurbs_surface_surface_add()
        ob = bpy.context.object
        s = ob.data.splines[0]
        for k, p in enumerate(s.points):
            p.co = (k % 4, k // 4, case["height"][k], case["weights"][k])
        s.order_u = s.order_v = case["order"]
        s.resolution_u = s.resolution_v = 2
        s.use_cyclic_u, s.use_cyclic_v = cyclic, False
        s.use_endpoint_u = s.use_endpoint_v = s.use_bezier_u = s.use_bezier_v = False
        s.use_smooth = True
    elif feature == "object.META":
        mb = bpy.data.metaballs.new("Family")
        mb.resolution = 0.5
        mb.threshold = case["threshold"]
        for i, p in enumerate(case["points"]):
            e = mb.elements.new(type=case["kind"] if i == 0 else "BALL")
            e.co = p
            e.use_negative = i > 0 and case.get("negative", False)
        ob = bpy.data.objects.new("Family", mb)
        bpy.context.scene.collection.objects.link(ob)
    elif feature == "object.FONT":
        ob = curve("text", "FONT", "2D", body=case["body"], resolution_u=3,
                   bevel_resolution=1, bevel_depth=case.get("depth", 0), extrude=case.get("extrude", 0))
        ob.data.font = bpy.data.fonts.load(case["file"])
    else:
        raise ValueError(feature)
    result = evaluated(ob).evaluated_geometry()
    out = {"mesh": items.mesh(result.mesh, writer)}
    if feature == "object.META":
        out["normals"] = items.values([v.vector[:] for v in result.mesh.vertex_normals], writer, 3)
    return out
