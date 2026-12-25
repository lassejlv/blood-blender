# SPDX-License-Identifier: GPL-3.0-or-later
"""What a scene strip shows of the scene in document.py, for strip.SCENE in parity.json.

A case has the props of the strip and
    clear   the shown scene has no background,
    slide   where its cube is at frame 1 and at frame 3,
    marks   [frame, camera] of its timeline markers; "Side" is a second camera, "Off" one that does not render,
    eye     the camera of the strip,
    rough   its first view layer does not render, and its second has 3 samples,
    none    no view layer renders,
    layer   the view layer of the strip,
    first   the first frame of the shown scene,
    trim    frames cut off the content of the strip,
    inner   [name, channel, start, length, color] of the strips in the shown scene,
    back    the color of a strip below,
    frames  the frames to render.
"""
import os
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import document


def color(editor, name, channel, start, length, rgb):
    x = editor.strips.new_effect(name, "COLOR", channel, start, length=length)
    x.color = rgb
    return x


def check(case, writer):
    import items
    shot = document.build()
    shot.render.film_transparent = case.get("clear", False)
    shot.frame_start = case.get("first", 1)
    shot.frame_end = shot.frame_start + 9
    cube = shot.objects["Cube"]
    for frame, x in zip((1, 3), case.get("slide", [])):
        cube.location.x = x
        cube.keyframe_insert("location", index=0, frame=frame)
    eyes = {"Main": shot.camera}
    for name, off in (("Side", False), ("Off", True)):
        o = bpy.data.objects.new(name, shot.camera.data)
        o.location, o.rotation_euler, o.hide_render = (1.5, 0.5, 4.5), (0.0, 0.3, 0.2), off
        shot.collection.objects.link(o)
        eyes[name] = o
    for frame, name in case.get("marks", []):
        shot.timeline_markers.new("M", frame=frame).camera = eyes[name]
    if case.get("rough"):
        shot.view_layers.new("Rough").samples = 3
        shot.view_layers[0].use = False
    if case.get("none"):
        shot.view_layers[0].use = False
    for spec in case.get("inner", []):
        color(shot.sequence_editor_create(), *spec)
    film = bpy.data.scenes.new("Film")
    film.render.resolution_x, film.render.resolution_y = shot.render.resolution_x, shot.render.resolution_y
    film.view_settings.view_transform = "Standard"
    film.render.dither_intensity = 0
    editor = film.sequence_editor_create()
    if "back" in case:
        color(editor, "back", 1, 1, 20, case["back"])
    strip = editor.strips.new_scene("shot", shot, 2, 1)
    if "eye" in case:
        strip.scene_camera = eyes[case["eye"]]
    strip.content_trim_start = case.get("trim", 0)
    if "layer" in case:
        strip.view_layer = shot.view_layers[case["layer"]]
    for key, value in case.get("props", {}).items():
        setattr(strip, key, value)
    bpy.context.window.scene = film
    how = film.render.image_settings
    how.file_format, how.color_mode, how.color_depth, how.exr_codec = "OPEN_EXR", "RGBA", "32", "ZIP"
    out = {}
    for frame in case["frames"]:
        film.frame_set(frame)
        film.render.filepath = os.path.join(writer.folder, "%s-%s.exr" % (writer.case, frame))
        bpy.ops.render.render(write_still=True)
        out["frame %s" % frame] = items.image_file(film.render.filepath, writer)
    return out
