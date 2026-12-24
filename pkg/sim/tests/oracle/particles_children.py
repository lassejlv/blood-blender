# SPDX-License-Identifier: GPL-3.0-or-later
"""The paths of children: simple and interpolated, clump, kink, roughness, twist and length.

The settings of each case stand twice: here, and in particles/child_tests.blood.
"""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import particles_hair as hair
from fix import Fix
from particles_common import add_mesh, matrix

f = Fix()
add_mesh(f, hair.plain)
f.add("mesh.group", "f", [hair.group.weight(i) for i in range(len(hair.me.vertices))])
f.add("matrix", "f", matrix(hair.turned))
C = dict(count=6, child_type="SIMPLE", child_percent=4, child_radius=0.15)
I = dict(count=9, child_type="INTERPOLATED", child_percent=3)
S = [(0, 0.2), (0.4, 0.9), (1, 0.1)]


def add(name, base=C, **settings):
    hair.add(f, name, **{**base, **settings})


add("simple", seed=1, child_seed=4, child_roundness=0.5)
add("simple_turned", where="turned", seed=2, use_emit_random=False)
add("clump", seed=3, clump_factor=0.6, clump_shape=0.3, kink="NO")
add("clump_roots", seed=4, clump_factor=-0.7, clump_shape=-0.4, groups=["clump"])
add("clump_curve", seed=5, curves=dict(clump=S), use_clump_noise=True, clump_noise_size=0.3)
add("clump_noise", I, seed=6, clump_factor=0.8, use_clump_noise=True, clump_noise_size=0.2)
K = dict(kink_frequency=3.0, kink_amplitude=0.1)
add("curl", seed=7, kink="CURL", kink_shape=0.3, kink_flat=0.2, clump_factor=0.5, kink_amplitude_clump=0.6, **K)
add("curl_between", I, seed=8, where="turned", kink="CURL", kink_axis="X", **K)
add("radial", seed=9, kink="RADIAL", kink_flat=0.5, kink_shape=-0.5, **K)
add("radial_between", I, seed=10, kink="RADIAL", groups=["kink"], **K)
add("wave", seed=11, kink="WAVE", kink_flat=0.3, kink_axis="Y", kink_shape=-0.4, **K)
add("wave_between", I, seed=12, kink="WAVE", **K)
add("braid", seed=13, count=9, where="turned", kink="BRAID", kink_shape=0.2, **K)
add("braid_between", I, seed=14, kink="BRAID", kink_shape=-0.5, **K)
add("spiral", seed=15, child_seed=2, kink="SPIRAL", kink_shape=0.4, kink_extra_steps=6, extra=6, kink_amplitude_random=0.5,
    kink_axis_random=0.7, child_length=0.6, child_length_threshold=0.5, clump_factor=0.3, **K)
add("spiral_between", I, seed=16, kink="SPIRAL", kink_axis="X", kink_extra_steps=5, extra=5, kink_frequency=1.5,
    kink_amplitude=-0.1)
add("rough", seed=17, where="turned", roughness_1=0.1, roughness_1_size=0.4, roughness_2=0.08, roughness_2_size=0.7,
    roughness_2_threshold=0.3, roughness_endpoint=0.05, roughness_end_shape=2.0)
add("rough_between", I, seed=18, roughness_1=0.1, roughness_1_size=1.3, roughness_2=0.1, roughness_endpoint=0.1,
    groups=["roughness_1", "roughness_2", "roughness_end"])
add("rough_curve", seed=19, roughness_1=0.2, roughness_1_size=0.5, roughness_2=0.3, curves=dict(roughness=S))
add("twist", seed=20, twist=1.5, clump_factor=0.2)
add("twist_curve", seed=21, twist=-2.5, curves=dict(twist=S), groups=["twist"])
add("length", seed=22, length_random=0.6, child_length=0.5, child_length_threshold=0.4, groups=["length"])
add("between", I, seed=23, child_seed=3)
add("between_turned", I, seed=24, where="turned", use_emit_random=False, child_percent=4, groups=["density"])
add("parting", I, seed=25, child_parting_factor=0.8, child_parting_min=5, child_parting_max=40, factor_random=0.12)
add("parting_long", I, seed=26, child_parting_factor=1.0, child_parting_min=0.1, child_parting_max=0.1,
    create_long_hair_children=True, factor_random=0.12)
add("long", I, seed=27, where="turned", create_long_hair_children=True, factor_random=0.1)
add("virtual", I, seed=28, count=12, child_percent=5, virtual_parents=0.6, clump_factor=0.5, kink="CURL", **K)
add("vertices", I, seed=29, emit_from="VERT", count=12)
add("volume", seed=30, emit_from="VOLUME", clump_factor=0.4)
bpy.ops.object.effector_add(type="WIND", rotation=(0.9, 0.3, 0.0))
wind = bpy.context.object
wind.field.strength = 0.6
wind.field.flow = 0.2
bpy.context.view_layer.update()
f.add("wind.matrix", "f", matrix(wind))
add("blown", I, seed=31, apply_effector_to_children=True, groups=["field"])
add("blown_beside", seed=32, apply_effector_to_children=True, clump_factor=0.3, size_random=0.4)
f.save("tests/data/particles_children.fix")
