# SPDX-License-Identifier: GPL-3.0-or-later
"""blender -b --factory-startup --python-exit-code 1 -P pkg/blend_ops/tools/check_constraints.py -- /tmp/anew"""
import random
import subprocess
import sys
import tempfile
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "anim/tools"))
from constraint_common import settings, shuffle

TYPES = ("COPY_LOCATION COPY_ROTATION COPY_SCALE COPY_TRANSFORMS LIMIT_DISTANCE LIMIT_LOCATION LIMIT_ROTATION "
         "LIMIT_SCALE MAINTAIN_VOLUME TRANSFORM DAMPED_TRACK LOCKED_TRACK TRACK_TO STRETCH_TO CHILD_OF "
         "FLOOR PIVOT FOLLOW_PATH CLAMP_TO ACTION SHRINKWRAP").split()


def build():
    random.seed(321)
    cube = bpy.context.object
    for frame, x in [(1, -1), (11, 4)]:
        cube.location.x = x
        cube.keyframe_insert("location", index=0, frame=frame)
    curve = bpy.data.curves.new("Path", "CURVE")
    curve.dimensions = "3D"
    curve.use_path = True
    spline = curve.splines.new("POLY")
    spline.points.add(2)
    for point, co in zip(spline.points, [(0, 0, 0, 1), (1, 1, 2, 1), (2, -1, 0, 1)]):
        point.co = co
    path = bpy.data.objects.new("Path", curve)
    bpy.context.scene.collection.objects.link(path)
    for kind in TYPES:
        ob = bpy.data.objects.new(kind, None)
        bpy.context.scene.collection.objects.link(ob)
        ob.location = 1, 2, 3
        ob.rotation_euler = .2, .3, .4
        c = ob.constraints.new(kind)
        if hasattr(c, "target"):
            c.target = path if kind in ("FOLLOW_PATH", "CLAMP_TO") else cube
        c.influence = .625
        shuffle(c, {"_x": (-1, 2), "_y": (-1, 2), "_z": (-1, 2), "distance": (1, 4),
                    "offset_factor": (.1, .8), "volume": (.4, 1.6)}, {"set_inverse_pending"})
        if kind == "ACTION":
            c.action = cube.animation_data.action
            c.action_slot = cube.animation_data.action_slot
        if kind == "TRACK_TO":
            c.track_axis, c.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"
        if kind == "COPY_ROTATION":
            c.owner_space = "CUSTOM"
            c.space_object = bpy.data.objects["Light"]
    bpy.context.scene.frame_set(1)


def state():
    result = {}
    for kind in TYPES:
        ob = bpy.data.objects[kind]
        c = ob.constraints[0]
        result[kind] = settings(c, True) | {"is_valid": c.is_valid, "enabled": c.enabled}
        for name in ("target", "space_object", "action", "action_slot"):
            obj = getattr(c, name, None)
            if obj:
                result[kind][name] = obj.identifier if name == "action_slot" else obj.name
        result[kind]["world"] = []
    for frame in (1, 4, 9, 11):
        bpy.context.scene.frame_set(frame)
        for kind in TYPES:
            result[kind]["world"].append([tuple(row) for row in bpy.data.objects[kind].matrix_world])
    return result


def main(program):
    build()
    with tempfile.TemporaryDirectory() as folder:
        src, dst = (str(Path(folder) / name) for name in ("in.blend", "out.blend"))
        bpy.ops.wm.save_as_mainfile(filepath=src, compress=True)
        bpy.ops.wm.open_mainfile(filepath=src)
        before = state()
        subprocess.run([program, src, dst], check=True)
        bpy.ops.wm.open_mainfile(filepath=dst)
        after = state()
        for kind in TYPES:
            for key, value in before[kind].items():
                actual = after[kind][key]
                assert value == actual, (kind, key, value, actual)
        print("All 21 object constraints: settings, targets and four evaluated frames match exactly.")


main(sys.argv[-1])
