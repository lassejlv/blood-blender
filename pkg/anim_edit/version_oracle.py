# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare the 4.5 to 5.0 action-path migration; no pose or bone setup needed."""
from pathlib import Path
import runpy

import bpy
import drivers
import items

curves = runpy.run_path(str(Path(__file__).with_name("oracle.py")))["curves"]


def edit(case, w):
    data = bpy.data.armatures.new("Legacy")
    obj = drivers.add_object("Owner", data)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for owner, name, paths in [
        (data, "Source", ['bones["Joint"].hide', 'bones["Hand"].hide', 'bones["Hand"].hide_select']),
        (obj, "Target", ['pose.bones["Joint"].hide'] if case.get("existing") else []),
    ]:
        action = bpy.data.actions.new(name)
        slot = action.slots.new(owner.id_type, owner.name)
        ad = owner.animation_data_create()
        ad.action = action
        ad.action_slot = slot
        if paths:
            bag = action.layers.new("Layer").strips.new(type="KEYFRAME").channelbags.new(slot)
            for path in paths:
                f = bag.fcurves.new(path, group_name="Legacy")
                for t in (1, 7):
                    f.keyframe_points.insert(t, int((t == 1) == (owner == obj)))
                f.update()
    before = curves(obj)
    with drivers.window_override():
        assert "FINISHED" in bpy.ops.anim.version_bone_hide_property()
    names, keys = curves(obj)
    source, original = curves(data)
    return {"changed": before != (names, keys),
            "out": {"channels": items.text(names), "keys": items.values([bpy.context.scene.frame_current, *keys], w),
                    "source": items.text(source), "original": items.values(original, w)}}
