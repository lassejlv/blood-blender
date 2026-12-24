# SPDX-License-Identifier: GPL-3.0-or-later
"""Select F-curve points, channels and NLA strips in factory window coordinates."""
import bpy
import drivers
import items


def edit(case, w):
    module, name = case["feature"].split(".")[1:]
    editor = "action" if module == "anim" else module
    obj = drivers.add_object("Subject", None)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for t in (1, 4, 10, 15, 22):
        obj.location = t * .5, -t, 0
        for i in (0, 1):
            obj.keyframe_insert("location", index=i, frame=t)
    ad = obj.animation_data
    action = ad.action
    curves = action.layers[0].strips[0].channelbags[0].fcurves
    initial = case.get("initial", False)
    for f in curves:
        f.select = False
        if f.group:
            f.group.show_expanded = True
        for k in f.keyframe_points:
            k.select_control_point = k.select_left_handle = k.select_right_handle = initial
    if editor == "nla":
        ad.action = None
        track = ad.nla_tracks.new()
        for t in (8, 35):
            strip = track.strips.new(action.name, t, action)
            strip.action_slot = action.slots[0]
            strip.select = initial
    bpy.context.scene.frame_set(41)
    with drivers.window_override({"action": "DOPESHEET", "nla": "NLA_EDITOR", "graph": "FCURVES"}[editor]):
        if editor == "action":
            bpy.context.space_data.mode = "ACTION"
        getattr(bpy.ops, editor).view_all()

        def state():
            if editor == "nla":
                return [int(v) for strip in track.strips for v in (strip.select, strip.active)]
            result = []
            for f in curves:
                result.append(int(f.select))
                for k in f.keyframe_points:
                    result.extend(map(int, (k.select_left_handle, k.select_control_point, k.select_right_handle)))
            return result

        before = state()
        result = getattr(getattr(bpy.ops, module), name)(**case["props"])
        after = state()
        if editor == "action":
            bpy.context.space_data.mode = "DOPESHEET"
        if "FINISHED" not in result:
            raise ValueError(result)
    return {"changed": before != after, "out": {"selection": items.values(after, w)}}
