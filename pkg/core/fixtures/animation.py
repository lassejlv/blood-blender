# SPDX-License-Identifier: GPL-3.0-or-later
"""blender -b --factory-startup -P pkg/core/fixtures/animation.py"""
import json
from pathlib import Path

import bpy

scene = bpy.context.scene
parent = bpy.data.objects["Cube"]
child = bpy.data.objects["Light"]
child.parent = parent
child.location = (1, 2, 3)
keys = [(1, -3, 40), (12, 4, 100), (21, 1, 15)]
for frame, x, watts in keys:
    parent.location.x = x
    parent.keyframe_insert("location", index=0, frame=frame)
    child.data.energy = watts
    child.data.keyframe_insert("energy", frame=frame)

samples = []
for time in (1, 3.25, 3.75, 8, 12, 21, 22, 16.5, 1):
    scene.frame_set(int(time), subframe=time % 1)
    samples.append([time, parent.location.x, child.matrix_world.translation.x, child.data.energy])

Path(__file__).with_suffix(".json").write_text(json.dumps(samples, indent=2) + "\n")
