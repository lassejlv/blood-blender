# SPDX-License-Identifier: GPL-3.0-or-later
"""Animation keyframing in the NLA tweak and sequencer-selection contexts."""
from pathlib import Path
import runpy

import bpy
import drivers
import items

curves = runpy.run_path(str(Path(__file__).with_name("oracle.py")))["curves"]


def checked(case, owner, w, **props):
    before = curves(owner)
    result = getattr(bpy.ops.anim, case["feature"].split(".")[-1])(**props)
    if "FINISHED" not in result:
        raise ValueError(result)
    labels, keys = curves(owner)
    return {"changed": before != (labels, keys), "out": {
        "channels": items.text(labels), "keys": items.values([bpy.context.scene.frame_current, *keys], w)}}


def sequencer(case, w):
    scene = bpy.context.scene
    scene.keying_sets_all.active_index = -1
    scene.animation_data_clear()
    scene.sequence_editor_clear()
    ed = scene.sequence_editor_create()
    chosen = []
    for i, name in enumerate(('Cut "A"', 'Cut "A" extra')):
        strip = ed.strips.new_effect(name, "COLOR", i + 1, 1, length=24)
        strip.select = i == int(case.get("second", False))
        if strip.select:
            chosen.append(strip)
        for t, val in ((1, .25), (5, .75), (9, .5)):
            strip.blend_alpha = val
            strip.keyframe_insert("blend_alpha", frame=t, group="Opacity")
    scene.frame_set(5)
    with drivers.window_override("SEQUENCE_EDITOR"):
        with bpy.context.temp_override(sequencer_scene=scene, selected_strips=chosen, selected_editable_strips=chosen):
            result = checked(case, scene, w)
    scene.animation_data_clear()
    scene.sequence_editor_clear()
    return result


def tweak(case, w):
    scene = bpy.context.scene
    obj = drivers.add_object("Subject", None)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for t in (1, 4, 6, 9):
        obj.location = t, -t, t * .5
        obj.keyframe_insert("location", frame=t, group="Object Transforms")
    ad = obj.animation_data
    action = ad.action
    ad.action = None
    strip = ad.nla_tracks.new().strips.new("Clip", 10, action)
    strip.action_slot = action.slots[0]
    strip.scale = 2
    if case.get("blend"):
        strip.blend_type = "ADD"
        strip.use_animated_influence = True
        strip.influence = .5
        strip.keyframe_insert("influence", frame=10)
    strip.use_reverse = case.get("reverse", False)
    strip.select = True
    with drivers.window_override("NLA_EDITOR"):
        assert "FINISHED" in bpy.ops.nla.tweakmode_enter()
    scene.frame_set(16 if "delete" in case["feature"] else 15)
    obj.location = 9, 2, -3
    with drivers.window_override():
        result = checked(case, obj, w, type="Location")
    with drivers.window_override("NLA_EDITOR"):
        bpy.ops.nla.tweakmode_exit()
    return result
