# SPDX-License-Identifier: GPL-3.0-or-later
SETUP = r"""
import math, random as R
from mathutils import Vector as V, geometry as G, noise as N, interpolate as I
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree
R.seed(5); P=[(R.uniform(-2,2),R.uniform(-2,2),R.uniform(-2,2)) for _ in range(60)]
P2=[p[:2] for p in P]
t=KDTree(60); [t.insert(p,i) for i,p in enumerate(P)]; t.balance()
t2=KDTree(60,dimensions=2); [t2.insert(p,i) for i,p in enumerate(P2)]; t2.balance()
"""
ALL = r"""
t.find((0,0,0))
t.find((0,0,0),lambda i:i%7==0)
t.find((0,0,0),filter=lambda i:False)
t.find_n((1,1,1),5)
t.find_n((0,0,0),-1)
t.find_range((0.5,0.5,0.5),1)
t.dimensions
t2.dimensions
t2.find((0.3,0.3))
t2.find_n((0,0),3)
t2.find((1,2,3))
KDTree(3).find((0,0,0))
KDTree(-1)
KDTree(3,dimensions=5)
"""
