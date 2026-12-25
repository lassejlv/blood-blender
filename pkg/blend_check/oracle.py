# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs a list of operators in the real Blender, with files on the way, and writes down everything that
is there in the end. Scenes are built and written down by the checks of `pkg/objects`.

    scene      "./../objects/parity/scenes/yard.json", or nothing for Blender's start
    layer, set, meshes, fields      as in pkg/objects/parity/oracle.py
    library    "./../blend_ops/fixtures/scene.blend"
    before     [["object.duplicate", {}], ..]       operators to run first
    props      of the operator of the feature
    after      [["wm.open_mainfile", {"filepath": "$TMP/a.blend"}], ..]     and what runs then

In a property `$TMP` is an empty folder and `$LIBRARY` the file. Every operator is an undo step.
"""
import importlib.util
import os
import shutil
import tempfile

import bpy

import drivers
import items

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("objects_oracle", os.path.join(HERE, "..", "objects", "parity", "oracle.py"))
scenes = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(scenes)

# Undo itself makes no step, and neither do files.
NO_STEP = ("ed.", "wm.open", "wm.save", "wm.read", "wm.revert")


def clear_start():
    """Takes out a material of Blender's start that nothing uses, so that no saved file has it."""
    unused = bpy.data.materials.get("Dots Stroke")
    if unused and not unused.users:
        bpy.data.materials.remove(unused)


def files(tmp, out):
    out["files"] = items.text(sorted(os.listdir(tmp)))
    return out


def session(case, w):
    tmp = tempfile.mkdtemp()

    def filled(v):
        if isinstance(v, str):
            return v.replace("$TMP", tmp).replace("$LIBRARY", case.get("library", ""))
        if isinstance(v, dict):
            return {k: filled(x) for k, x in v.items()}
        return [filled(x) for x in v] if isinstance(v, list) else v

    def step(name, props):
        with drivers.window_override(case.get("editor", "VIEW_3D")):
            result = scenes.run(name, filled(props))
        if "FINISHED" not in result:
            raise RuntimeError("%s answered %s" % (name, sorted(result)))
        if not name.startswith(NO_STEP):
            bpy.ops.ed.undo_push(message=name)

    try:
        if "scene" in case:
            scenes.build(items.read(case["scene"]), case.get("meshes", {}))
        else:
            bpy.ops.wm.read_factory_settings()
            clear_start()
        table = items.read(case["fields"])
        for name, props in case.get("set", {}).items():
            scenes.assign(scenes.block(name), props)
        scenes.set_layer(case.get("layer", {}))
        bpy.context.preferences.edit.use_global_undo = True
        bpy.ops.ed.undo_push(message="Original")
        for name, props in case.get("before", ()):
            step(name, props)
        before = files(tmp, scenes.state(w, table))
        step(case["feature"][3:], case.get("props", {}))
        for name, props in case.get("after", ()):
            step(name, props)
        clear_start()
        out = files(tmp, scenes.state(w, table))
        return {"out": out, "changed": out != before}
    finally:
        bpy.context.preferences.edit.use_global_undo = False
        shutil.rmtree(tmp)
