# SPDX-License-Identifier: GPL-3.0-or-later
"""Run action_edit.cc and nla_tracks.cc against original RNA data."""
import bpy
import drivers
import items


def markers(case, w):
    obj = drivers.add_object("Subject", None)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    obj.keyframe_insert("location")
    local = obj.animation_data.action.pose_markers
    local.new("Local").frame = 8
    scene = bpy.context.scene.timeline_markers
    scene.clear()
    for i, selected in enumerate(case["select"]):
        scene.new(f"M{i}", frame=i * 7).select = bool(selected)
    with drivers.window_override("DOPESHEET"):
        space = bpy.context.space_data
        space.mode = "ACTION"
        space.show_pose_markers = False
        result = bpy.ops.action.markers_make_local()
        shown = space.show_pose_markers
        space.show_pose_markers = False
        space.mode = "DOPESHEET"
    if "FINISHED" not in result:
        raise ValueError(result)
    labels = [f"{group} {m.name} {m.frame} {int(m.select)}" for group, markers in (("scene", scene), ("action", local)) for m in markers]
    scene.clear()
    return {"changed": len(local) > 1, "out": {"markers": items.text(labels), "flags": items.values([int(shown)], w)}}


def include(case, w):
    objects = [drivers.add_object(f"O{i}", None) for i in range(3)]
    for obj, selected in zip(objects, case["select"]):
        obj.select_set(bool(selected))
    bpy.context.view_layer.objects.active = objects[case["select"].index(1)]
    with drivers.window_override("NLA_EDITOR"):
        ds = bpy.context.space_data.dopesheet
        ds.show_missing_nla = False
        result = bpy.ops.nla.selected_objects_add()
        shown = ds.show_missing_nla
    if "FINISHED" not in result:
        raise ValueError(result)
    flags = [int(o.animation_data is not None) for o in objects]
    return {"changed": any(flags), "out": {"flags": items.values([int(shown), *flags], w)}}
