# SPDX-License-Identifier: GPL-3.0-or-later
SETUP = r"""
import math, random as R
from mathutils import Vector as V, geometry as G, noise as N, interpolate as I
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree
R.seed(5); P=[(R.uniform(-2,2),R.uniform(-2,2),R.uniform(-2,2)) for _ in range(60)]
P2=[p[:2] for p in P]
b=BVHTree.FromPolygons(P,[(i,i+1,i+2) for i in range(0,57,3)]+[(0,5,9,14)])
g=[(x*0.5,y*0.5,0.2*math.sin(x+y)) for y in range(7) for x in range(7)]
q=[(y*7+x,y*7+x+1,y*7+x+8,y*7+x+7) for y in range(6) for x in range(6)]
bg=BVHTree.FromPolygons(g,q); be=BVHTree.FromPolygons(g,q,epsilon=0.1); bt=BVHTree.FromPolygons(g,[(a,b_,c) for a,b_,c,d in q],all_triangles=True)
"""
ALL = r"""
b.ray_cast((0,0,5),(0,0,-1))
b.ray_cast((0,0,5),(0,0,1))
b.find_nearest((0.1,0.2,0.3))
b.find_nearest((9,9,9),0.5)
b.find_nearest_range((0,0,0),0.7)
b.overlap(bg)
bg.overlap(bg)
bg.ray_cast((1.1,1.2,3),(0.1,0,-1))
be.ray_cast((1.1,1.2,3),(0.1,0,-1),10)
bt.find_nearest((1,2,3))
bt.ray_cast((1.1,1.3,3),(0,0,-1))
bg.find_nearest((1.3,1.7,0.5))
bt.overlap(b)
b.overlap(3)
BVHTree(3).find_nearest((0,0,0))
BVHTree.FromPolygons([(0,0,0)],[(0,1,2)])
"""
