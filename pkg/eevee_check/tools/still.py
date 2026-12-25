# SPDX-License-Identifier: GPL-3.0-or-later
"""The picture `engine_tests.blood` compares with: what Blender's `render.render` writes for its startup
scene when what shows and what renders differ.

    blender --background --factory-startup --gpu-backend vulkan --python tools/still.py -- fixtures/still.png
"""
import sys

import bpy

scene = bpy.context.scene
cube = bpy.data.objects["Cube"]
cube.hide_viewport = True
smooth = cube.modifiers.new("Subdivision", "SUBSURF")
smooth.levels, smooth.render_levels = 0, 2
only_shown = bpy.data.objects.new("Only shown", cube.data)
only_shown.location = (3.0, 0.0, 0.0)
only_shown.hide_render = True
scene.collection.objects.link(only_shown)

assert scene.render.engine == "BLENDER_EEVEE"
scene.eevee.taa_render_samples = 64
scene.render.resolution_x, scene.render.resolution_y = 320, 180
scene.render.resolution_percentage = 100
scene.render.dither_intensity = 0.0
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.filepath = sys.argv[-1]
bpy.ops.render.render(write_still=True)
