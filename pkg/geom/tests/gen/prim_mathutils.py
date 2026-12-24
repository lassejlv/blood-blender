# SPDX-License-Identifier: GPL-3.0-or-later
"""Fixtures for pkg/geom/prim from the Blender binary: what mathutils reaches of math_geom.cc.
~/blender/blender --background --python pkg/geom/tests/gen/prim_mathutils.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fixture, f32, rng  # noqa: E402

from mathutils import geometry as G  # noqa: E402
from mathutils.interpolate import poly_3d_calc  # noqa: E402

CASES = 50
R = rng(7)
fx = Fixture("prim_mathutils.txt", "math_geom.cc through mathutils")


def num(mode):
    if mode < 4:
        return f32(R.uniform(-1, 1))
    if mode == 4:
        return float(R.randint(-2, 2))
    if mode == 5:
        return R.randint(-2, 2) * 0.5
    if mode == 6:
        return f32(R.uniform(-1000, 1000))
    return f32(R.uniform(-1e-3, 1e-3))


def run(name, sizes, call):
    """Inputs of `sizes` components each, then the numbers that `call` gives."""
    fx.tag(name)
    fx.i(CASES)
    for _ in range(CASES):
        mode = R.randrange(8)
        args = [tuple(num(mode) for _ in range(n)) for n in sizes]
        for a in args:
            fx.f(*a)
        out = call(*args)
        out = [0.0] if out is None else [1.0, *out]
        fx.i(len(out))
        fx.f(*out)


def two(r):
    return None if r is None else (*r[0], *r[1])


def flat(r):
    return None if r is None or r[0] is None else (*r[0], *r[1])


T, D = (3, 3, 3), (2, 2, 2)
run("area_tri_v3", T, lambda a, b, c: (G.area_tri(a, b, c),))
run("area_tri_v2", D, lambda a, b, c: (G.area_tri(a, b, c),))
run("volume_tetrahedron_v3", (3,) * 4, lambda *v: (G.volume_tetrahedron(*v),))
# `normal` takes every count of points for a polygon.
run("normal_poly_v3_of_3", T, lambda *v: G.normal(*v))
run("normal_poly_v3_of_4", (3,) * 4, lambda *v: G.normal(*v))
run("normal_poly_v3", (3,) * 5, lambda *v: G.normal(*v))
run("closest_on_tri_to_point_v3", (3,) * 4, G.closest_point_on_tri)
run("isect_point_tri_v3", (3,) * 4, G.intersect_point_tri)
run("isect_point_tri_v2", (2,) * 4, lambda *v: (G.intersect_point_tri_2d(*v),))
run("isect_point_quad_v2", (2,) * 5, lambda *v: (G.intersect_point_quad_2d(*v),))
run("isect_tri_tri_v2", (2,) * 6, lambda *v: (float(G.intersect_tri_tri_2d(*v)),))
run("isect_seg_seg_v2_point", (2,) * 4, G.intersect_line_line_2d)
run("isect_line_line_v3", (3,) * 4, lambda *v: two(G.intersect_line_line(*v)))
run("isect_line_plane_v3", (3,) * 4, G.intersect_line_plane)
run("isect_plane_plane_v3", (3,) * 4, lambda *v: flat(G.intersect_plane_plane(*v)))
run("isect_line_sphere_v3", (3, 3, 3, 1),
    lambda a, b, c, r: [x for p in G.intersect_line_sphere(a, b, c, r[0], False) if p is not None for x in p])
run("isect_line_sphere_v2", (2, 2, 2, 1),
    lambda a, b, c, r: [x for p in G.intersect_line_sphere_2d(a, b, c, r[0], False) if p is not None for x in p])


def point_line(p, a, b):
    co, fac = G.intersect_point_line(p, a, b)
    return (*co, fac)


run("closest_to_line_v3", T, point_line)
run("dist_signed_to_plane_v3", T, lambda *v: (G.distance_point_to_plane(*v),))
run("transform_point_by_tri_v3", (3,) * 7, lambda p, a, b, c, d, e, f: G.barycentric_transform(p, a, b, c, d, e, f))
run("isect_planes_v3", (4,) * 6, lambda *v: [x for p in G.points_in_planes(v, 1e-4, 1e-5)[0] for x in p])
run("interp_weights_poly_v3", (3,) * 6, lambda *v: poly_3d_calc(v[:5], v[5]))
fx.save()
