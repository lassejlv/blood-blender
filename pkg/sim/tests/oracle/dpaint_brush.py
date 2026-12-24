# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender dynamicpaint.cc brush settings and particle-system brushes, on a vertex canvas."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dpaint import case, f, NAMES

for direction in ("CANVAS", "BRUSH"):
    case(direction.lower(), "PAINT", 6, brush=dict(paint_source="DISTANCE", use_proximity_project=True,
         paint_distance=0.5, ray_direction=direction))
for inverse, negative in ((True, False), (False, True), (True, True)):
    case(f"volume{int(inverse)}{int(negative)}", "PAINT", 6, brush=dict(paint_source="VOLUME_DISTANCE",
         paint_distance=0.25, invert_proximity=inverse, use_negative_volume=negative))
case("scaled", "DISPLACE", 6, scale=(1.2, 0.9, 1.5))
case("force", "PAINT", 6, surface=dict(use_drip=True), force=3.0)
case("two", "PAINT", 6, brush=dict(paint_source="POINT", paint_distance=0.4, paint_alpha=0.7), second=True)
for name, own, random in (("fixed", False, 0.0), ("own", True, 0.0), ("random", True, 0.6)):
    case(name, "PAINT", 6, brush=dict(paint_source="PARTICLE_SYSTEM", use_particle_radius=own),
         particles=dict(count=28, frame_start=1, frame_end=4, particle_size=0.17, size_random=random, normal_factor=0.35))
case("particle_speed", "PAINT", 6, brush=dict(paint_source="PARTICLE_SYSTEM", use_velocity_color=True, velocity_max=0.4),
     particles=dict(count=20, frame_start=1, frame_end=3, normal_factor=0.8))
f.add("names", "b", list(",".join(NAMES).encode()))
f.save("tests/data/dpaint_brush.fix")
