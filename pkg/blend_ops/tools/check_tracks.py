# SPDX-License-Identifier: GPL-3.0-or-later
"""blender -b --factory-startup --python-exit-code 1 -P pkg/blend_ops/tools/check_tracks.py -- /tmp/anew"""
import subprocess
import sys
import tempfile
from pathlib import Path

import bpy


def build():
    o = bpy.context.object
    ad = o.animation_data_create()
    for i, values in enumerate([(1, 5), (-1, 2)]):
        a = bpy.data.actions.new(f"Move{i}")
        ad.action = a
        for t, v in zip([1, 9], values):
            o.location.x = v
            o.keyframe_insert("location", index=0, frame=t)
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
            strip.blend_in = 2
    light = bpy.data.lights["Light"]
    driver = light.driver_add("energy").driver
    driver.type = "SCRIPTED"
    var = driver.variables.new()
    var.type = "TRANSFORMS"
    var.name = "offset"
    var.targets[0].id = o
    var.targets[0].transform_type = "LOC_X"
    var = driver.variables.new()
    var.type = "SINGLE_PROP"
    var.name = "power"
    var.targets[0].id = o
    var.targets[0].data_path = '["power"]'
    o["power"] = 120.5
    driver.expression = "power * (offset + 1) + frame"


def snapshot():
    ob = bpy.data.objects["Cube"]
    light = bpy.data.lights["Light"]
    result = []
    for track in ob.animation_data.nla_tracks:
        for strip in track.strips:
            result.append((track.name, strip.name, strip.action.name, strip.action_slot.identifier,
                           strip.frame_start, strip.frame_end, strip.action_frame_start,
                           strip.action_frame_end, strip.repeat, strip.scale, strip.blend_type,
                           strip.extrapolation, strip.blend_in, strip.blend_out, strip.use_reverse))
    for f in light.animation_data.drivers:
        result.append((f.data_path, f.array_index, f.driver.expression))
        for v in f.driver.variables:
            result.append((v.name, v.type))
            for t in v.targets:
                result.append((t.id.name, t.data_path, t.transform_type, t.transform_space))
    for frame in range(1, 31):
        bpy.context.scene.frame_set(frame)
        result.append((ob.location.x, light.energy))
    return result


def main(program):
    build()
    with tempfile.TemporaryDirectory() as folder:
        src, dst = (str(Path(folder) / name) for name in ("in.blend", "out.blend"))
        bpy.ops.wm.save_as_mainfile(filepath=src, compress=True)
        before = snapshot()
        subprocess.run([program, src, dst], check=True)
        bpy.ops.wm.open_mainfile(filepath=dst)
        after = snapshot()
        assert len(before) == len(after), (len(before), len(after))
        for i, (a, b) in enumerate(zip(before, after)):
            assert a == b, (i, a, b)
        print("Two NLA tracks, driver targets and 30 evaluated frames match exactly.")


main(sys.argv[-1])
