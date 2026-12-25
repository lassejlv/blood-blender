# SPDX-License-Identifier: GPL-3.0-or-later
"""Has Blender write the frames of shots/ into movies/: without loss, with 10 bits a channel, with H.264, and with alpha.

Run with Blender: blender -b --factory-startup -P pkg/tracking/movies.py
"""
import glob
import os

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
MOVIES = [("floor.mkv", "MKV", "FFV1", "RGB", "8"), ("floor_deep.mkv", "MKV", "FFV1", "RGB", "10"), ("floor.mp4", "MPEG4", "H264", "RGB", "8"), ("floor_alpha.mov", "QUICKTIME", "PNG", "RGBA", "8")]

scene = bpy.context.scene
frames = sorted(glob.glob(os.path.join(HERE, "shots", "floor_*.png")))
strips = scene.sequence_editor_create().strips
shot = strips.new_image("Floor", frames[0], 1, 1)
for f in frames[1:]:
    shot.elements.append(os.path.basename(f))
shot.frame_final_duration = len(frames)
scene.frame_start, scene.frame_end = 1, len(frames)
render = scene.render
render.resolution_x, render.resolution_y, render.resolution_percentage, render.fps = 160, 120, 100, 24
scene.view_settings.view_transform = "Standard"
render.use_file_extension = False
render.image_settings.media_type = "VIDEO"
for name, container, codec, mode, depth in MOVIES:
    if mode == "RGBA":
        shot.blend_alpha = 0.5
        shot.blend_type = "ALPHA_OVER"
    render.ffmpeg.format, render.ffmpeg.codec = container, codec
    render.image_settings.color_mode, render.image_settings.color_depth = mode, depth
    render.filepath = os.path.join(HERE, "movies", name)
    bpy.ops.render.render(animation=True)
