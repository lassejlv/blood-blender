# SPDX-License-Identifier: GPL-3.0-or-later
"""blender -b --factory-startup -P pkg/core/fixtures/constraints.py"""
import json
from pathlib import Path
import bpy

owner = bpy.context.object
target = bpy.data.objects.new("Target", None)
bpy.context.scene.collection.objects.link(target)
owner.location = (2, -1, 0.5)
for frame, location in [(1, (4, -2, 6)), (9, (-3, 5, 2))]:
    target.location = location
    target.keyframe_insert("location", frame=frame)
copy = owner.constraints.new("COPY_LOCATION")
copy.target = target
copy.influence = .25
track = owner.constraints.new("TRACK_TO")
track.target = target
track.track_axis = "TRACK_NEGATIVE_Z"
track.up_axis = "UP_Y"
matrices = []
for frame in (1, 5, 9, 3):
    bpy.context.scene.frame_set(frame)
    matrices.append([list(row) for row in owner.matrix_world])
Path(__file__).with_suffix(".json").write_text(json.dumps(matrices, indent=2) + "\n")
