# SPDX-License-Identifier: GPL-3.0-or-later
"""Every shape on a still mesh, moving meshes, compounds, animated and deforming bodies, sizes."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rigid_scene import *

fix = Fix()
TILT = (0.3, 0.5, 0.2)
HILLS = grid(8, 8.0, lambda x, y: 0.6 * math.sin(7 * x) * math.cos(6 * y))
GROUND = dict(kind="PASSIVE", shape="MESH")
FLOOR = dict(kind="PASSIVE", shape="BOX", loc=(0, 0, -0.5))
SHAPED = {
    "box": (box(0.5, 0.4, 0.3), "BOX"),
    "sphere": (ico(0.5, 2), "SPHERE"),
    "capsule": (box(0.3, 0.3, 0.8), "CAPSULE"),
    "cylinder": (box(0.5, 0.5, 0.3), "CYLINDER"),
    "cone": (cone(0.5, 0.0, 1.0), "CONE"),
    "hull": (ico(0.5, 1), "CONVEX_HULL"),
    "torus": (torus(0.6, 0.25), "MESH"),
}
for name, (geometry, shape) in SHAPED.items():
    s = Scene(name + "_on_mesh", 50)
    s.body(HILLS, **GROUND)
    s.body(geometry, loc=(0.3, 0.2, 1.8), rot=TILT, shape=shape)
    s.run(fix, keep=2)

for name, floor in {"box": "BOX", "hull": "CONVEX_HULL", "sphere": "SPHERE"}.items():
    s = Scene("torus_on_" + name, 50)
    s.body(box(6, 6, 0.5) if name != "sphere" else ico(3, 2), shape=floor, kind="PASSIVE",
           loc=(0, 0, -0.5 if name != "sphere" else -3))
    s.body(torus(0.6, 0.25), loc=(0.1, 0, 1.2), rot=TILT, shape="MESH")
    s.run(fix, keep=2)

s = Scene("torus_on_torus", 40, substeps_per_frame=5)
s.body(box(6, 6, 0.5), **FLOOR)
s.body(torus(0.6, 0.25), loc=(0, 0, 0.5), shape="MESH")
s.body(torus(0.6, 0.25), loc=(0.3, 0.1, 1.3), rot=TILT, shape="MESH")
s.run(fix, keep=2)

s = Scene("compound", 50)
s.body(box(6, 6, 0.5), **FLOOR)
for k, x in enumerate((0, 0.4)):
    p = s.body(box(0.1, 0.1, 0.1), loc=(x, 0.1, 1.5 + 1.6 * k), rot=TILT, shape="COMPOUND", mass=3)
    s.body(box(0.8, 0.2, 0.2), parent=p, shape="BOX")
    s.body(ico(0.4, 1), parent=p, loc=(0.9, 0, 0.1), shape="SPHERE")
    s.body(cone(0.3, 0, 0.8), parent=p, loc=(-0.8, 0, 0.3), rot=(0, 1, 0), shape="CONVEX_HULL")
s.run(fix, keep=2)

s = Scene("compound_on_mesh", 40)
s.body(HILLS, **GROUND)
p = s.body(box(0.1, 0.1, 0.1), loc=(0.2, 0.1, 1.8), rot=TILT, shape="COMPOUND", mass=3)
s.body(box(0.8, 0.2, 0.2), parent=p, shape="BOX")
s.body(ico(0.4, 1), parent=p, loc=(0.9, 0, 0.1), shape="SPHERE")
s.body(torus(0.5, 0.2), loc=(0.2, 0.2, 3), rot=TILT, shape="MESH")
s.run(fix, keep=2)

s = Scene("animated", 60)
s.body(box(3, 3, 0.2), shape="BOX", kinematic=True, keys=[
    (1, (0, 0, 0), (0, 0, 0), (1, 1, 1)), (30, (1.5, 0, 0.5), (0, 0.15, 0.6), (1, 1, 1)),
    (60, (0, 0, 0), (0, 0, 0), (1.3, 1, 1.5))])
s.body(ico(0.5, 1), kinematic=True, keys=[
    (1, (-3, 0.2, 0.9), (0, 0, 0), (1, 1, 1)), (50, (3, 0.2, 0.9), (0, 3, 0), (1.4, 1.4, 1.4))])
s.body(box(0.4, 0.4, 0.4), loc=(0, 0.1, 1.2), shape="BOX")
s.body(ico(0.4, 1), loc=(1, -0.5, 1.6))
s.run(fix, keep=2)

s = Scene("sized", 50)
s.body(HILLS, scale=(1.2, 0.8, 1.5), **GROUND)
s.body(box(0.5, 0.4, 0.3), loc=(0, 0, 2.6), rot=TILT, scale=(1.5, 0.7, 1.2), shape="BOX")
s.body(ico(0.5, 1), loc=(1.5, 0.5, 2.6), rot=TILT, scale=(0.6, 0.8, 1.2))
s.body(cone(0.5, 0, 1), loc=(-1.5, 0.5, 2.6), rot=TILT, scale=(1.2, 0.8, 1.2), shape="CONE")
s.body(box(0.3, 0.3, 0.8), loc=(-1.5, -1.5, 2.8), rot=TILT, scale=(1.4, 1, 0.8), shape="CAPSULE")
s.body(box(0.5, 0.5, 0.3), loc=(1.5, -1.5, 2.8), rot=TILT, scale=(0.8, 1, 1.5), shape="CYLINDER")
s.body(torus(0.6, 0.25), loc=(0, 1.6, 2.8), rot=TILT, scale=(0.8, 1, 1.5), shape="MESH")
s.run(fix, keep=2)

s = Scene("margins", 50)
s.body(HILLS, use_margin=True, collision_margin=0.1, **GROUND)
s.body(box(0.5, 0.4, 0.3), loc=(0, 0, 2), rot=TILT, shape="BOX", use_margin=True, collision_margin=0.02)
s.body(ico(0.5, 1), loc=(1.5, 0.5, 2), rot=TILT, use_margin=True, collision_margin=0.1)
s.body(cone(0.5, 0, 1), loc=(-1.5, 0.5, 2), rot=TILT, shape="CONE", collision_margin=0.0)
s.body(torus(0.6, 0.25), loc=(0, 1.8, 2), rot=TILT, shape="MESH", collision_margin=0.01)
s.body(plane(0.5), loc=(-1.5, -1.5, 2), rot=TILT)
s.run(fix, keep=2)

s = Scene("deforming", 40)
ob = s.body(grid(6, 5, lambda x, y: 0.0), use_deform=True, mesh_source="DEFORM", **GROUND)
ob.shape_key_add(name="Basis")
key = ob.shape_key_add(name="wave")
for v in key.data:
    v.co.z = 0.8 * math.cos(1.3 * v.co.x) * math.cos(1.1 * v.co.y)
key.value = 0
key.keyframe_insert("value", frame=5)
key.value = 1
key.keyframe_insert("value", frame=20)
key.value = 0
key.keyframe_insert("value", frame=35)
s.body(box(0.4, 0.4, 0.4), loc=(0.2, 0.1, 0.8), shape="BOX")
s.body(ico(0.4, 1), loc=(-1.2, 0.6, 0.8))
s.run(fix, keep=2)

fix.save("tests/data/rigid_meshes.fix")
