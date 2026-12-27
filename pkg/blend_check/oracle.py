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
    around     {"find/a.png": 3}     files to put in $TMP, with their sizes
    paths      true to write down every path to another file too, what is packed, what is in $TMP, and what an operator of `file` reported

The step `copy` puts one file in the place of another, `remove` deletes one. In a property `$TMP` is an empty folder, `$LIBRARY` the file and `$LIBRARY_DIR` the folder it is in. In a check of undo every operator is a step.
"""
import collections
import importlib.util
import os
import shutil
import sys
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


def reported(run):
    """What Blender prints while `run` runs: in the background that is where reports go."""
    sys.stdout.flush()
    kept = os.dup(1)
    with tempfile.TemporaryFile() as f:
        os.dup2(f.fileno(), 1)
        try:
            run()
        finally:
            sys.stdout.flush()
            os.dup2(kept, 1)
            os.close(kept)
        f.seek(0)
        return [x for x in f.read().decode().splitlines() if x.startswith(("Info: ", "Warning: ", "Error: "))]


def session(case, w):
    tmp = tempfile.mkdtemp()
    # Where packs.py had its files: some cases put them back there.
    shutil.rmtree("/tmp/blood blender packs", ignore_errors=True)
    # The port has its files here, just as deep.
    plain = lambda texts: items.text([x.replace(tmp, "/tmp/run") for x in texts])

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
        if name == "remove":
            os.remove(filled(props["path"]))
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
        for name, size in case.get("around", {}).items():
            os.makedirs(os.path.dirname(os.path.join(tmp, name)), exist_ok=True)
            with open(os.path.join(tmp, name), "w") as f:
                f.write("x" * size)
        bpy.context.preferences.edit.use_global_undo = True
        bpy.ops.ed.undo_push(message="Original")
        for name, props in case.get("before", ()):
            step(name, props)
        before = files(tmp, scenes.state(w, table))
        reports = reported(lambda: step(case["feature"][3:], case.get("props", {})))
        for name, props in case.get("after", ()):
            step(name, props)
        clear_start()
        out = files(tmp, scenes.state(w, table))
        if case.get("paths"):
            if case["feature"].startswith("op.file."):
                out["reports"] = plain(reports)
            out["packed"] = items.text(sorted("%s %s: %d in %s" % (x.id_type, x.name, x.packed_file.size, x.filepath) for x in (*bpy.data.images, *bpy.data.fonts, *bpy.data.sounds, *bpy.data.libraries) if x.packed_file))
            out["disk"] = items.text(sorted("%s %d" % (os.path.relpath(os.path.join(at, n), tmp), os.path.getsize(os.path.join(at, n))) for at, _, names in os.walk(tmp) for n in names if ".blend" not in n))
            out["autopack"] = items.text([str(bpy.data.use_autopack).lower()])
            # Blender links its brushes from the assets that come with it.
            out["paths"] = plain(x for x in bpy.utils.blend_paths(absolute=False, packed=True, local=False) if "/datafiles/assets/" not in x)
        return {"out": out, "changed": out != before}
    finally:
        bpy.context.preferences.edit.use_global_undo = False
        shutil.rmtree(tmp)
