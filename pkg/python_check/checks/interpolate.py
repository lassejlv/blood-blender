# SPDX-License-Identifier: GPL-3.0-or-later
SETUP = r"""
import math, random as R
from mathutils import Vector as V, geometry as G, noise as N, interpolate as I
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree
R.seed(5); P=[(R.uniform(-2,2),R.uniform(-2,2),R.uniform(-2,2)) for _ in range(60)]
P2=[p[:2] for p in P]
"""
ALL = r"""
I.poly_3d_calc([(0,0,0),(1,0,0),(1,1,0),(0,1,0)],(0.25,0.4,0))
I.poly_3d_calc(P[:5],P[7])
I.poly_3d_calc([],(1,2,3))
"""
