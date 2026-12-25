# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/mathutils/mathutils_geometry.cc.
"""The Blender geometry module"""
from _blood import call

from ._base import parse
from ._vector import make as vector


def solve(name, points, *more):
    return list(memoryview(call("geometry." + name, [x for p in points for x in p], *more)).cast("f"))


def read(name, size, values, low=None):
    """`size` numbers of each: the rest is left out, and what is missing up to `size` is 0."""
    return [(parse(list(v)[:size], size if low is None else low, size, name) + [0.0] * size)[:size] for v in values]


def one(name, points, size, *more):
    r = solve(name, points, *more)
    return vector(r[:size]) if r else None


def intersect_ray_tri(v1, v2, v3, ray, orig, clip=True, /):
    v = read("intersect_ray_tri", 3, (ray, orig, v1, v2, v3), 2)
    return one("ray_tri", v, 3, bool(clip))


def intersect_point_line(pt, line_p1, line_p2, /):
    r = solve("point_line", read("intersect_point_line", 3, (pt, line_p1, line_p2), 2))
    return vector(r[:min(len(pt), 3)]), r[3]


def intersect_point_line_segment(pt, seg_p1, seg_p2, /):
    r = solve("point_line_segment", read("intersect_point_line_segment", 3, (pt, seg_p1, seg_p2), 2))
    return vector(r[:min(len(pt), 3)]), r[3]


def intersect_point_tri(pt, tri_p1, tri_p2, tri_p3, /):
    return one("point_tri", read("intersect_point_tri", 3, (pt, tri_p1, tri_p2, tri_p3), 2), 3)


def closest_point_on_tri(pt, tri_p1, tri_p2, tri_p3, /):
    return one("closest_point_on_tri", read("closest_point_on_tri", 3, (pt, tri_p1, tri_p2, tri_p3), 2), 3)


def intersect_point_tri_2d(pt, tri_p1, tri_p2, tri_p3, /):
    return int(solve("point_tri_2d", read("intersect_point_tri_2d", 2, (pt, tri_p1, tri_p2, tri_p3)))[0])


def intersect_point_quad_2d(pt, quad_p1, quad_p2, quad_p3, quad_p4, /):
    return int(solve("point_quad_2d", read("intersect_point_quad_2d", 2, (pt, quad_p1, quad_p2, quad_p3, quad_p4)))[0])


def intersect_line_line(v1, v2, v3, v4, /):
    n = min(len(v1), 3)
    r = solve("line_line", read("intersect_line_line", 3, (v1, v2, v3, v4), n))
    return (vector(r[:n]), vector(r[3:3 + n])) if r else None


def intersect_line_line_2d(lineA_p1, lineA_p2, lineB_p1, lineB_p2, /):
    return one("line_line_2d", read("intersect_line_line_2d", 2, (lineA_p1, lineA_p2, lineB_p1, lineB_p2)), 2)


def intersect_line_plane(line_a, line_b, plane_co, plane_no, no_flip=False, /):
    return one("line_plane", read("intersect_line_plane", 3, (line_a, line_b, plane_co, plane_no)), 3)


def intersect_plane_plane(plane_a_co, plane_a_no, plane_b_co, plane_b_no, /):
    r = solve("plane_plane", read("intersect_plane_plane", 3, (plane_a_co, plane_a_no, plane_b_co, plane_b_no)))
    return (vector(r[:3]), vector(r[3:])) if r else (None, None)


def _on_line(r, size, clip):
    """The one or two places where a line meets a sphere, without those beyond its ends."""
    count = int(r[0])
    hits = [r[1:size + 2], r[size + 2:]]
    if count == 1:
        hits[1] = None
    if count not in (1, 2):
        hits = [None, None]
    return tuple(vector(h[:size]) if h and (not clip or 0.0 <= h[size] <= 1.0) else None for h in hits)


def intersect_line_sphere(line_a, line_b, sphere_co, sphere_radius, clip=True, /):
    return _on_line(solve("line_sphere", read("intersect_line_sphere", 3, (line_a, line_b, sphere_co)), sphere_radius), 3, clip)


def intersect_line_sphere_2d(line_a, line_b, sphere_co, sphere_radius, clip=True, /):
    return _on_line(solve("line_sphere_2d", read("intersect_line_sphere_2d", 2, (line_a, line_b, sphere_co)), sphere_radius), 2, clip)


def intersect_sphere_sphere_2d(p_a, radius_a, p_b, radius_b, /):
    v = [parse(p, 2, 2, "intersect_sphere_sphere_2d") for p in (p_a, p_b)]
    r = solve("sphere_sphere_2d", v, radius_a, radius_b)
    return (vector(r[:2]), vector(r[2:])) if r else (None, None)


def intersect_tri_tri_2d(tri_a1, tri_a2, tri_a3, tri_b1, tri_b2, tri_b3, /):
    return solve("tri_tri_2d", read("intersect_tri_tri_2d", 2, (tri_a1, tri_a2, tri_a3, tri_b1, tri_b2, tri_b3)))[0] != 0.0


def distance_point_to_plane(pt, plane_co, plane_no, /):
    return solve("distance_point_to_plane", read("distance_point_to_plane", 3, (pt, plane_co, plane_no)))[0]


def area_tri(v1, v2, v3, /):
    a = parse(v1, 2, 3, "area_tri")
    v = [a, parse(v2, len(a), len(a), "area_tri"), parse(v3, len(a), len(a), "area_tri")]
    return solve("area_tri" if len(a) == 3 else "area_tri_2d", v)[0]


def volume_tetrahedron(v1, v2, v3, v4, /):
    return solve("volume_tetrahedron", read("volume_tetrahedron", 3, (v1, v2, v3, v4)))[0]


def normal(*vectors):
    if len(vectors) == 1:
        vectors = list(vectors[0])
    v = read("normal", 3, vectors)
    if len(v) < 3:
        raise ValueError("Expected 3 or more vectors")
    return vector(solve("normal", v))


def barycentric_transform(point, tri_a1, tri_a2, tri_a3, tri_b1, tri_b2, tri_b3, /):
    return one("barycentric_transform", read("barycentric_transform", 3, (point, tri_a1, tri_a2, tri_a3, tri_b1, tri_b2, tri_b3)), 3)


def points_in_planes(planes, epsilon_coplanar=1e-4, epsilon_isect=1e-6, /):
    v = [parse(p, 4, 4, "points_in_planes") for p in planes]
    r = solve("points_in_planes", v, epsilon_coplanar, epsilon_isect) if v else []
    n = len(r) - len(v)
    return [vector(r[i:i + 3]) for i in range(0, n, 3)], [i for i, x in enumerate(r[n:]) if x]


def interpolate_bezier(knot1, handle1, handle2, knot2, resolution, /):
    v = (knot1, handle1, handle2, knot2)
    points = read("interpolate_bezier", 3, v, 2)
    size = max(min(len(p), 3) for p in v)
    if resolution <= 1:
        raise ValueError("resolution must be 2 or over")
    r = solve("bezier", points, resolution)
    return [vector(r[i:i + size]) for i in range(0, len(r), 3)]


def tessellate_polygon(polylines, /):
    try:
        lines = [list(line) for line in list(polylines)]
    except TypeError:
        raise TypeError("expected a sequence of poly lines" if not hasattr(polylines, "__iter__") else
                        "One or more of the polylines is not a sequence of mathutils.Vector's") from None
    lines = [line for line in lines if line]
    if not lines:
        return []
    flat = all(len(p) == 2 for line in lines for p in line)
    points = read("tessellate_polygon: parse coord", 3, [p for line in lines for p in line], 2)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    r = memoryview(call("geometry.tessellate_polygon", [x for p in points for x in p], offsets, flat)).cast("i").tolist()
    return [tuple(r[i:i + 3]) for i in range(0, len(r), 3)]


def convex_hull_2d(points, /):
    v = [parse(p, 2, 2, "convex_hull_2d") for p in points]
    return memoryview(call("geometry.convex_hull_2d", [x for p in v for x in p])).cast("i").tolist() if v else []


def box_fit_2d(points, /):
    return solve("box_fit_2d", [parse(p, 2, 2, "box_fit_2d") for p in points])[0]


def box_pack_2d(boxes, /):
    if not isinstance(boxes, list):
        raise TypeError("expected a list of boxes [[x, y, w, h], ... ]")
    if not boxes:
        return 0.0, 0.0
    sizes = []
    for b in boxes:
        if not isinstance(b, list) or len(b) < 4:
            raise TypeError("can only pack a list of [x, y, w, h]")
        if not all(isinstance(x, (int, float)) and x >= 0 for x in b[2:4]):
            raise TypeError("error parsing width and height values from list: [x, y, w, h], not numbers or below zero")
        sizes.append(b[2:4])
    r = solve("box_pack_2d", sizes)
    for i, b in enumerate(boxes):
        b[0], b[1] = r[2 * i], r[2 * i + 1]
    return r[-2], r[-1]


def delaunay_2d_cdt(vert_coords, edges, faces, output_type, epsilon, need_ids=True, /):
    v = [parse(p, 2, 2, "delaunay_2d_cdt") for p in vert_coords]
    corners, offsets = [], [0]
    for f in faces:
        corners.extend(f)
        offsets.append(len(corners))
    r = call("geometry.delaunay_2d_cdt", [x for p in v for x in p], [int(i) for e in edges for i in e], offsets,
             [int(i) for i in corners], output_type, epsilon, bool(need_ids))
    co = memoryview(r[0]).cast("f").tolist()
    ends = memoryview(r[1]).cast("i").tolist()
    return ([vector(co[i:i + 2]) for i in range(0, len(co), 2)], [tuple(ends[i:i + 2]) for i in range(0, len(ends), 2)],
            *([memoryview(x).cast("i").tolist() for x in part] for part in r[2:]))


def __dir__():
    return ["__doc__", "__loader__", "__name__", "__package__", "__spec__"] + NAMES


NAMES = """
area_tri barycentric_transform box_fit_2d box_pack_2d closest_point_on_tri convex_hull_2d delaunay_2d_cdt distance_point_to_plane interpolate_bezier
intersect_line_line intersect_line_line_2d intersect_line_plane intersect_line_sphere intersect_line_sphere_2d intersect_plane_plane
intersect_point_line intersect_point_line_segment intersect_point_quad_2d intersect_point_tri intersect_point_tri_2d intersect_ray_tri
intersect_sphere_sphere_2d intersect_tri_tri_2d normal points_in_planes tessellate_polygon volume_tetrahedron""".split()
