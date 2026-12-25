# SPDX-License-Identifier: GPL-3.0-or-later
"""blender -b --factory-startup -P pkg/core/fixtures/nla.py"""
import json
from pathlib import Path
import bpy

o = bpy.context.object
ad = o.animation_data_create()
for i, values in enumerate([(1, 5), (-1, 2)]):
    a = bpy.data.actions.new(f"Move{i}")
    ad.action = a
    f = a.fcurve_ensure_for_datablock(o, "location", index=0)
    for t, v in zip([1, 9], values):
        f.keyframe_points.insert(t, v)
    f.update()
    ad.action = None
    strip = ad.nla_tracks.new().strips.new(a.name, 3 + i * 2, a)
    strip.action_slot = a.slots[0]
    if i == 0:
        strip.scale = 1.5
        strip.repeat = 2
    else:
        strip.blend_type = "ADD"
        strip.extrapolation = "NOTHING"
        strip.use_reverse = True
samples = []
for frame in [1, 3, 5, 7, 11, 13, 14, 17, 24, 27, 30]:
    bpy.context.scene.frame_set(frame)
    samples.append(o.location.x)
Path(__file__).with_suffix(".json").write_text(json.dumps(samples, indent=2) + "\n")
