# SPDX-License-Identifier: GPL-3.0-or-later
"""blender -b --factory-startup --python-exit-code 1 -P pkg/blend_ops/tools/check_actions.py -- /tmp/anew"""
import subprocess
import sys
import tempfile
from pathlib import Path

import bpy


def snapshot():
    action = bpy.data.actions["Bounce"]
    result = [action.name, tuple(action.frame_range), action.use_cyclic]
    for slot in action.slots:
        result.append((slot.identifier, slot.handle, slot.select, slot.show_expanded))
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for g in bag.groups:
                    result.append((g.name, g.select, g.lock, g.mute, g.show_expanded, g.show_expanded_graph))
                for f in bag.fcurves:
                    result.append((f.select, f.hide, f.lock, f.mute, f.is_valid))
                    result.append((layer.name, bag.slot.handle, f.data_path, f.array_index,
                                   f.group.name if f.group else None, f.extrapolation, f.auto_smoothing))
                    for k in f.keyframe_points:
                        result.append((tuple(k.co), tuple(k.handle_left), tuple(k.handle_right),
                                       k.handle_left_type, k.handle_right_type, k.interpolation, k.easing,
                                       k.type, k.period, k.amplitude, k.back, k.select_control_point))
                    result.extend(tuple(s.co) for s in f.sampled_points)
    cube = bpy.data.objects["Cube"]
    light = bpy.data.lights["Light"]
    for owner in [cube, light]:
        assert owner.animation_data.action == action
        result.append(owner.animation_data.action_slot.identifier)
    for frame in range(1, 25):
        bpy.context.scene.frame_set(frame)
        result.append((*cube.location, light.energy))
    return result


def main(program):
    action = bpy.data.actions.new("Bounce")
    action.use_frame_range = True
    action.frame_start, action.frame_end = 1, 23
    action.use_cyclic = True
    cube = bpy.data.objects["Cube"]
    light = bpy.data.lights["Light"]
    for owner, path in [(cube, "location"), (light, "energy")]:
        owner.animation_data_create().action = action
        for frame, value in [(1, 2), (13, 8), (23, 4)]:
            setattr(owner, path, (value, -value, 2 * value) if owner == cube else value * 10)
            owner.keyframe_insert(path, frame=frame, group="Motion")
    curves = action.layers[0].strips[0].channelbag(cube.animation_data.action_slot).fcurves
    curves[0].keyframe_points[1].type = "BREAKDOWN"
    curves[0].group.show_expanded = True
    curves[1].select = False
    curves[1].hide = True
    action.slots[0].select = True
    action.slots[1].show_expanded = False
    curves[1].keyframe_points[0].interpolation = "BOUNCE"
    curves[1].keyframe_points[0].easing = "EASE_IN"
    curves[2].convert_to_samples(1, 24)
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
        print("Shared action, slot bindings, key metadata, samples and 24 evaluated frames match exactly.")


main(sys.argv[-1])
