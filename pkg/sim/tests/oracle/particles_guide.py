# SPDX-License-Identifier: GPL-3.0-or-later
"""Curve guides that lead particles, hair and children.

The settings of each case stand twice: here, and in particles/guide_tests.blood.
"""
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import particles_hair as hair
from fix import Fix
from particles_common import add_mesh, add_system, drop_systems, matrix, run

f = Fix()
add_mesh(f, hair.plain)
f.add("matrix", "f", matrix(hair.turned))


def guide(name, points, cyclic=False, location=(0, 0, 0), rotation=(0, 0, 0), use_radius=True, **settings):
    """A poly curve: its evaluated points are its own. Every point is x, y, z, tilt, radius, weight."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.use_path = True
    cu.use_radius = use_radius
    sp = cu.splines.new("POLY")
    sp.points.add(len(points) - 1)
    for p, (x, y, z, tilt, radius, weight) in zip(sp.points, points):
        p.co = (x, y, z, 1)
        p.tilt, p.radius, p.weight_softbody = tilt, radius, weight
    sp.use_cyclic_u = cyclic
    ob = bpy.data.objects.new(name, cu)
    ob.location, ob.rotation_euler = location, rotation
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.forcefield_toggle()
    ob.field.type = "GUIDE"
    for k, v in settings.items():
        setattr(ob.field, k, v)
    bpy.context.view_layer.update()
    f.add(f"{name}.points", "f", points)
    f.add(f"{name}.matrix", "f", matrix(ob))
    return ob


T = [3, 8, 15, 22]
M = dict(count=12, frame_start=1, frame_end=8, lifetime=16, lifetime_random=0.3, factor_random=0.4)


def lead(name, **settings):
    bpy.context.scene.frame_set(1)
    add_system(hair.turned, **{**M, **settings})
    run(f, hair.turned, name, T)
    drop_systems(hair.turned)


LINE = [(0, 0, 0, 0, 1, 1), (0.5, 0.2, 1, 0.4, 1.4, 0.9), (1.5, -0.3, 1.6, 1.0, 0.7, 0.5), (2.5, 0.4, 1.2, 1.2, 0.4, 0.8)]
RING = [(1, 0, 0, 0, 1, 1), (0.2, 1.1, 0.4, 0.1, 1.2, 1), (-1, 0.1, 0.8, -0.3, 0.8, 1), (-0.1, -1, 0.3, 0.2, 1, 1),
        (0.7, -0.6, 0.1, 0.1, 1.1, 1)]
a = guide("line", LINE, location=(1, 2, 3), rotation=(0.2, 0.4, 0.1))
lead("along", seed=1)
b = guide("ring", RING, cyclic=True, location=(1.2, 2.2, 2.5), rotation=(0.5, 0, 0), falloff_power=0.7,
          use_max_distance=True, distance_max=2.0, use_guide_path_add=True, use_guide_path_weight=True, guide_free=0.2,
          guide_kink_type="CURL", guide_kink_frequency=2, guide_kink_amplitude=0.2, guide_kink_shape=0.3,
          guide_clump_amount=0.4, guide_clump_shape=0.2, use_radius=False)
lead("both", seed=2, integrator="RK4", subframes=1)
bpy.data.objects.remove(a)
lead("ring_only", seed=6)
b.location = (0.3, -0.4, 0.2)
bpy.context.view_layer.update()
f.add("ring.near", "f", matrix(b))
hair.add(f, "hair", seed=3, hair_step=4)
hair.add(f, "children", seed=4, count=6, child_type="SIMPLE", child_percent=4, child_radius=0.15, apply_effector_to_children=True,
         clump_factor=0.5, use_clump_noise=True, clump_noise_size=0.3, roughness_1=0.05)
hair.add(f, "between", seed=5, count=9, child_type="INTERPOLATED", child_percent=3, apply_effector_to_children=True)
f.save("tests/data/particles_guide.fix")
