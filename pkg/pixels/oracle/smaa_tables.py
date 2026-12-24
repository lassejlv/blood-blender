# SPDX-License-Identifier: GPL-3.0-or-later
"""UNFINISHED: a prototype for the Anti-Aliasing node (SMAA), not used by any test yet.

Computes the two precomputed SMAA tables of Blender 5.3.1 (source/blender/blenlib/intern/smaa_textures.cc)
from their geometry and compares them with Blender's bytes: 0 of 25600 and 0 of 1024 values differ.
Only the first 80 of the 560 rows of the area table are made: algorithms/smaa.cc passes zero
subsample indices on the CPU, so it never reads the others. The Blood port should compute the same,
in f64, instead of embedding the tables. The order of the floating-point operations matters: sample
points are i / 29.0, and 12 values change with numpy's linspace.

Run: ~/blender/blender --background --factory-startup --python pkg/pixels/oracle/smaa_tables.py
The Blender source is expected at ~/blender-src (setup.sh --source)."""
import itertools
import os
import re
from math import copysign, modf, sqrt

import numpy as np

s = open(os.path.expanduser("~/blender-src/source/blender/blenlib/intern/smaa_textures.cc")).read()


def arr(n):
    b = s[s.index(n):]
    b = b[b.index("{") + 1:b.index("}")]
    return np.array([int(x, 16) for x in re.findall(r"0x[0-9a-fA-F]+", b)], np.uint8)


A = arr("areaTexBytes").reshape(560, 160, 2)
S = arr("searchTexBytes").reshape(16, 64)


def area(p1,p2,x):
    dx,dy=p2[0]-p1[0],p2[1]-p1[1]; x1=float(x); x2=x+1.0
    y1=p1[1]+dy*(x1-p1[0])/dx; y2=p1[1]+dy*(x2-p1[0])/dx
    if not((x1>=p1[0] and x1<p2[0]) or (x2>p1[0] and x2<=p2[0])): return 0.,0.
    if copysign(1,y1)==copysign(1,y2) or abs(y1)<1e-4 or abs(y2)<1e-4:
        a=(y1+y2)/2
        return (abs(a),0.) if a<0 else (0.,abs(a))
    x=-p1[1]*dx/dy+p1[0]
    a1=y1*modf(x)[0]/2 if x>p1[0] else 0.
    a2=y2*(1-modf(x)[0])/2 if x<p2[0] else 0.
    a=a1 if abs(a1)>abs(a2) else -a2
    return (abs(a1),abs(a2)) if a<0 else (abs(a2),abs(a1))
def smooth(d,a1,a2):
    b1=[sqrt(v*2)*.5 for v in a1]; b2=[sqrt(v*2)*.5 for v in a2]; p=min(max(d/32,0),1)
    return tuple((b1[i]+(a1[i]-b1[i])*p)+(b2[i]+(a2[i]-b2[i])*p) for i in (0,1))
def ortho(p,l,r):
    d=l+r+1; o1,o2=.5,-.5; h=d/2
    add=lambda a,b:(a[0]+b[0],a[1]+b[1])
    if p==1: return area((0,o2),(h,0),l) if l<=r else (0,0)
    if p==2: return area((h,0),(d,o2),l) if l>=r else (0,0)
    if p==3: return smooth(d,area((0,o2),(h,0),l),area((h,0),(d,o2),l))
    if p==4: return area((0,o1),(h,0),l) if l<=r else (0,0)
    if p==8: return area((h,0),(d,o1),l) if l>=r else (0,0)
    if p==12: return smooth(d,area((0,o1),(h,0),l),area((h,0),(d,o1),l))
    if p in(6,7,14): return area((0,o1),(d,o2),l)
    if p in(9,11,13): return area((0,o2),(d,o1),l)
    return (0,0)
EO=[(0,0),(3,0),(0,3),(3,3),(1,0),(4,0),(1,3),(4,3),(0,1),(3,1),(0,4),(3,4),(1,1),(4,1),(1,4),(4,4)]
ED=[(0,0),(1,0),(0,2),(1,2),(2,0),(3,0),(2,2),(3,2),(0,1),(1,1),(0,3),(1,3),(2,1),(3,1),(2,3),(3,3)]
G=np.zeros((80,160,2),np.uint8)
for i in range(16):
    for y in range(16):
        for x in range(16):
            G[EO[i][1]*16+y,EO[i][0]*16+x]=[int(255*v) for v in ortho(i,x*x,y*y)]
g=np.arange(30)/29.0
def a1(p1,p2,px,py):
    x=px+g[:,None]; y=py+g[None,:]
    if p1==p2: return 1.
    xm,ym=(p1[0]+p2[0])/2,(p1[1]+p2[1])/2; a=p2[1]-p1[1]; b=p1[0]-p2[0]
    return float(((a*(x-xm)+b*(y-ym))>0).sum())/900
def dg(p1,p2,l):
    return (1-a1(p1,p2,1+l,l), a1(p1,p2,1+l,1+l))
P={0:[((1,1),(1,1)),((1,0),(1,0))],1:[((1,0),(0,0)),((1,0),(1,0))],2:[((0,0),(1,0)),((1,0),(1,0))],3:[((1,0),(1,0))],4:[((1,1),(0,0)),((1,1),(1,0))],
5:[((1,1),(0,0)),((1,0),(1,0))],6:[((1,1),(1,0))],7:[((1,1),(1,0)),((1,0),(1,0))],8:[((0,0),(1,1)),((1,0),(1,1))],9:[((1,0),(1,1))],
10:[((0,0),(1,1)),((1,0),(1,0))],11:[((1,0),(1,1)),((1,0),(1,0))],12:[((1,1),(1,1))],13:[((1,1),(1,1)),((1,0),(1,1))],14:[((1,1),(1,1)),((1,1),(1,0))],15:[((1,1),(1,1)),((1,0),(1,0))]}
for i in range(16):
    for y in range(20):
        for x in range(20):
            d=x+y+1; r=[dg(p,(q[0]+d,q[1]+d),x) for p,q in P[i]]
            v=[sum(k[c] for k in r)/len(r) for c in(0,1)]
            G[ED[i][1]*20+y,80+ED[i][0]*20+x]=[int(255*t) for t in v]
D=G.astype(int)-A[:80]
for nm,E,n,ox in(('ortho',EO,16,0),('diag',ED,20,80)):
    for i in range(16):
        b=D[E[i][1]*n:E[i][1]*n+n, ox+E[i][0]*n:ox+E[i][0]*n+n]
        if (b!=0).any(): print(nm,i,(b!=0).sum(),b.min(),b.max())
[print(q,G[tuple(q)],A[tuple(q)]) for q in np.argwhere(D!=0)]
print('mismatch',(D!=0).sum(),'of',D.size)


l=lambda a,b,p:a+(b-a)*p
def bil(e): return l(l(e[0],e[1],.75),l(e[2],e[3],.75),.875)
edge={bil(e):e for e in itertools.product((0,1),repeat=4)}
def dl(L,T):
    d=0
    if T[3]: d+=1
    if d==1 and T[2] and not L[1] and not L[3]: d+=1
    return d
def dr(L,T):
    d=0
    if T[3] and not L[1] and not L[3]: d+=1
    if d==1 and T[2] and not L[0] and not L[2]: d+=1
    return d
im=np.zeros((33,66),int)
for x in range(33):
    for y in range(33):
        a,b=.03125*x,.03125*y
        if a in edge and b in edge:
            im[y,x]=127*dl(edge[a],edge[b]); im[y,33+x]=127*dr(edge[a],edge[b])
o=im[17:33,:64][::-1]
print('search mismatch',(o!=S).sum())
