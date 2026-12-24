# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare the keys, handles and evaluated transforms written by Blender's operators."""
import bpy
import drivers
import items


def curves(ob):
    data = ob.animation_data
    names, points = [], []
    if not data or not data.action:
        return names, points
    names.extend([data.action.name, data.action_slot.identifier])
    for layer in data.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(data.action_slot)
            if not bag:
                continue
            for f in bag.fcurves:
                group = f.group.name if f.group else ""
                names.append(f"{f.data_path}[{f.array_index}] {group} {len(f.keyframe_points)}")
                for k in f.keyframe_points:
                    names.append(f"{k.interpolation} {k.handle_left_type} {k.handle_right_type} {k.type}")
                    points.extend([*k.handle_left, *k.co, *k.handle_right])
                    points.extend([int(k.select_left_handle), int(k.select_control_point), int(k.select_right_handle)])
    return names, points


def keys(case, w):
    op = case["feature"].split(".")[-1]
    obj = drivers.add_object("Subject", None)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    scene = bpy.context.scene
    with drivers.window_override():
        bpy.ops.anim.keyframe_insert()
        scene.frame_set(9)
        for path in ("location", "rotation_euler", "scale"):
            setattr(obj, path, case[path])
        if not op.startswith("keyframe_insert"):
            bpy.ops.anim.keyframe_insert()
    before = (curves(obj), scene.frame_current)
    with drivers.window_override("CLIP_EDITOR" if op == "change_frame" else "VIEW_3D"):
        result = getattr(bpy.ops.anim, op)(**case.get("props", {}))
        if "FINISHED" not in result:
            raise ValueError(f"{op}: {result}")
    names, points = curves(obj)
    frame = scene.frame_current
    matrices = []
    for t in (frame, 1, 4, 7, 9):
        scene.frame_set(t)
        matrices.append(drivers.evaluated(obj).matrix_world.copy())
    return {"changed": before != ((names, points), frame),
            "out": {"channels": items.text(names), "keys": items.values([frame, *points], w),
                    "motion": items.transforms(matrices, w)}}
