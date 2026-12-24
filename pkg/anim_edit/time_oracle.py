# SPDX-License-Identifier: GPL-3.0-or-later
import bpy
import drivers
import items


def edit(case, w):
    editor, op = case["feature"].split(".")[1:]
    obj = drivers.add_object("Subject", None)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 3, 42
    scene.show_subframe = case.get("subframes", False)
    scene.use_preview_range = case.get("preview", False)
    scene.frame_preview_start, scene.frame_preview_end = 6, 27
    for t in (1, 4, 7, 13, 18):
        obj.location.x = t * .5
        obj.keyframe_insert("location", index=0, frame=t)
    ad = obj.animation_data
    a = ad.action
    f = a.layers[0].strips[0].channelbags[0].fcurves[0]
    for k in f.keyframe_points:
        k.select_control_point = k.select_left_handle = k.select_right_handle = 4 <= k.co[0] <= 13
    if editor == "nla":
        ad.action = None
        strip = ad.nla_tracks.new().strips.new(a.name, 8, a)
        strip.action_slot = a.slots[0]
        strip.select = True
    scene.frame_set(case.get("time", 10))
    area = {"action": "DOPESHEET", "nla": "NLA_EDITOR"}.get(editor, "FCURVES")
    with drivers.window_override(area):
        region = bpy.context.region
        view = region.view2d
        if area == "FCURVES":
            bpy.context.space_data.cursor_position_y = 0

        def state():
            result = [scene.frame_start, scene.frame_end, int(scene.use_preview_range),
                      scene.frame_preview_start, scene.frame_preview_end, scene.frame_current,
                      scene.frame_subframe, getattr(bpy.context.space_data, "cursor_position_y", 0)]
            if op == "scene_range_frame":
                result.extend([view.region_to_view(i, 0)[0] for i in (0, region.width - 1)])
            return result

        before = state()
        props = case.get("props", {}).copy()
        if op == "previewrange_set" and editor == "anim":
            for key in ("xmin", "xmax"):
                props[key] = view.view_to_region(props[key], 0, clip=False)[0]
        result = getattr(getattr(bpy.ops, editor), op)(**props)
        if "FINISHED" not in result:
            raise ValueError(f"{op}: {result}")
        after = state()
    scene.show_subframe = False
    scene.use_preview_range = False
    scene.frame_start, scene.frame_end = 1, 250
    return {"changed": before != after, "out": {"time": items.values(after, w)}}
