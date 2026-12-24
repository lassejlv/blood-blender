# SPDX-License-Identifier: GPL-3.0-or-later
"""What Blender does around the simulation.

`sweep`: `RigidBodyWorld.convex_sweep_test` with bodies of every convex shape in a small scene.
`volume`: what "Calculate Mass" uses, as masses at a density of one. `fields`: bodies pushed by
force fields. `posed`: the matrices of objects that bodies move. `sources`: bodies whose base, deformed
and final meshes differ, the last of the hulls with a flat final one."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rigid_scene import *

fix = Fix()
s = Scene("sweep", 6)
s.body(grid(8, 12.0, lambda x, y: 0.6 * math.sin(7 * x) * math.cos(6 * y)), kind="PASSIVE", shape="MESH", loc=(0, 0, -1))
STILL = dict(kind="PASSIVE", rot=(0.3, 0.2, 0.5))
s.body(box(0.5, 0.6, 0.7), loc=(-3, -2, 1), shape="BOX", **STILL)
s.body(ico(0.7, 1), loc=(-3, 2, 1), shape="CONVEX_HULL", **STILL)
s.body(ico(0.7, 2), loc=(0, 2, 1), shape="SPHERE", **STILL)
s.body(torus(0.8, 0.3), loc=(3, 2, 1), rot=(0.3, 0.2, 0.5), shape="MESH", kinematic=True)
p = s.body(box(0.1, 0.1, 0.1), loc=(3, -2, 1), shape="COMPOUND", **STILL)
s.body(box(0.8, 0.2, 0.2), parent=p, shape="BOX")
s.body(cone(0.5, 0, 0.8), parent=p, loc=(-0.6, 0, 0.6), shape="CONE")
casts = [s.body(g, loc=(3 * i - 7, 8, 5), rot=(0.4 * i, 0.3, 0.1), shape=shape) for i, (g, shape) in enumerate([
    (box(0.3, 0.2, 0.4), "BOX"), (ico(0.3, 2), "SPHERE"), (box(0.2, 0.2, 0.5), "CAPSULE"),
    (box(0.3, 0.3, 0.2), "CYLINDER"), (cone(0.3, 0, 0.7), "CONE"), (ico(0.4, 1), "CONVEX_HULL"),
    (torus(0.4, 0.1), "MESH")])]
s.run(fix)

rng = random.Random(7)
obs = list(s.rbw.collection.all_objects)
who, lines, out, hits = [], [], [], []
for k in range(140):
    ob = casts[k % 7]
    goal = obs[1 + k % 5]
    a = [rng.uniform(-5, 5), rng.uniform(-4, 4), rng.uniform(2.5, 5)]
    b = [g + rng.uniform(-0.6, 0.6) - 0.3 * x for g, x in zip(goal.location, a)] if k % 4 else [a[0], a[1], -4]
    try:
        r = s.rbw.convex_sweep_test(object=ob, start=a, end=b)
    except RuntimeError:  # not convex
        r = [(0, 0, 0)] * 3 + [-2]
    who.append(obs.index(ob))
    lines.append(a + b)
    out.append([*r[0], *r[1], *r[2]])
    hits.append(r[3])
fix.add("sweep/who", "i", who)
fix.add("sweep/lines", "f", lines)
fix.add("sweep/out", "f", out)
fix.add("sweep/hits", "i", hits)
print("hits", hits.count(1), "misses", hits.count(0), "refused", hits.count(-2))

v = Scene("volume", 2)
for shape in SHAPES:
    for geometry in (box(0.5, 0.4, 0.3), ico(0.8, 2), cone(0.7, 0.2, 1.0), torus(1.0, 0.3)):
        v.body(geometry, loc=(1, 2, 3), rot=(0.4, 0.3, 0.1), scale=(1.5, 0.7, -1.2), shape=shape)
v.run(fix)
v.scene.frame_set(1)
for ob in bpy.data.objects:
    ob.select_set(True)
bpy.context.view_layer.objects.active = bpy.data.objects[0]
bpy.ops.rigidbody.mass_calculate(material="Custom", density=1.0)
fix.add("volume/mass", "f", [ob.rigid_body.mass for ob in v.rbw.collection.all_objects])

w = Scene("fields", 50, gravity=(0, 0, -2))
w.body(box(9, 9, 0.5), kind="PASSIVE", shape="BOX", loc=(0, 0, -2))
w.body(ico(0.4, 1), loc=(1.5, 0.3, 0.2), rot=(0.1, 0.2, 0.3))
w.body(box(0.4, 0.3, 0.3), loc=(-2, 0.5, -0.5), shape="BOX", mass=2)
w.body(box(0.3, 0.3, 0.3), loc=(4, 4, 1), shape="BOX", use_deactivation=True, use_start_deactivated=True)
fields = [("FORCE", 12.0, 1.0, (0.2, 0.1, 0.5)), ("VORTEX", 3.0, 0.5, (-1, 0, 0)), ("DRAG", 0.6, 0.0, (0, 0, 0))]
mats = []
for kind, strength, power, loc in fields:
    bpy.ops.object.effector_add(type=kind, location=loc, rotation=(0.2, 0.1, 0))
    ob = bpy.context.object
    ob.field.strength, ob.field.falloff_power = strength, power
    if kind == "DRAG":
        ob.field.harmonic_damping = 0.3
    bpy.context.view_layer.update()
    mats.append(np.array(ob.matrix_world, np.float32).T.ravel())
w.run(fix, keep=3)
fix.add("fields/field_m", "f", mats)

w = Scene("posed", 30)
w.body(box(9, 9, 0.5), kind="PASSIVE", shape="BOX", loc=(0, 0, -2))
for i in range(3):
    w.body(box(0.4, 0.3, 0.5), loc=(1.5 * i, 0, 0.5 * i), rot=(0.5 * i, 0.4, 0.2 * i), scale=(1 + 0.3 * i, 0.8, 1.7))
w.run(fix, matrices=True)

w = Scene("sources", 40)
w.body(box(9, 9, 0.5), kind="PASSIVE", shape="BOX", loc=(0, 0, -2), rot=(0.1, 0.05, 0))
base, final = ico(0.4, 1), cone(0.5, 0.2, 0.6, 4)
wide = [(2 * x, y, 0.5 * z) for x, y, z in base[0]]
for i, shape in enumerate(["BOX", "SPHERE", "CONVEX_HULL", "MESH"]):
    for j, source in enumerate(["BASE", "DEFORM", "FINAL"]):
        w.body(base, deform=wide, final=final, loc=(2 * i - 3, 2 * j - 2, 0), rot=(0.4, 0.3, 0.1), shape=shape,
               mesh_source=source)
w.body(base, deform=wide, final=plane(0.4), loc=(5, 0, 0), rot=(0.4, 0.3, 0.1), mesh_source="BASE")
w.run(fix, keep=3)
fix.save("tests/data/rigid_more.fix")
