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
    bpy.context.scene.keying_sets_all.active_index = -1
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


def edit(case, w):
    editor, op = case["feature"].split(".")[1:]
    obj = drivers.add_object("Subject", None)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    scene = bpy.context.scene
    scene.frame_end = 18
    ad = obj.animation_data_create()
    ad.action = bpy.data.actions.new("Test")
    f = ad.action.fcurve_ensure_for_datablock(obj, "location", index=0)
    coords = case["coords"]
    f.keyframe_points.add(len(coords) // 2)
    for i, k in enumerate(f.keyframe_points):
        k.co = coords[i * 2:i * 2 + 2]
        k.interpolation = "LINEAR" if case.get("linear") else "BEZIER"
        k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
        k.select_control_point = k.select_left_handle = k.select_right_handle = i in case["selected"]
    props = case.get("props", {})
    if props.get("type") == "CLEAR_CYCLIC":
        f.modifiers.new("CYCLES")
    f.update()
    f.select = True
    if op == "samples_to_keys":
        f.convert_to_samples(1, 19)
    if case.get("tools"):
        scene.timeline_markers.clear()
        scene.timeline_markers.new("One", frame=5).select = True
        scene.timeline_markers.new("Two", frame=16).select = op == "select_column"
        for i, k in enumerate(f.keyframe_points):
            k.type = ("KEYFRAME", "EXTREME", "BREAKDOWN", "JITTER", "MOVING_HOLD", "GENERATED")[i % 6]
        scene.frame_set(9)
    bpy.context.view_layer.update()

    def state():
        names, points = curves(obj)
        states, values = [], []
        for l in ad.action.layers:
            for s in l.strips:
                for b in s.channelbags:
                    for curve in b.fcurves:
                        states.append(curve.extrapolation)
                        states.extend(m.type for m in curve.modifiers)
                        states.extend(k.easing for k in curve.keyframe_points)
                        values.extend(x for sample in curve.sampled_points for x in sample.co)
                        values.extend(curve.evaluate(t) for t in case["at"])
        return names, [scene.frame_current, *points], states, values

    with drivers.window_override("FCURVES" if editor == "graph" else "DOPESHEET"):
        if case.get("tools") and editor == "graph":
            bpy.context.space_data.cursor_position_y = 1.75
        if op in {"copy", "paste"}:
            if "FINISHED" not in getattr(bpy.ops, editor).copy():
                raise ValueError("copy did not finish")
            scene.frame_set(12)
            op = "paste"
        before = state()
        result = getattr(getattr(bpy.ops, editor), op)(**props)
        if "FINISHED" not in result and not (case.get("tools") and "CANCELLED" in result):
            raise ValueError(f"{op}: {result}")
        after = state()
        if case.get("tools"):
            scene.timeline_markers.clear()
            if editor == "graph":
                bpy.context.space_data.cursor_position_y = 0.0
    names, keys, states, values = after
    output = {"channels": items.text(names), "keys": items.values(keys, w),
              "state": items.text(states), "values": items.values(values, w)}
    if case.get("tools"):
        output["status"] = items.text(sorted(result))
    return {"changed": before != after, "out": output}
