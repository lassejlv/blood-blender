# SPDX-License-Identifier: GPL-3.0-or-later
"""blender -b --factory-startup -P pkg/core/fixtures/drivers.py"""
import json
from pathlib import Path
import bpy

scene = bpy.context.scene
owner = bpy.context.object
target = bpy.data.objects.new("Target", None)
other = bpy.data.objects.new("Other", None)
for ob in [target, other]:
    scene.collection.objects.link(ob)
target.location = 1, 2, 3
target.rotation_euler.z = .31
other.rotation_euler.x = 1.4
other.location = -3, .25, 1
target.parent = other
target["strength"] = 1.25
for i, groups in enumerate([
    [("SINGLE_PROP", "amount"), ("TRANSFORMS", "offset")],
    [("ROTATION_DIFF", "angle"), ("LOC_DIFF", "distance")],
    [("CONTEXT_PROP", "start")],
]):
    f = owner.driver_add("location", i)
    d = f.driver
    d.type = "SCRIPTED"
    for kind, name in groups:
        v = d.variables.new()
        v.name, v.type = name, kind
        if kind == "CONTEXT_PROP":
            v.targets[0].data_path = "frame_start"
            continue
        v.targets[0].id = target
        if kind == "SINGLE_PROP":
            v.targets[0].data_path = '["strength"]'
        if kind == "TRANSFORMS":
            v.targets[0].transform_type = "LOC_Z"
        if kind in {"LOC_DIFF", "ROTATION_DIFF"}:
            v.targets[1].id = other
    d.expression = ["amount * offset", "distance - angle", "start + frame / 4"][i]
results = []
for frame in [2, 7, 21]:
    target.location.x = frame / 3
    target.location.y = frame / 5
    scene.frame_set(frame)
    results.append(list(owner.location))
Path(__file__).with_suffix(".json").write_text(json.dumps(results, indent=2) + "\n")
