# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare object-space bake results after a world transform clipboard round trip."""
import fcntl
from pathlib import Path
import runpy
import tempfile

import bpy
import drivers
import items

curves = runpy.run_path(str(Path(__file__).with_name("oracle.py")))["curves"]


def world(case, w):
    scene = bpy.context.scene
    scene.use_preview_range = False
    scene.frame_start, scene.frame_end = 2, 9
    source = drivers.add_object("Source", None)
    source.select_set(True)
    bpy.context.view_layer.objects.active = source
    for t, v in ((1, 2), (5, -3), (9, 4)):
        source.location.x = v
        source.keyframe_insert("location", index=0, frame=t)
    scene.frame_set(13)
    props = case["props"]
    with drivers.window_override(), open(Path(tempfile.gettempdir()) / "blood-parity-world.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        result = bpy.ops.anim.world_space_copy(range_mode=props.get("range_mode", "CUSTOM"), start=3, end=7)
        if "FINISHED" not in result:
            raise ValueError(result)
        source.select_set(False)
        target = drivers.add_object("Target", None)
        parent = drivers.add_object("Parent", None)
        target.parent = parent
        parent.location = 1.5, 2, 0
        target.select_set(True)
        bpy.context.view_layer.objects.active = target
        bpy.context.view_layer.update()
        result = bpy.ops.anim.world_space_paste(offset=props.get("offset", "NONE"))
        if "FINISHED" not in result:
            raise ValueError(result)
    names, keys = curves(target)
    restored = scene.frame_current
    matrices = []
    for frame in case["at"]:
        scene.frame_set(frame)
        matrices.append(drivers.evaluated(target).matrix_world.copy())
    scene.frame_start, scene.frame_end = 1, 250
    return {"changed": bool(keys), "out": {"channels": items.text(names), "keys": items.values([restored, *keys], w),
                                            "world": items.transforms(matrices, w)}}


def rotation(case, w):
    obj = drivers.add_object("Subject", None)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    scene = bpy.context.scene
    for i in range(0, len(case["keys"]), 4):
        time, x, y, z = case["keys"][i:i + 4]
        obj.rotation_euler = (x, y, z)
        obj.keyframe_insert("rotation_euler", frame=time, group="Object Transforms")
    scene.frame_set(1)
    before = curves(obj)
    graph = case["feature"] == "op.graph.euler_filter"
    with drivers.window_override("FCURVES" if graph else "VIEW_3D"):
        if graph:
            result = bpy.ops.graph.euler_filter()
        else:
            result = bpy.ops.anim.rotation_mode_convert(**case["props"])
        if "FINISHED" not in result:
            raise ValueError(result)
    after = curves(obj)
    names, keys = after
    restored = scene.frame_current
    matrices = []
    obj.update_tag(refresh={"OBJECT"})
    for frame in case["at"]:
        scene.frame_set(frame)
        matrices.append(drivers.evaluated(obj).matrix_world.copy())
    return {"changed": after != before or obj.rotation_mode != "XYZ",
            "out": {"channels": items.text(names), "keys": items.values([restored, *keys], w),
                    "mode": items.text([obj.rotation_mode]), "world": items.transforms(matrices, w)}}
