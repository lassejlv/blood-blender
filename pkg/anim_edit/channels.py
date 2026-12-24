# SPDX-License-Identifier: GPL-3.0-or-later
import bpy
import drivers
import items


def state(ad, bag):
    names = []
    fields = [int(ad is not None and ad.action is not None), len(ad.nla_tracks) if ad else 0, len(bag.groups), len(bag.fcurves)]
    for g in bag.groups:
        names.append(g.name)
        fields.extend(map(int, (g.select, g.show_expanded, g.lock, g.mute)))
    for f in bag.fcurves:
        names.extend([f.data_path, f.group.name if f.group else ""])
        fields.extend([f.array_index, int(f.select), int(f.hide), int(f.mute), int(f.lock), int(f.is_valid), len(f.keyframe_points)])
        for k in f.keyframe_points:
            names.extend([k.interpolation, k.handle_left_type, k.handle_right_type])
            fields.extend([*k.handle_left, *k.co, *k.handle_right, int(k.select_control_point)])
        fields.extend(f.evaluate(t / 2) for t in range(1, 20))
    return names, fields


def edit(case, w):
    editor, op = case["feature"].split(".")[1:]
    o = drivers.add_object("Subject", None)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    ad = o.animation_data_create()
    a = ad.action = bpy.data.actions.new("Test")
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 10
    for path in ("location", "scale"):
        for i in range(3):
            f = a.fcurve_ensure_for_datablock(o, path, index=i, group_name="Pose" if case.get("group") else "")
            f.keyframe_points.insert(2, 1)
            f.keyframe_points.insert(7, 5 + i)
            f.update()
    bag = a.layers[0].strips[0].channelbags[0]
    for g in bag.groups:
        g.select = False
        g.show_expanded = case.get("expanded", False)
    for i, f in enumerate(bag.fcurves):
        f.select = i in {1, 2, 4}
        if case.get("initial") and f.select:
            if case.get("props", {}).get("type") == "MUTE":
                f.mute = True
            else:
                f.lock = True
        if op == "reveal":
            f.hide = not f.select
    if op == "channels_clean_empty":
        ad.nla_tracks.new()
        if case.get("empty"):
            for f in list(bag.fcurves):
                bag.fcurves.remove(f)
    bpy.context.view_layer.update()
    with drivers.window_override("FCURVES" if editor == "graph" else "DOPESHEET"):
        if editor == "anim":
            bpy.context.space_data.mode = "ACTION"
        if op == "channels_fcurves_enable":
            bag.fcurves[0].is_valid = False
        before = state(ad, bag)
        result = getattr(getattr(bpy.ops, editor), op)(**case.get("props", {}))
        if "FINISHED" not in result:
            raise ValueError(f"{op}: {result}")
        after = state(o.animation_data, bag)
    bpy.context.scene.frame_end = 250
    return {"changed": before != after, "out": {"channels": items.text(after[0]), "fields": items.values(after[1], w)}}
