# SPDX-License-Identifier: GPL-3.0-or-later
"""Time Blender's dynamicpaint.cc on the same trail as benches/dpaint.blood."""
import os
import sys
import time

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dpaint

dpaint.N = 128
times = []
for _ in range(5):
    scene, canvas, _, surface, _ = dpaint.setup(
        "PAINT", 31, path=((-0.75, 0, 0), (0.75, 0, 0)), surface=dict(use_spread=True, spread_speed=0.5),
        brush=dict(paint_source="POINT", paint_distance=0.3))
    for v in canvas.data.vertices:
        v.co.z = 0
    canvas.data.update()
    bpy.ops.dpaint.output_toggle(output="A")
    start = time.perf_counter()
    for frame in range(1, 32):
        scene.frame_set(frame)
    times.append(1000 * (time.perf_counter() - start))
    mesh = canvas.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    colors = mesh.color_attributes[surface.output_name_a].data
    print("center alpha", next(colors[l.index].color_srgb[3] for l in mesh.loops if l.vertex_index == 8256))
print("31 frames (ms)", times, "median", sorted(times)[2])
