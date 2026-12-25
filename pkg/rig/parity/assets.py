# SPDX-License-Identifier: GPL-3.0-or-later
"""The real local pose library, with an in-memory clipboard and synchronous modal timer."""
from types import SimpleNamespace
import bpy
import items
import drivers


class Context:
    def __init__(self):
        self.window_manager = SimpleNamespace(clipboard="", poselib_previous_action=None, event_timer_add=lambda *a, **k: 0,
                                              event_timer_remove=lambda *_: None, modal_handler_add=lambda *_: None)

    def __getattr__(self, name):
        return getattr(bpy.context, name)


def clipboard_call(ctx, op):
    cls = bpy.types.POSELIB_OT_copy_as_asset
    handle = SimpleNamespace(report=lambda *_: None, CLIPBOARD_ASSET_MARKER=cls.CLIPBOARD_ASSET_MARKER)
    handle.save_datablock = lambda action: cls.save_datablock(handle, action)
    if op == "copy_as_asset":
        cls.execute(handle, ctx)
    else:
        ctx.area = None
        with drivers.window_override("ASSETS"):
            bpy.types.POSELIB_OT_paste_asset.execute(handle, ctx)


def snapshot(ob):
    b = ob.pose.bones[0]
    values = [int(b.select), *b.location, *b.scale, *b.rotation_quaternion, b.bbone_rollin, b.bbone_curveinx]
    names = [ob.animation_data.action.name if ob.animation_data and ob.animation_data.action else ""]
    for a in bpy.data.actions:
        if not a.asset_data:
            continue
        names.append(a.name)
        values.append(int(a.use_fake_user))
        for slot in a.slots:
            names.append(slot.identifier)
            bag = a.layers[0].strips[0].channelbag(slot)
            for f in sorted(bag.fcurves, key=lambda x: (x.data_path, x.array_index)):
                names.append(f.data_path)
                values.extend([f.array_index, *f.keyframe_points[0].co])
    return names, values


def check(case, w):
    op = case["feature"].split(".")[-1]
    ctx = Context()
    bpy.ops.object.armature_add()
    bpy.ops.object.posemode_toggle()
    bpy.ops.pose.select_all(action="SELECT")
    ob = ctx.object
    b = ob.pose.bones[0]
    b.location = (.25, -.5, .75)
    b.rotation_quaternion = (.8, 0, .6, 0)
    b.scale = (1.1, 1.25, .8)
    b.bbone_rollin, b.bbone_curveinx = .34, -.125
    if op == "paste_asset":
        clipboard_call(ctx, "copy_as_asset")
    elif op not in {"copy_as_asset", "create_pose_asset"}:
        bpy.ops.poselib.create_pose_asset(pose_name="Lift")
        if op == "pose_asset_select_bones":
            bpy.ops.pose.select_all(action="DESELECT")
        else:
            bpy.ops.pose.transforms_clear()
    if op == "restore_previous_action":
        previous = bpy.data.actions.new("Walk")
        ob.animation_data_create().action = bpy.data.actions["Lift"]
        ctx.window_manager.poselib_previous_action = previous
    before = snapshot(ob)
    if op in {"copy_as_asset", "paste_asset"}:
        if op == "copy_as_asset":
            clipboard_call(ctx, "copy_as_asset")
        clipboard_call(ctx, "paste_asset")
    elif op == "restore_previous_action":
        cls = bpy.types.POSELIB_OT_restore_previous_action
        handle = SimpleNamespace()
        cls.execute(handle, ctx)
        bpy.context.view_layer.update()
        cls.modal(handle, ctx, SimpleNamespace(type="TIMER"))
    elif op == "pose_asset_select_bones":
        handle = SimpleNamespace(report=lambda *_: None, select=True, flipped=False)
        bpy.types.POSELIB_OT_pose_asset_select_bones.use_pose(handle, ctx, bpy.data.actions["Lift"])
    else:
        getattr(bpy.ops.poselib, op)(**case.get("props", {}))
    names, values = snapshot(ob)
    return {"out": {"names": items.text(names), "values": items.values(values, w)}, "changed": before != (names, values)}
