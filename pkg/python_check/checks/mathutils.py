# SPDX-License-Identifier: GPL-3.0-or-later
SETUP = """
import mathutils, mathutils.bvhtree, mathutils.geometry, mathutils.interpolate, mathutils.kdtree, mathutils.noise
from mathutils import Color, Euler, Matrix, Quaternion, Vector
v2=Vector((1.5,-2.25));v3=Vector((0.3,-1.7,2.9));w3=Vector((-4.1,0.25,1.3));v4=Vector((1,2,3,4));z3=Vector((0,0,0))
m2=Matrix(((1,2),(3,5)));m3=Matrix(((1,2,3),(0,1,4),(5,6,0.5)));m4=Matrix(((1,2,3,4),(0.5,1,4,2),(5,6,0.3,1),(0,1,0,1)))
r3=Euler((0.3,-0.8,2.1)).to_matrix();t4=Matrix.LocRotScale((1,2,3),Euler((0.3,-0.8,2.1)),(1.5,0.5,2))
q=Quaternion((0.7,0.2,-0.5,0.45));p=Quaternion((-0.1,0.9,0.3,0.2));e=Euler((0.4,1.2,-2.2),'ZXY');f=Euler((7,-3,0.1));c=Color((0.2,0.65,0.4))
sing=Matrix(((1,2,3),(2,4,6),(1,0,1)));neg=Matrix(((-1,0.2,0),(0,1,0.1),(0.3,0,1)))
"""
CASES = {
    "Vector": r"""
Vector()
Vector((1,2))
Vector((1,))
Vector("ab")
Vector(1)
Vector((1,2),3)
Vector.Fill(4,0.1)
Vector.Range(5)
Vector.Range(2,9,3)
Vector.Linspace(0,1,7)
Vector.Repeat((1,2,3),7)
v3+w3
v3-w3
v3*2.5
v3*w3
v3/3
-v3
+v3
v3@w3
v3+v2
v3+1
1+v3
v3/0
v3*"a"
v3@2
v3@m3
v4@m4
v3@m4
v3.length
v3.length_squared
v3.magnitude
v3.normalized()
z3.normalized()
v4.normalized()
v3.to_2d()
v3.to_3d()
v2.to_4d()
v3.to_4d()
v2.to_3d()
v3.to_tuple()
v3.to_tuple(1)
v3.to_tuple(25)
v3.to_track_quat()
v3.to_track_quat('X','Z')
v3.to_track_quat('-Y','X')
v3.to_track_quat('-Z','X')
v3.to_track_quat('Y','Z')
v3.to_track_quat('X','Y')
v3.to_track_quat('X','X')
v2.to_track_quat()
v3.to_track_quat('Q','X')
Vector((0,0,1)).to_track_quat('Z','Y')
Vector((0,0,-1)).to_track_quat('Z','X')
v3.orthogonal()
w3.orthogonal()
v2.orthogonal()
v4.orthogonal()
v3.reflect(w3)
v2.reflect(v2)
v3.cross(w3)
v2.cross((3,1))
v3.dot(w3)
v3.angle(w3)
v3.angle(z3)
v3.angle(z3,None)
v2.angle((3,1))
v2.angle_signed((3,1))
v2.angle_signed((0,0),7)
v3.rotation_difference(w3)
v3.rotation_difference(-v3)
v3.rotation_difference(v3)
v3.project(w3)
v3.lerp(w3,0.3)
v3.slerp(w3,0.3)
v3.slerp(-v3,0.3)
v3.slerp(z3,0.3)
v3.slerp(-v3,0.3,None)
v2.slerp((3,1),0.7)
repr(v3)
str(v3)
len(v3)
v3[1]
v3[-1]
v3[5]
v3[0:2]
v3["a"]
v3.x
v3.w
v3.zyx
v3.xy
v3.xw
v3==w3
v3!=w3
v3==v3.copy()
v3<w3
v3<=w3
v3>w3
v3>=v3.copy()
v3==(1,2,3)
v3.is_frozen
v3.is_wrapped
v3.is_valid
v3.owner
v=v3.copy(); v.x=9; v
v=v3.copy(); v.xy=(1,2); v
v=v3.copy(); v[0:2]=(7,8); v
v=v3.copy(); v+=w3; v
v=v3.copy(); v*=2; v
v=v3.copy(); v@=m3; v
v=v3.copy(); v@=m4; v
v=v3.copy(); v.normalize(); v
v=v3.copy(); v.negate(); v
v=v3.copy(); v.zero(); v
v=v3.copy(); v.rotate(e); v
v=v3.copy(); v.rotate(q); v
v=v3.copy(); v.rotate(r3); v
v=v2.copy(); v.resize(4); v
v=v3.copy(); v.resize_2d(); v
v=v2.copy(); v.resize_3d(); v
v=v2.copy(); v.resize_4d(); v
v=v3.copy(); v.length=2.5; v
v=v3.copy(); v.freeze(); v.x=1
v=v3.copy(); v[7]=1
v=v3.copy(); v.x="a"
v=v3.copy(); v.foo=1
v=v4.copy(); v.wzyx=(1,2,3,4); v
[x for x in v3]
v3 in [v3]
Vector((1,2,3,4,5)).to_3d()
Vector(range(3))
Vector([1,2,"a"])
Vector((1,2,3)).cross(5)
sorted(n for n in dir(v3) if n[0]!='_')
""",
    "Matrix": r"""
m4@v3
m3@v3
m2@v2
m3@v4
Matrix()
m2
m3.determinant()
m2.determinant()
m4.determinant()
m3.inverted()
m2.inverted()
m4.inverted()
sing.inverted()
sing.inverted(None)
sing.inverted_safe()
m3.inverted_safe()
m3.adjugated()
m2.adjugated()
m4.adjugated()
m3.transposed()
m3.normalized()
m4.normalized()
t4.normalized()
m3.to_4x4()
m4.to_3x3()
m4.to_2x2()
m2.to_4x4()
t4.to_euler()
t4.to_euler('ZYX')
t4.to_euler('YXZ',e)
t4.to_euler('XYZ',f)
t4.to_quaternion()
m3.to_quaternion()
neg.to_quaternion()
t4.to_scale()
neg.to_scale()
t4.to_translation()
t4.decompose()
m3.decompose()
t4.median_scale
t4.is_negative
neg.is_negative
r3.is_orthogonal
m3.is_orthogonal
t4.is_orthogonal_axis_vectors
m3.is_identity
Matrix().is_identity
t4.translation
m3.translation
m3[0]
m3[0][2]
m3[1:3]
m3[4]
len(m4)
repr(m3)
str(m3)
m3==m3.copy()
m3!=m2
m3@m3
m4@t4
m3@m4
m3*2
2*m3
m3*m3
m3+m3
m3-sing
m3+1
m3@1
t4.lerp(m4,0.4)
r3.lerp(neg,0.25)
m2.lerp(m2,0.5)
Matrix.Rotation(0.7,3,'X')
Matrix.Rotation(0.7,4,'Y')
Matrix.Rotation(0.7,2,'Z')
Matrix.Rotation(9.7,3,(1,2,3))
Matrix.Rotation(0.7,3)
Matrix.Rotation(0.7,5,'X')
Matrix.Translation((1,2,3))
Matrix.Diagonal((1,2,3))
Matrix.Diagonal((1,2,3,4))
Matrix.Scale(2.5,3)
Matrix.Scale(2.5,4,(1,2,3))
Matrix.Scale(2,2,(1,1))
Matrix.OrthoProjection('XZ',3)
Matrix.OrthoProjection((1,2,3),4)
Matrix.OrthoProjection((1,2),2)
Matrix.OrthoProjection('X',3)
Matrix.Shear('XY',3,(0.5,0.25))
Matrix.Shear('X',2,0.5)
Matrix.Shear('YZ',4,(1,2))
Matrix.Shear('Q',3,(1,2))
Matrix.Identity(3)
Matrix.LocRotScale((1,2,3),q,None)
Matrix.LocRotScale(None,r3,(1,2,3))
Matrix.LocRotScale(None,3,None)
Matrix(1)
Matrix(((1,2),(3,)))
m=m3.copy(); m[0][1]=7; m
m=m3.copy(); m[1]=(7,8,9); m
m=m3.copy(); m[0:2]=((7,8,9),(1,1,1)); m
m=m4.copy(); m.translation=(7,8,9); m
m=m3.copy(); m.transpose(); m
m=m3.copy(); m.invert(); m
m=sing.copy(); m.invert(); m
m=sing.copy(); m.invert_safe(); m
m=m3.copy(); m.adjugate(); m
m=m3.copy(); m.normalize(); m
m=m3.copy(); m.identity(); m
m=m3.copy(); m.zero(); m
m=m3.copy(); m.resize_4x4(); m
m=m3.copy(); m.rotate(e); m
m=m3.copy(); m@=m3; m
m=m3.copy(); m*=2; m
m=m3.copy(); m+=m3; m
m=m3.copy(); m.freeze(); m.zero()
m3.is_frozen, m3.is_wrapped, m3.owner
sorted(n for n in dir(m3) if n[0]!='_')
""",
    "MatrixAccess": r"""
m3.row[1]
m3.col[1]
m3.col[0:2]
m=m3.copy(); m.col[1]=(7,8,9); m
m=m3.copy(); m.row[1]=(7,8,9); m
m=m3.copy(); m.col[1].x=5; m
m=m3.copy(); m.col[0:2]=((1,2,3),(4,5,6)); m
len(m4.row), len(Matrix.Scale(2,3).col)
[tuple(x) for x in m3.col]
[tuple(x) for x in m3.row]
m3.col[9]
type(m3.col).__name__
""",
    "Quaternion": r"""
Quaternion()
Quaternion((1,2,3))
Quaternion((0,1,0),1.2)
Quaternion((1,2,3),7)
Quaternion((1,2))
Quaternion((0,1,0),"a")
q@p
q@v3
q*2
2*q
q*p
q+p
q-p
-q
q@v2
q+1
q.magnitude
q.angle
q.axis
q.normalized()
q.inverted()
q.conjugated()
q.cross(p)
q.dot(p)
q.rotation_difference(p)
q.slerp(p,0.3)
q.slerp(p,1.3)
q.to_euler()
q.to_euler('YZX')
q.to_euler('XYZ',f)
q.to_matrix()
q.to_axis_angle()
q.to_swing_twist('X')
q.to_swing_twist('Z')
q.to_swing_twist('Q')
q.to_exponential_map()
repr(q)
str(q)
q==p
q.w
q[1:3]
r=q.copy(); r.w=2; r
r=q.copy(); r.normalize(); r
r=q.copy(); r.invert(); r
r=q.copy(); r.conjugate(); r
r=q.copy(); r.negate(); r
r=q.copy(); r.identity(); r
r=q.copy(); r.rotate(p); r
r=q.copy(); r.rotate(e); r
r=q.copy(); r.make_compatible(-p); r
r=q.normalized(); r.angle=1.0; r
r=q.normalized(); r.axis=(1,0,0); r
r=q.copy(); r@=p; r
sorted(n for n in dir(q) if n[0]!='_')
""",
    "Euler": r"""
e.to_matrix()
e.to_quaternion()
f.to_matrix()
f.to_quaternion()
repr(e)
str(e)
e.order
Euler((1,2,3),'ABC')
Euler((1,2))
e==e.copy()
e==f
g=e.copy(); g.x=2; g
g=e.copy(); g.order='XYZ'; g
g=e.copy(); g.order='Q'; g
g=e.copy(); g.zero(); g
g=e.copy(); g.rotate(q); g
g=e.copy(); g.rotate_axis('X',0.5); g
g=e.copy(); g.rotate_axis('Q',0.5); g
g=f.copy(); g.make_compatible(Euler((1,2,3))); g
g=f.copy(); g[0:2]=(1,2); g
Euler()
Euler((1,2,3),'ZYX').to_quaternion()
Euler((1,2,3),'YXZ').to_matrix()
sorted(n for n in dir(e) if n[0]!='_')
""",
    "Color": r"""
c.hsv
c.h
c.s
c.v
c*2
2*c
c/2
c+c
c-c
-c
repr(c)
str(c)
c*c
c+1
c/0
d=c.copy(); d.r=0.5; d
d=c.copy(); d.h=0.1; d
d=c.copy(); d.s=0.9; d
d=c.copy(); d.v=0.3; d
d=c.copy(); d.hsv=(0.3,0.8,0.5); d
d=c.copy(); d[1]=2; d
d=c.copy(); d*=0.5; d
c.from_scene_linear_to_srgb()
c.from_srgb_to_scene_linear()
c.from_scene_linear_to_rec709_linear()
c.from_rec709_linear_to_scene_linear()
c.from_scene_linear_to_xyz_d65()
c.from_xyz_d65_to_scene_linear()
c.from_scene_linear_to_aces()
c.from_aces_to_scene_linear()
c.from_scene_linear_to_acescg()
c.from_acescg_to_scene_linear()
c.from_scene_linear_to_rec2020_linear()
c.from_rec2020_linear_to_scene_linear()
Color()
Color((1,2))
Color("abc")
sorted(n for n in dir(c) if n[0]!='_')
""",
    "bvhtree": r"""
sorted(n for n in dir(mathutils.bvhtree) if n[0]!='_')
""",
    "geometry": r"""
sorted(n for n in dir(mathutils.geometry) if n[0]!='_')
""",
    "interpolate": r"""
sorted(n for n in dir(mathutils.interpolate) if n[0]!='_')
""",
    "kdtree": r"""
sorted(n for n in dir(mathutils.kdtree) if n[0]!='_')
""",
    "noise": r"""
sorted(n for n in dir(mathutils.noise) if n[0]!='_')
""",
}
