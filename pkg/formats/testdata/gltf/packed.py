# SPDX-License-Identifier: GPL-3.0-or-later
"""Files packed with meshopt, made from the others: blender -b --factory-startup -P packed.py"""
import os

import bpy

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "in")
for source, name, extension in (("shapes.gltf", "packed.glb", "EXT_meshopt_compression"), ("bent.glb", "packed_khr.glb", "KHR_meshopt_compression")):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, source), disable_bone_shape=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, name), export_meshopt_compression_enable=True,
                              export_meshopt_extension=extension, export_attributes=True)
