# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes the OBJ fixtures with the real Blender:

    ~/blender/blender --background --factory-startup --python pkg/formats/testdata/obj/make.py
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


# Exports: the scene as JSON, then the file Blender writes for each set of options.
EXPORTS = {
    "plain": dict(path_mode="RELATIVE"),
    "full": dict(path_mode="STRIP", export_pbr_extensions=True, export_colors=True, export_vertex_groups=True,
                 export_smooth_groups=True, export_object_groups=True, export_material_groups=True,
                 forward_axis="Y", up_axis="Z", global_scale=2.5),
    "bits": dict(path_mode="STRIP", export_smooth_groups=True, smooth_group_bitflags=True, export_uv=False,
                 export_materials=False, forward_axis="X", up_axis="NEGATIVE_Y", apply_transform=False),
    "triangles": dict(path_mode="STRIP", export_triangulated_mesh=True, export_normals=False,
                      export_selected_objects=True),
}
dump.clear()
objects = scenes.static()
for o in objects:
    o.select_set(o.name != "Box")
dump.save(out("static.json"))
for name, options in EXPORTS.items():
    bpy.ops.wm.obj_export(filepath=out(name + ".obj"), check_existing=False, **options)

dump.clear()
scenes.splines()
dump.save(out("splines.json"))
bpy.ops.wm.obj_export(filepath=out("splines.obj"), check_existing=False, export_curves_as_nurbs=True,
                      export_materials=False)

dump.clear()
scenes.tubes()
dump.save(out("tubes.json"))

# Imports: files as other programs write them, and what Blender makes of them.
IMPORTS = {
    "odd": {}, "odd_groups": dict(use_split_groups=True), "odd_whole": dict(use_split_objects=False, import_vertex_groups=True),
    "materials": dict(forward_axis="Y", up_axis="Z", global_scale=0.5), "colors": {}, "curves": {},
    "curves_open": dict(close_spline_loops=False), "points": dict(clamp_size=2.0), "names": dict(collection_separator="/"),
    "plain": {}, "full": dict(forward_axis="Y", up_axis="Z"), "splines": {},
}
SOURCE = {"odd_groups": "odd", "odd_whole": "odd", "curves_open": "curves"}
for name, options in IMPORTS.items():
    dump.clear()
    source = SOURCE.get(name, name)
    folder = HERE if source in EXPORTS or source == "splines" else out("in")
    bpy.ops.wm.obj_import(filepath=os.path.join(folder, source + ".obj"), **options)
    dump.save(out(os.path.join("want", name + ".json")))
