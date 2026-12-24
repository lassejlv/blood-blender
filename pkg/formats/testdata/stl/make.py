# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes the STL fixtures with the real Blender:

    ~/blender/blender --background --factory-startup --python pkg/formats/testdata/stl/make.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy

import dump
import scenes


def out(name):
    return os.path.join(HERE, name)


EXPORTS = {
    "plain": {}, "text": dict(ascii_format=True, forward_axis="NEGATIVE_Z", up_axis="Y", global_scale=0.123),
    "some": dict(export_selected_objects=True, forward_axis="X", up_axis="NEGATIVE_Z"),
}
dump.clear()
for o in scenes.static():
    o.select_set(o.name != "Box")
dump.save(out("static.json"))
for name, options in EXPORTS.items():
    bpy.ops.wm.stl_export(filepath=out(name + ".stl"), check_existing=False, **options)
os.makedirs(out("batch"), exist_ok=True)
bpy.ops.wm.stl_export(filepath=out("batch/b.stl"), check_existing=False, use_batch=True)

IMPORTS = {
    "plain": {}, "text": dict(forward_axis="NEGATIVE_Z", up_axis="Y", global_scale=2.0), "normals": dict(use_facet_normal=True),
    "odd": {}, "odd_kept": dict(use_mesh_validate=False, use_facet_normal=True),
}
SOURCE = {"normals": "plain", "odd": "in/odd", "odd_kept": "in/odd"}
for name, options in IMPORTS.items():
    dump.clear()
    bpy.ops.wm.stl_import(filepath=out(SOURCE.get(name, name) + ".stl"), **options)
    dump.save(out(os.path.join("want", name + ".json")))
