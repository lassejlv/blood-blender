# SPDX-License-Identifier: GPL-3.0-or-later
"""Capture Blender's in-memory path preferences. Do not save or load scripts."""
import bpy
import items


def paths(case, writer):
    prefs = bpy.context.preferences
    while prefs.autoexec_paths:
        bpy.ops.preferences.autoexec_path_remove(index=0)
    while prefs.filepaths.script_directories:
        bpy.ops.preferences.script_directory_remove(index=0)
    for directory in case.get("scripts", []):
        bpy.ops.preferences.script_directory_add(directory=directory)
    for path in case.get("exclude", []):
        bpy.ops.preferences.autoexec_path_add()
        row = prefs.autoexec_paths[-1]
        row.path = path
        row.use_glob = "*" in path

    def snapshot():
        fields = ["script_directories"]
        for item in prefs.filepaths.script_directories:
            fields.extend([item.name, item.directory])
        fields.append("autoexec_paths")
        for item in prefs.autoexec_paths:
            fields.extend([item.path, str(int(item.use_glob))])
        return fields

    before = snapshot()
    status = getattr(bpy.ops.preferences, case["feature"].split(".")[-1])(**case.get("props", {}))
    if status != {"FINISHED"}:
        raise RuntimeError(status)
    after = snapshot()
    return {"changed": before != after, "out": {
        "paths": items.text(after), "dirty": items.values([int(prefs.is_dirty)], writer)}}
