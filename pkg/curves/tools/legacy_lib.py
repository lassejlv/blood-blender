# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared by the legacy_*.py scripts: makes curve and surface objects and writes them down."""
import math
import os
import random
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fixture_lib import Writer

KIND = {"POLY": 0, "BEZIER": 1, "NURBS": 2}
HANDLE = {"FREE": 0, "AUTO": 1, "VECTOR": 2, "ALIGNED": 3}
INTERPOLATION = {"LINEAR": 0, "CARDINAL": 1, "BSPLINE": 2, "EASE": 3}
FRONT = {"FULL": (0, 0), "NONE": (0, 0), "BACK": (0, 1), "FRONT": (1, 0), "HALF": (1, 1), "BOTH": (1, 1)}


def order(prop, value):
    """The position of an enum value."""
    return [i.identifier for i in bpy.types.Curve.bl_rna.properties[prop].enum_items].index(value)


def spline(cu, kind, points, cyclic=False, res=None, tilt=None, radius=None, weight=None, w=None, handles=None,
           order=None, endpoint=False, bezier=False, **props):
    """`handles`: (left type, right type, left offset, right offset) for each point, or one type for all."""
    s = cu.splines.new(kind)
    n = len(points)
    if kind == "BEZIER":
        s.bezier_points.add(n - 1)
        for i, p in enumerate(s.bezier_points):
            p.co = points[i]
        for i, p in enumerate(s.bezier_points):
            h = handles or "AUTO"
            if isinstance(h, str):
                p.handle_left_type = p.handle_right_type = h
            else:
                left, right, a, b = h[i]
                p.handle_left_type = p.handle_right_type = "FREE"
                p.handle_left = [x + y for x, y in zip(points[i], a)]
                p.handle_right = [x + y for x, y in zip(points[i], b)]
                p.handle_left_type, p.handle_right_type = left, right
        target = s.bezier_points
    else:
        s.points.add(n - 1)
        for i, p in enumerate(s.points):
            p.co = (*points[i], w[i] if w else 1.0)
        target = s.points
    for i, p in enumerate(target):
        if tilt: p.tilt = tilt[i]
        if radius: p.radius = radius[i]
        p.weight_softbody = weight[i] if weight else 0.0
    if order: s.order_u = order
    s.use_endpoint_u = endpoint
    s.use_bezier_u = bezier
    s.use_cyclic_u = cyclic
    if res: s.resolution_u = res
    for k, v in props.items():
        setattr(s, k, v)
    return s


def curve(name="c", kind="CURVE", dimensions="3D", **props):
    cu = bpy.data.curves.new(name, kind)
    cu.dimensions = dimensions
    for k, v in props.items():
        setattr(cu, k, v)
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def write_splines(w, cu, prefix):
    head, points, types = [], [], []
    for s in cu.splines:
        u, v = s.point_count_u, s.point_count_v
        head.append([KIND[s.type], u, v, s.resolution_u, s.resolution_v, s.order_u, s.order_v, s.use_cyclic_u,
                     s.use_endpoint_u, s.use_bezier_u, s.use_cyclic_v, s.use_endpoint_v, s.use_bezier_v,
                     INTERPOLATION[s.tilt_interpolation], INTERPOLATION[s.radius_interpolation], s.material_index,
                     s.use_smooth, s.hide])
        if s.type == "BEZIER":
            for p in s.bezier_points:
                points += [*p.handle_left, *p.co, *p.handle_right, p.tilt, p.weight_softbody, p.radius]
                types += [HANDLE[p.handle_left_type], HANDLE[p.handle_right_type], p.select_left_handle, p.select_right_handle]
        else:
            for p in s.points:
                points += [*p.co, p.tilt, p.weight_softbody, p.radius]
    w.i(prefix + "splines", head)
    w.f(prefix + "points", points)
    w.i(prefix + "types", types)


def write_settings(w, cu, prefix, surface=False):
    front, back = FRONT[cu.fill_mode]
    w.i(prefix + "set", [
        surface, cu.dimensions == "3D", front, back, cu.bevel_resolution, order("bevel_mode", cu.bevel_mode),
        order("taper_radius_mode", cu.taper_radius_mode), cu.use_map_taper, cu.use_fill_caps,
        order("bevel_factor_mapping_start", cu.bevel_factor_mapping_start),
        order("bevel_factor_mapping_end", cu.bevel_factor_mapping_end), order("twist_mode", cu.twist_mode),
        cu.use_radius, cu.use_stretch, cu.use_deform_bounds, order("fill_solver", cu.fill_solver),
        order("fill_rule", cu.fill_rule), cu.render_resolution_u, cu.render_resolution_v])
    w.f(prefix + "val", [cu.extrude, cu.bevel_depth, cu.offset, cu.bevel_factor_start, cu.bevel_factor_end, cu.twist_smooth])


def write_curve(w, ob):
    """The object, and its bevel and taper objects under the prefixes b_ and t_."""
    cu = ob.data
    surface = ob.type == "SURFACE"
    write_settings(w, cu, "", surface)
    write_splines(w, cu, "")
    if cu.bevel_object:
        write_settings(w, cu.bevel_object.data, "b_")
        write_splines(w, cu.bevel_object.data, "b_")
        w.f("b_scale", list(cu.bevel_object.scale)[:2])
    if cu.taper_object:
        write_settings(w, cu.taper_object.data, "t_")
        write_splines(w, cu.taper_object.data, "t_")
    if cu.bevel_mode == "PROFILE":
        w.f("profile", [x for p in cu.bevel_profile.segments for x in p.location])


def evaluated(ob):
    return ob.evaluated_get(bpy.context.evaluated_depsgraph_get())


def write_mesh(w, me):
    def read(data, key, width, kind):
        out = np.zeros(len(data) * width, dtype=kind)
        data.foreach_get(key, out)
        return out
    w.f("m_co", read(me.vertices, "co", 3, np.float32))
    w.i("m_edges", read(me.edges, "vertices", 2, np.int32))
    w.i("m_sizes", read(me.polygons, "loop_total", 1, np.int32))
    w.i("m_corners", read(me.loops, "vertex_index", 1, np.int32))
    w.i("m_corner_edges", read(me.loops, "edge_index", 1, np.int32))
    w.i("m_material", read(me.polygons, "material_index", 1, np.int32))
    w.i("m_smooth", read(me.polygons, "use_smooth", 1, np.int32))
    if me.uv_layers:
        w.f("m_uv", read(me.uv_layers[0].uv, "vector", 2, np.float32))


def write_object(w, name, ob):
    """The object and the mesh Blender makes of it."""
    w.case(name)
    write_curve(w, ob)
    e = evaluated(ob)
    write_mesh(w, e.to_mesh())
    e.to_mesh_clear()


def clear():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for cu in list(bpy.data.curves):
        bpy.data.curves.remove(cu)


def wave(seed, n, flat=False, scale=1.0):
    r = random.Random(seed)
    return [(round(i * 0.8 + r.uniform(-0.5, 0.5), 3) * scale, round(r.uniform(-1, 1), 3) * scale,
             0.0 if flat else round(r.uniform(-1, 1), 3) * scale) for i in range(n)]


def ring(seed, n, radius=1.0, flat=False, jitter=0.2, center=(0, 0), turn=1):
    r = random.Random(seed)
    out = []
    for i in range(n):
        a = turn * 2 * math.pi * i / n
        k = radius * (1 + r.uniform(-jitter, jitter))
        out.append((round(center[0] + k * math.cos(a), 3), round(center[1] + k * math.sin(a), 3),
                    0.0 if flat else round(r.uniform(-jitter, jitter), 3)))
    return out


def random_handles(seed, n):
    r = random.Random(seed)
    v = lambda a, b: (round(r.uniform(a, b), 3), round(r.uniform(-0.3, 0.3), 3), round(r.uniform(-0.3, 0.3), 3))
    kinds = ["FREE", "AUTO", "VECTOR", "ALIGNED"]
    return [(r.choice(kinds), r.choice(kinds), v(-0.5, -0.1), v(0.1, 0.5)) for _ in range(n)]
