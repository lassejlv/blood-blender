# SPDX-License-Identifier: GPL-3.0-or-later
"""Read actual operator acceptance, stack order, flags and playback."""
import bpy
import drivers
import items


def state(modifiers):
    names, fields = [], []
    for m in modifiers:
        names.extend([m.type, m.name])
        fields.extend([int(m.active), int(m.mute), int(m.use_influence), m.influence, int(m.use_restricted_range),
                       m.frame_start, m.frame_end, m.blend_in, m.blend_out])
    return names, fields


def edit(case, w):
    editor, op = case["feature"].split(".")[1:]
    obj = drivers.add_object("Subject", None)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for frame, value in [(1, -2), (4, 3), (9, 1.5)]:
        obj.location.x = value
        obj.keyframe_insert("location", index=0, frame=frame)
    ad = obj.animation_data
    f = ad.action.layers[0].strips[0].channelbags[0].fcurves[0]
    f.select = True
    nla = editor == "nla"
    if nla:
        ad.nla_tracks.new().select = True
    bpy.context.scene.frame_set(3)
    commands = getattr(bpy.ops, editor)
    with drivers.window_override("NLA_EDITOR" if nla else "FCURVES"):
        if nla:
            assert "FINISHED" in commands.action_pushdown()
            mods = ad.nla_tracks[-1].strips[-1].modifiers
        else:
            mods = f.modifiers
        if op != "fmodifier_add":
            for kind in ("STEPPED", "NOISE"):
                assert "FINISHED" in commands.fmodifier_add(type=kind)
        if op in {"fmodifier_copy", "fmodifier_paste"}:
            assert "FINISHED" in commands.fmodifier_copy()
            op = "fmodifier_paste"
        before = state(mods)
        accepted = True
        try:
            result = getattr(commands, op)(**case.get("props", {}))
            if "FINISHED" not in result:
                raise ValueError(f"{op}: {result}")
        except TypeError as error:
            if "not found in" not in str(error):
                raise
            accepted = False
        after = state(mods)
        obj.update_tag(refresh={"OBJECT"})
        values = []
        for t in range(1, 14):
            bpy.context.scene.frame_set(t)
            values.append(drivers.evaluated(obj).location.x)
    return {"changed": after != before, "out": {"names": items.text(after[0]),
            "properties": items.values([int(accepted), *after[1]], w), "evaluated": items.values(values, w)}}
