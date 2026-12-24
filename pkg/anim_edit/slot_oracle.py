# SPDX-License-Identifier: GPL-3.0-or-later
import bpy
import drivers
import items


def state(objects, extra):
    names, values = [], []
    for a in sorted(bpy.data.actions, key=lambda a: a.name):
        names.append(a.name)
        values.extend([int(a.use_fake_user), len(a.slots)])
        for slot in a.slots:
            names.append(slot.identifier)
            curves = [f for l in a.layers for s in l.strips for b in s.channelbags if b.slot == slot for f in b.fcurves]
            values.append(len(curves))
            for f in curves:
                names.append(f.data_path)
                values.extend([f.array_index, len(f.keyframe_points)])
                for key in f.keyframe_points:
                    values.extend(key.co)
    for obj in objects:
        ad = obj.animation_data
        names.extend([ad.action.name if ad.action else "", ad.action_slot.identifier if ad.action_slot else ""])
    for item in extra:
        names.append(item.action_slot.identifier if item.action_slot else "")
    return names, values


def edit(case, w):
    op = case["feature"].split(".")[-1]
    objects = [drivers.add_object(name, None) for name in ("Hero", "Other")]
    hero, other = objects
    bpy.context.view_layer.objects.active = hero
    first = bpy.data.actions.new("A")
    for i, obj in enumerate(objects):
        obj.select_set(True)
        obj.animation_data_create().action = first if not i or case.get("shared") else bpy.data.actions.new("B")
        for frame in (1, 9):
            obj.location.x = i + frame
            obj.keyframe_insert("location", index=0, frame=frame)
    ad = hero.animation_data
    extra = {}
    args = {}
    if op == "slot_unassign_from_nla_strip":
        strip = ad.nla_tracks.new().strips.new("Clip", 1, first)
        strip.action_slot = first.slots[0]
        extra["nla_strip"] = strip
    if op == "slot_unassign_from_constraint":
        constraint = hero.constraints.new("ACTION")
        constraint.action = first
        constraint.action_slot = first.slots[0]
        extra["constraint"] = constraint
    if op.startswith("replace_action"):
        args["old_session_uid"] = first.session_uid
        if op == "replace_action":
            args["new_session_uid"] = other.animation_data.action.session_uid
    if op == "clear_useless_actions":
        bpy.data.actions.new("Empty").use_fake_user = True
    if op == "slot_channels_move_to_new_action":
        for slot in first.slots:
            slot.select = True
    bpy.context.view_layer.update()
    with drivers.window_override("DOPESHEET"), bpy.context.temp_override(animated_id=hero, **extra):
        bpy.context.space_data.mode = "ACTION"
        before = state(objects, extra.values())
        result = getattr(bpy.ops.anim, op)(**args)
        if "FINISHED" not in result:
            raise ValueError(f"{op}: {result}")
        after = state(objects, extra.values())
    return {"changed": before != after, "out": {"names": items.text(after[0]), "slots": items.values(after[1], w)}}
