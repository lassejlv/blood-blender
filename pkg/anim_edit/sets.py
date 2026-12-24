# SPDX-License-Identifier: GPL-3.0-or-later
"""Keying set structure and exported Python from the Blender operators."""
import tempfile
from pathlib import Path

import bpy
import drivers
import items


def state(scene):
    lines = []
    values = [scene.keying_sets.active_index, len(scene.keying_sets)]
    for s in scene.keying_sets:
        lines.extend([s.bl_idname, s.bl_label, s.bl_description])
        values.extend([s.paths.active_index, len(s.paths), int(s.is_path_absolute)])
        for p in s.paths:
            lines.extend([p.id.name if p.id else "", p.data_path, p.group, p.group_method])
            values.extend([p.array_index, int(p.use_entire_array)])
    return lines, values


def edit(case, w):
    scene = bpy.context.scene
    obj = drivers.add_object("Subject", None)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    name = case["feature"].split(".")[-1]
    props = case.get("props", {}).copy()
    with drivers.window_override(), tempfile.TemporaryDirectory() as folder:
        while scene.keying_sets:
            scene.keying_sets.active_index = 0
            bpy.ops.anim.keying_set_remove()
        bpy.ops.anim.keying_set_add()
        if name == "keying_set_remove":
            bpy.ops.anim.keying_set_add()
        if name == "keying_set_path_remove":
            bpy.ops.anim.keying_set_path_add()
            bpy.ops.anim.keying_set_path_add()
        if name == "keying_set_export":
            paths = scene.keying_sets.active.paths
            paths.add(obj, "location", index=-1, group_method="KEYINGSET")
            paths.add(obj, "scale", index=1, group_method="NAMED", group_name="Size")
            props["filepath"] = str(Path(folder) / "keys.py")
        before = state(scene)
        if "FINISHED" not in getattr(bpy.ops.anim, name)(**props):
            raise ValueError(f"{name} did not finish")
        lines, values = state(scene)
        if name == "keying_set_export":
            lines.extend(Path(props["filepath"]).read_text().split("\n"))
        while scene.keying_sets:
            scene.keying_sets.active_index = 0
            bpy.ops.anim.keying_set_remove()
        scene.keying_sets_all.active_index = -1
    return {"changed": (lines, values) != before, "out": {"sets": items.text(lines), "settings": items.values(values, w)}}
