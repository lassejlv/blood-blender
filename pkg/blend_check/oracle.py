# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs a list of operators in the real Blender, with files on the way, and writes down everything that
is there in the end. Scenes are built and written down by the checks of `pkg/objects`.

    scene      "./../objects/parity/scenes/yard.json", or nothing for Blender's start
    layer, set, meshes, fields      as in pkg/objects/parity/oracle.py
    library    "./../blend_ops/fixtures/scene.blend"
    before     [["object.duplicate", {}], ..]       operators to run first
    props      of the operator of the feature
    after      [["wm.open_mainfile", {"filepath": "$TMP/a.blend"}], ..]     and what runs then

    copies     ["b.blend"]       names of copies of the library in $TMP

The step `copy` puts one file in the place of another. In a property `$TMP` is an empty folder, `$LIBRARY` the file and `$LIBRARY_DIR` the folder it is in. In a check of undo every operator is a step.
"""
import collections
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
    held = collections.Counter(os.path.basename(x.library.filepath) for x in bpy.data.user_map() if x.library and not isinstance(x, bpy.types.Library))
    out["libraries"] = items.text(sorted("%s, %d data-blocks" % x for x in held.items()))
    return out


def session(case, w):
    tmp = tempfile.mkdtemp()

    def filled(v):
        if isinstance(v, str):
            return v.replace("$TMP", tmp).replace("$LIBRARY_DIR", os.path.dirname(case.get("library", "")) + "/").replace("$LIBRARY", case.get("library", ""))
        if isinstance(v, dict):
            return {k: filled(x) for k, x in v.items()}
        return [filled(x) for x in v] if isinstance(v, list) else v

    def step(name, props):
        if name == "copy":
            shutil.copy(filled(props["from"]), filled(props["to"]))
            return
        with drivers.window_override(case.get("editor", "VIEW_3D")):
            result = scenes.run(name, filled(props))
        if "FINISHED" not in result:
            raise RuntimeError("%s answered %s" % (name, sorted(result)))
        if case["feature"].startswith("op.ed.") and not name.startswith(NO_STEP):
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
        for name in case.get("copies", ()):
            shutil.copy(case["library"], os.path.join(tmp, name))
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
