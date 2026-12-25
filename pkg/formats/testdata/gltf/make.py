# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes the glTF fixtures with the real Blender:

    ~/blender/blender --background --factory-startup --python pkg/formats/testdata/gltf/make.py

Names after `--` make only those imports.
"""
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import bpy

import build
import dump


def out(name):
    return os.path.join(HERE, name)


only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
build.all_files()

# Animations stay on their tracks: an active action would overwrite what the import set.
from io_scene_gltf2.blender.imp.animation import BlenderAnimation
BlenderAnimation.restore_animation = staticmethod(lambda gltf, name: None)

IMPORTS = {
    "shapes": {}, "shapes_merged": dict(merge_vertices=True), "shapes_flat": dict(import_shading="FLAT"), "shapes_smooth": dict(import_shading="SMOOTH"),
    "shapes_slots": dict(import_merge_material_slots=False), "shapes_clouds": dict(import_point_as_pointcloud=True),
    "tree": {}, "tree_raw": dict(export_import_convert_lighting_mode="RAW"), "tree_compat": dict(export_import_convert_lighting_mode="COMPAT"), "scenes": {},
    "skin": {}, "skin_temperance": dict(bone_heuristic="TEMPERANCE"), "skin_fortune": dict(bone_heuristic="FORTUNE"),
    "bent": {}, "bent_temperance": dict(bone_heuristic="TEMPERANCE"), "bent_fortune": dict(bone_heuristic="FORTUNE"), "bent_rest": dict(guess_original_bind_pose=False),
    "morph": {}, "morph_merged": dict(merge_vertices=True), "materials": {}, "pointers": {}, "pointers_unused": dict(import_unused_materials=True), "splats": {},
}
FILES = {n.split(".")[0]: n for n in os.listdir(out("in"))}
for name, options in IMPORTS.items():
    if only and name not in only:
        continue
    dump.clear()
    source = FILES.get(name) or FILES[name.split("_")[0]]
    if source.startswith("materials"):
        bpy.context.preferences.addons["io_scene_gltf2"].preferences.KHR_materials_variants_ui = True
    try:
        # Bone shapes are only for display; they add an object the scene does not have.
        print(name, bpy.ops.import_scene.gltf(filepath=out(os.path.join("in", source)), disable_bone_shape=True, **options))
        dump.save(out(os.path.join("want", name + ".json")))
    except Exception:
        print("FAILED", name)
        traceback.print_exc()
