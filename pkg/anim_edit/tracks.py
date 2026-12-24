# SPDX-License-Identifier: GPL-3.0-or-later
"""NLA operator oracle. Inspect the full track state and play every resulting stack."""
import bpy
import drivers
import items


def prepare(case):
    obj = drivers.add_object("Subject", bpy.data.speakers.new("Receiver") if case.get("speaker") else None)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    ad = obj.animation_data_create()
    if case.get("speaker"):
        ad.nla_tracks.new().select = True
        bpy.context.scene.frame_set(5)
        return obj
    for i, name in enumerate(("Base", "Jump")):
        a = bpy.data.actions.new(name)
        ad.action = a
        for t, v in [(1, 1 + i), (9, 5 + i)]:
            obj.location.x = v
            obj.keyframe_insert("location", index=0, frame=t)
        if i == 1 and case.get("action"):
            continue
        ad.action = None
        if not i or case.get("rows"):
            track = ad.nla_tracks.new()
            track.name = "B" if i else "A"
        strip = track.strips.new(name, 1 + 12 * i, a)
        strip.action_slot = a.slots[0]
        if case.get("shared") and i == 1:
            strip.action = bpy.data.actions["Base"]
            strip.action_slot = strip.action.slots[0]
        if case.get("fractional"):
            strip.frame_end_raw += .25
            strip.frame_start_raw += .25
        if case.get("scaled"):
            strip.scale = 1.25
        if case.get("trim"):
            strip.action_frame_end = 7
    for t in ad.nla_tracks:
        t.select = True
        for s in t.strips:
            s.select = True
    bpy.context.scene.frame_set(5)
    return obj


def status(obj):
    ad = obj.animation_data
    lines = [ad.action.name if ad.action else "", ad.action_slot.identifier if ad.action_slot else ""]
    lines.extend(sorted(a.name for a in bpy.data.actions))
    fields = [int(ad.use_tweak_mode), len(ad.nla_tracks)]

    def add_strips(strips, depth):
        for s in strips:
            lines.extend([s.name, s.type, s.action.name if s.action else "",
                          s.action_slot.identifier if s.action_slot else "", s.blend_type, s.extrapolation])
            fields.extend([depth, s.frame_start, s.frame_end, s.action_frame_start, s.action_frame_end,
                           s.scale, s.repeat, s.blend_in, s.blend_out, s.influence, s.strip_time,
                           int(s.use_reverse), int(s.use_sync_length), int(s.mute), int(s.select), int(s.active)])
            add_strips(s.strips, depth + 1)

    for t in ad.nla_tracks:
        lines.append(t.name)
        fields.extend(map(int, [t.active, t.select, t.lock, t.mute, t.is_solo]))
        add_strips(t.strips, 0)
    return lines, fields


def edit(case, w):
    obj = prepare(case)
    if case.get("fractional"):
        bpy.context.scene.timeline_markers.clear()
        bpy.context.scene.timeline_markers.new("Tick", frame=3)
    editor, op = case["feature"].split(".")[1:]
    area = "VIEW_3D" if op == "bake" else "DOPESHEET" if editor == "action" else "NLA_EDITOR"
    with drivers.window_override(area):
        if editor == "action":
            bpy.context.space_data.mode = "ACTION"
        if case.get("meta"):
            bpy.ops.nla.meta_add()
        if case.get("tweak"):
            bpy.ops.nla.tweakmode_enter()
        before = status(obj)
        props = case.get("props", {}).copy()
        for key in ("bake_types", "channel_types"):
            if key in props:
                props[key] = set(props[key])
        result = getattr(getattr(bpy.ops, editor), op)(**props)
        if "FINISHED" not in result and not (case.get("strip_tools") and "CANCELLED" in result):
            raise ValueError(f"{op}: {result}")
        after = status(obj)
        changed = after != before
        if case.get("strip_tools"):
            after[0].extend(sorted(result))
        extra = {}
        if op == "bake":
            import runpy
            from pathlib import Path
            curves = runpy.run_path(str(Path(__file__).with_name("oracle.py")))["curves"]
            names, points = curves(obj)
            extra = {"channels": items.text(names), "keys": items.values([bpy.context.scene.frame_current, *points], w)}
        obj.update_tag(refresh={"OBJECT"})
        values = []
        for t in case["at"]:
            bpy.context.scene.frame_set(t)
            values.append(drivers.evaluated(obj).location.x)
        if obj.animation_data.use_tweak_mode:
            bpy.ops.nla.tweakmode_exit()
    if case.get("fractional"):
        bpy.context.scene.timeline_markers.clear()
    return {"changed": changed, "out": {**extra,
        "tracks": items.text(after[0]), "settings": items.values(after[1], w), "playback": items.values(values, w)}}
