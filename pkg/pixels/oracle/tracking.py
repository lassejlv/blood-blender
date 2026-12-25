# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender 5.3.1 node_composite_track_position.cc and node_composite_stabilize_2d.cc.
Run: ~/blender/blender -b --factory-startup --python pkg/pixels/oracle/tracking.py
"""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import place


def new_clip(c, name, width=40, height=30):
    path = os.path.join(c.dir, name + ".png")
    i = bpy.data.images.new(name, width, height)
    i.filepath_raw, i.file_format = path, "PNG"
    i.save()
    clip = bpy.data.movieclips.load(path)
    clip.frame_start = 3
    return clip


def clip_editor(clip):
    window = bpy.context.window_manager.windows[0]
    area = window.screen.areas[0]
    area.type = "CLIP_EDITOR"
    space = area.spaces.active
    space.clip, space.mode = clip, "TRACKING"
    region = next(r for r in area.regions if r.type == "WINDOW")
    return bpy.context.temp_override(window=window, area=area, region=region, space_data=space)


def track(clip, name, points, weight=1):
    t = clip.tracking.tracks.new(name=name, frame=points[0][0])
    t.weight_stab = weight
    for j, (frame, x, y) in enumerate(points):
        m = t.markers.insert_frame(frame, co=(x, y)) if j else t.markers[0]
        m.co = x, y
    t.select = True
    return t


def position(c):
    clip = new_clip(c, "position")
    t = track(clip, "pin", [(1, .1, .9), (2, .5, .6), (3, .33, .7), (4, .2, .4),
                            (5, .7, .3), (8, .8, .1), (11, .9, .8)])
    t.markers[0].mute = True
    t.markers[4].mute = True
    t.offset = .12, .15
    props = dict(clip=clip, tracking_object=clip.tracking.objects[0].name, track_name=t.name)
    for mode, frame in [("Absolute", 0), ("Relative Start", 0), ("Relative Frame", 6),
                        *(("Absolute Frame", f) for f in (1, 3, 4, 6, 7, 8, 9, 12, 19)), ("Absolute", 0)]:
        n = c.node("CompositorNodeTrackPos", {"Mode": mode, "Frame": frame}, props=props)
        for output in n.outputs:
            c.value("position", output)
        if frame == 19:
            props["track_name"] = "missing"


def stabilize(c):
    photo, wild = c.named("photo"), c.named("wild")
    for name in ("move", "rotate", "zoom", "auto", "limit", "disabled", "animated", "empty"):
        clip = new_clip(c, name)
        a = track(clip, "a", [(1, .1, .2), (2, .12, .24), (3, .15, .25), (5, .24, .29)])
        b = track(clip, "b", [(1, .67, .2), (2, .66, .27), (3, .7, .29), (5, .67, .35)], .7)
        b.markers[2].mute = True
        track(clip, "c", [(2, .29, .84), (3, .27, .88), (5, .32, .91)], .35)
        with clip_editor(clip):
            bpy.ops.clip.stabilize_2d_add()
            a.select = False
            bpy.ops.clip.stabilize_2d_rotation_add()
        s = clip.tracking.stabilization
        assert len(s.tracks) == 3 and len(s.rotation_tracks) == 2
        s.use_2d_stabilization = name != "disabled"
        s.use_stabilize_rotation = name != "move"
        s.use_stabilize_scale = name not in ("move", "rotate")
        s.use_autoscale = name in ("auto", "limit", "animated")
        s.scale_max = 1.07 if name == "limit" else 0
        s.anchor_frame = 2 if name == "rotate" else 1
        clip.tracking.camera.pixel_aspect = 1.25
        s.influence_location, s.influence_rotation, s.influence_scale = .8, .6, .7
        s.target_position, s.target_rotation, s.target_scale = (.03, -.02), .08, 1.16
        if name == "animated":
            for frame, weight, influence in [(3, .6, 1), (4, .35, .9), (5, .5, .6), (6, .85, .5), (7, .75, .2)]:
                a.weight_stab = weight
                a.keyframe_insert(data_path="weight_stab", frame=frame)
                s.influence_location = influence
                s.keyframe_insert(data_path="influence_location", frame=frame)
            c.scene.frame_set(5)
        if name == "empty":
            for t in clip.tracking.tracks:
                t.weight_stab = 0
        for frame in ((1, 4, 5, 6, 7, 12) if name == "zoom" else (7,)):
            time = c.node("FunctionNodeInputInt", props={"integer": frame}).outputs[0]
            opts = {"Invert": frame == 6, "Interpolation": "Bicubic" if frame == 6 else "Bilinear",
                    "Extension X": "Repeat" if frame == 6 else "Clip", "Extension Y": "Extend"}
            out = c.node("CompositorNodeStabilize", opts, {"Image": photo, "Frame": time}, {"clip": clip}).outputs[0]
            c.want(f"{name}_{frame}", c.onto(wild, out))


if __name__ == "__main__":
    cases = place.Place()
    cases.scene.frame_set(5)
    position(cases)
    stabilize(cases)
    cases.run("tracking")
