# SPDX-License-Identifier: GPL-3.0-or-later
SETUP = r"""
import math, random as R
from mathutils import Vector as V, geometry as G, noise as N, interpolate as I
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree
R.seed(5); P=[(R.uniform(-2,2),R.uniform(-2,2),R.uniform(-2,2)) for _ in range(60)]
P2=[p[:2] for p in P]
a,b1,c,d,e=[V(p) for p in P[:5]]
"""
CASES = {
    "area_tri": r"""
G.area_tri(a,b1,c)
G.area_tri(a.xy,b1.xy,c.xy)
""",
    "barycentric_transform": r"""
G.barycentric_transform(a,(0,0,0),(1,0,0),(0,1,0),(5,1,0),(1,8,0),(2,1,3))
""",
    "box_fit_2d": r"""
G.box_fit_2d(P2)
""",
    "box_pack_2d": r"""
(lambda x:(G.box_pack_2d(x),x))([[0,0,1+i%3,2-i%2] for i in range(9)])
G.box_pack_2d([])
G.box_pack_2d([[0,0,-1,2]])
""",
    "closest_point_on_tri": r"""
G.closest_point_on_tri(a,b1,c,d)
""",
    "convex_hull_2d": r"""
G.convex_hull_2d(P2)
G.convex_hull_2d([])
""",
    "delaunay_2d_cdt": r"""
G.delaunay_2d_cdt(P2[:20],[(0,5),(3,8)],[],0,1e-5)
G.delaunay_2d_cdt([(0,0),(2,0),(2,2),(0,2),(1,1),(3,1),(3,3)],[],[(0,1,2,3),(4,5,6)],1,1e-5)
G.delaunay_2d_cdt([(0,0),(2,0),(2,2),(0,2),(1,1),(3,1)],[(4,5)],[(0,1,2,3)],2,1e-5,False)
G.delaunay_2d_cdt([(0,0),(2,0),(2,2),(0,2),(1,1),(3,1)],[(4,5)],[(0,1,2,3)],3,1e-5)
""",
    "distance_point_to_plane": r"""
G.distance_point_to_plane(a,b1,c)
""",
    "interpolate_bezier": r"""
G.interpolate_bezier((0,0,0),(1,2,0),(2,-1,1),(3,0,0),9)
G.interpolate_bezier((0,0),(1,2),(2,-1),(3,0),4)
G.interpolate_bezier((0,0),(1,2),(2,-1),(3,0),1)
""",
    "intersect_line_line": r"""
G.intersect_line_line(a,b1,c,d)
G.intersect_line_line((0,0),(1,1),(0,1),(1,0))
G.intersect_line_line((0,0,0),(1,0,0),(0,1,0),(1,1,0))
""",
    "intersect_line_line_2d": r"""
G.intersect_line_line_2d((0,0),(1,1),(0,1),(1,0))
G.intersect_line_line_2d((0,0),(1,1),(5,1),(6,0))
""",
    "intersect_line_plane": r"""
G.intersect_line_plane(a,b1,c,d)
""",
    "intersect_line_sphere": r"""
G.intersect_line_sphere((-3,0.1,0),(3,0,0),(0,0,0),1)
G.intersect_line_sphere((-3,0.1,0),(0,0,0),(0,0,0),1)
G.intersect_line_sphere((-3,0.1,0),(0,0,0),(0,0,0),1,False)
""",
    "intersect_line_sphere_2d": r"""
G.intersect_line_sphere_2d((-3,0.1),(3,0),(0,0),1)
G.intersect_line_sphere_2d((-3,5),(3,5),(0,0),1)
""",
    "intersect_plane_plane": r"""
G.intersect_plane_plane(a,b1,c,d)
G.intersect_plane_plane(a,b1,c,b1)
""",
    "intersect_point_line": r"""
G.intersect_point_line(a,b1,c)
G.intersect_point_line(a.xy,b1.xy,c.xy)
""",
    "intersect_point_line_segment": r"""
G.intersect_point_line_segment(a,b1,c)
""",
    "intersect_point_quad_2d": r"""
G.intersect_point_quad_2d((0.5,0.5),(0,0),(1,0),(1,1),(0,1))
""",
    "intersect_point_tri": r"""
G.intersect_point_tri((0.2,0.2,0),(0,0,0),(1,0,0),(0,1,0))
G.intersect_point_tri(a,b1,c,d)
""",
    "intersect_point_tri_2d": r"""
G.intersect_point_tri_2d((0.2,0.2),(0,0),(1,0),(0,1))
G.intersect_point_tri_2d((0.2,0.2),(0,0),(0,1),(1,0))
""",
    "intersect_ray_tri": r"""
G.intersect_ray_tri((1,0,0),(0,1,0),(0,0,1),(1,1,1),(-1,-1,-1))
G.intersect_ray_tri((1,0,0),(0,1,0),(0,0,1),(1,0,1),(0,5,0),False)
G.intersect_ray_tri((1,0,0),(0,1,0),(0,0,1),(1,0,1),(0,5,0))
""",
    "intersect_sphere_sphere_2d": r"""
G.intersect_sphere_sphere_2d((0,0),1,(1,0.5),0.8)
G.intersect_sphere_sphere_2d((0,0),1,(5,0.5),0.8)
""",
    "intersect_tri_tri_2d": r"""
G.intersect_tri_tri_2d((0,0),(1,0),(0,1),(0.2,0.2),(2,0),(0,2))
G.intersect_tri_tri_2d((0,0),(1,0),(0,1),(5.2,0.2),(7,0),(5,2))
""",
    "normal": r"""
G.normal(a,b1,c)
G.normal([a,b1,c,d,e])
G.normal(a,b1)
""",
    "points_in_planes": r"""
G.points_in_planes([(1,0,0,-1),(-1,0,0,-1),(0,1,0,-1),(0,-1,0,-1),(0,0,1,-1),(0,0,-1,-1)])
G.points_in_planes([(1,0,0,-1),(-1,0,0,-1)])
""",
    "tessellate_polygon": r"""
G.tessellate_polygon([[(0,0,0),(2,0,0),(2,2,0),(0,2,0)],[(0.5,0.5,0),(1.5,0.5,0),(1.5,1.5,0),(0.5,1.5,0)]])
G.tessellate_polygon([[(0,0),(3,0),(3,1),(1,1),(1,3),(0,3)]])
G.tessellate_polygon([])
G.tessellate_polygon(5)
G.tessellate_polygon([[(0,0),(1,1)]])
""",
    "volume_tetrahedron": r"""
G.volume_tetrahedron(a,b1,c,d)
""",
}
