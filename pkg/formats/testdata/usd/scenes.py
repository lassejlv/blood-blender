# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes the USD files of in/ with Blender: blender -b --factory-startup -P scenes.py"""
import os
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
GLTF = os.path.join(HERE, "../gltf/in")
for name, ending in (("tree.gltf", "usda"), ("shapes.gltf", "usdc"), ("skin.glb", "usda"), ("morph.gltf", "usda"), ("materials.gltf", "usda"), ("scenes.glb", "usda")):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(GLTF, name), disable_bone_shape=True)
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 0, 20
    bpy.ops.wm.usd_export(filepath=os.path.join(HERE, "in", name.split(".")[0] + "." + ending), export_animation=name in ("skin.glb", "morph.gltf"), export_custom_properties=True)
