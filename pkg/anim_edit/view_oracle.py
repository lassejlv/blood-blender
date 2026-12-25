# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare View2D extents and ghost state after the real framing operators."""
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
    for f in action.layers[0].strips[0].channelbags[0].fcurves:
        f.select = f.array_index == 0
        if f.group:
            f.group.show_expanded = True
        for k in f.keyframe_points:
            k.select_control_point = k.select_left_handle = k.select_right_handle = 4 <= k.co[0] <= 15
    if editor == "nla":
        ad.action = None
        track = ad.nla_tracks.new()
        for t in (8, 35):
            strip = track.strips.new(action.name, t, action)
            strip.action_slot = action.slots[0]
        for strip in track.strips:
            strip.select = strip.frame_start == 8
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, 250
    scene.use_preview_range = True
    scene.frame_preview_start, scene.frame_preview_end = 3, 16
    scene.frame_set(41)
    with drivers.window_override({"action": "DOPESHEET", "nla": "NLA_EDITOR", "graph": "FCURVES"}[editor]):
        region, space = bpy.context.region, bpy.context.space_data
        ops = getattr(bpy.ops, editor)
        if editor == "action":
            space.mode = "ACTION"
        if editor == "graph" and space.has_ghost_curves:
            ops.ghost_curves_clear()
        if name == "view_all":
            ops.view_selected()
        else:
            ops.view_all()
        if name == "ghost_curves_clear":
            ops.ghost_curves_create()

        def state():
            x1, y1 = region.view2d.region_to_view(0, 0)
            x2, y2 = region.view2d.region_to_view(region.width - 1, region.height - 1)
            if editor != "graph":
                y1 += region.height
            return [x1, x2, y1, y2, int(getattr(space, "has_ghost_curves", False))]

        before = state()
        op = getattr(getattr(bpy.ops, module), name)
        result = op(**case.get("props", {}))
        if "FINISHED" not in result:
            raise ValueError(result)
        if name == "local_view":
            ops.view_all()
        after = state()
        changed = before != after
        if name == "local_view":
            ops.local_view(**case.get("props", {}))
            ops.view_all()
            after.extend(state())
        if editor == "action":
            space.mode = "DOPESHEET"
        if editor == "graph" and space.has_ghost_curves:
            ops.ghost_curves_clear()
    scene.use_preview_range = False
    return {"changed": changed, "out": {"view": items.values(after, w)}}
