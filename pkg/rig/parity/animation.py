# SPDX-License-Identifier: GPL-3.0-or-later
"""Pose sliders, key propagation and motion paths in Blender 5.3.1."""
import bpy
import items


def sample(obj, owner, group, op):
    if op == 'propagate':
        ad = obj.animation_data
        bag = ad.action.layers[0].strips[0].channelbag(ad.action_slot)
        return [n for f in sorted(bag.fcurves, key=lambda c: (c.data_path, c.array_index))
                for k in f.keyframe_points for n in k.co]
    if op.startswith("paths_"):
        settings = (obj.pose if group == "pose" else obj).animation_visualization.motion_path
        values = [settings.frame_start, settings.frame_end]
        path = owner.motion_path
        if path:
            values += [path.frame_start, path.frame_end, int(path.use_bone_head)]
            values += [n for p in path.points for n in p.co]
        return values
    return [*owner.location, *owner.rotation_euler, *owner.scale, owner.bbone_curveinx, owner.bbone_easein]


def run(case, w):
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, 16
    scene.timeline_markers.clear()
    scene.timeline_markers.new("Mark", frame=11).select = True
    _, group, op = case["feature"].split(".")
    bpy.ops.object.armature_add()
    obj = bpy.context.object
    owner = obj
    if group == "pose":
        bpy.ops.object.posemode_toggle()
        bpy.ops.pose.select_all(action="SELECT")
        owner = obj.pose.bones[0]
    owner.rotation_mode = "XYZ"
    props = ["location", "rotation_euler", "scale"]
    if group == "pose":
        props += ["bbone_curveinx", "bbone_easein"]
    for frame, x in [(2, .2), (8, .8), (14, .4)]:
        owner.location = x, 2 * x, -x
        owner.rotation_euler = .3 * x, -.4 * x, .5 * x
        owner.scale = 1 + x, 1 - .25 * x, 1 + .5 * x
        if group == "pose":
            owner.bbone_curveinx, owner.bbone_easein = x, -x
        for prop in props:
            owner.keyframe_insert(prop, frame=frame)
    ad = obj.animation_data
    for curve in ad.action.layers[0].strips[0].channelbag(ad.action_slot).fcurves:
        for i, key in enumerate(curve.keyframe_points):
            key.select_control_point = key.select_left_handle = key.select_right_handle = i != 0
    scene.frame_set(4)
    api = getattr(bpy.ops, group)
    if op in {"paths_update", "paths_update_visible", "paths_clear"}:
        api.paths_calculate(range="SCENE")
        scene.frame_end = 12
        obj.delta_location.z = 1.25
    before = sample(obj, owner, group, op)
    getattr(api, op)(**case.get("props", {}))
    values = sample(obj, owner, group, op)
    return {"out": {"animation": items.values(values, w)}, "changed": values != before}
