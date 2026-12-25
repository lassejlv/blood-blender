# SPDX-License-Identifier: GPL-3.0-or-later
"""What Blender says about its movie clips, masks and annotations, under the names of the document in pkg/core.

As a script it writes the facts of one file: blender -b FILE -P clip_facts.py -- OUT.json
"""
import ctypes
import json
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from facts import plain, props  # noqa: E402

# What Python does not show is read from the structs: DNA_tracking_types.h and DNA_mask_types.h, with 64 bits.


def word(x, at):
    return ctypes.c_int.from_address(x.as_pointer() + at).value


def pointer(x, at):
    return ctypes.c_uint64.from_address(x.as_pointer() + at).value


def index(items, address):
    return next((i for i, x in enumerate(items) if x.as_pointer() == address), -1)


def pairs(v):
    return [[plain(x) for x in p] for p in v]


def marker(m):
    flag = word(m, 60)
    return {**props(m, "TRACKING_MARKER"), "pattern_corners": pairs(m.pattern_corners), "graph_select_x": flag & 4 != 0, "graph_select_y": flag & 8 != 0}


def tracking_object(o):
    tracks, planes = list(o.tracks), list(o.plane_tracks)
    # active_track and active_plane_track stand behind the two lists.
    return {**props(o, "TRACKING_OBJECT"), "active_track": index(tracks, pointer(o, 120)), "active_plane_track": index(planes, pointer(o, 128)),
            "tracks": [{**props(t, "TRACKING_TRACK"), "dopesheet_select": word(t, 152) & 1024 != 0, "markers": [marker(m) for m in t.markers]} for t in tracks],
            "plane_tracks": [{**props(p, "TRACKING_PLANE_TRACK"), "hide": word(p, 108) & 2 != 0, "point_tracks": [tracks[index(tracks, a)].name for a in (ctypes.c_uint64 * word(p, 88)).from_address(pointer(p, 80))],
                              "markers": [{**props(m, "TRACKING_PLANE_MARKER"), "corners": pairs(m.corners), "is_tracked": word(m, 36) & 2 != 0} for m in p.markers]} for p in planes],
            "reconstruction": {**props(o.reconstruction, "TRACKING_RECONSTRUCTION"), "cameras": [props(c, "RECONSTRUCTED_CAMERA") for c in o.reconstruction.cameras]}}


def clip(c):
    t = c.tracking
    s = t.stabilization
    return {**props(c, "MOVIE_CLIP"), "size": list(c.size), "colorspace_settings": {"name": c.colorspace_settings.name}, "proxy": props(c.proxy, "MOVIE_CLIP_PROXY"),
            "tracking": {"camera": props(t.camera, "TRACKING_CAMERA"), "settings": props(t.settings, "TRACKING_SETTINGS"), "dopesheet": props(t.dopesheet, "TRACKING_DOPESHEET"),
                         "stabilization": {**props(s, "TRACKING_STABILIZATION"), "tracks": [x.name for x in s.tracks], "rotation_tracks": [x.name for x in s.rotation_tracks]},
                         "active_object_index": t.active_object_index, "objects": [tracking_object(o) for o in t.objects]}}


def shapes(layer):
    at = pointer(layer, 96)
    out = []
    while at:
        after, _, data = (ctypes.c_uint64 * 3).from_address(at)
        count, frame, flag = (ctypes.c_int * 3).from_address(at + 24)
        n = [plain(x) for x in (ctypes.c_float * (8 * count)).from_address(data)] if count else []
        out.append({"frame": frame, "select": flag & 1 != 0, "points": [{"handle_left": n[i:i + 2], "co": n[i + 2:i + 4], "handle_right": n[i + 4:i + 6], "weight": n[i + 6]} for i in range(0, len(n), 8)]})
        at = after
    return out


def point(p):
    at = p.parent.as_pointer()
    corners = [plain(x) for x in (ctypes.c_float * 8).from_address(at + 152)]
    return {**props(p, "MASK_SPLINE_POINT"), "handle_left": plain(p.handle_left), "co": plain(p.co), "handle_right": plain(p.handle_right), "handle_left_type": p.handle_left_type, "handle_right_type": p.handle_right_type,
            "feather_points": [props(f, "MASK_SPLINE_POINT_U_W") for f in p.feather_points],
            "parent": {**props(p.parent, "MASK_PARENT"), "parent_orig": [plain(x) for x in (ctypes.c_float * 2).from_address(at + 144)], "parent_corners_orig": [corners[i:i + 2] for i in range(0, 8, 2)]}}


def mask(m):
    layers = []
    for l in m.layers:
        splines, active, held = list(l.splines), pointer(l, 112), pointer(l, 120)
        i = index(splines, active)
        layers.append({**props(l, "MASK_LAYER"), "active_spline": i, "active_point": index(splines[i].points, held) if i >= 0 else -1, "shapes": shapes(l),
                       "splines": [{**props(s, "MASK_SPLINE"), "select": word(s, 16) & 1 != 0, "points": [point(p) for p in s.points]} for s in splines]})
    return {**props(m, "MASK"), "layers": layers}


def annotation(a):
    layers = list(a.layers)
    return {"active_index": a.layers.active_index,
            "layers": [{**props(l, "ANNOTATION_LAYER"), "frames": [{**props(f, "ANNOTATION_FRAME"), "strokes": [{"display_mode": s.display_mode, "points": [plain(p.co) for p in s.points]} for s in f.strokes]} for f in l.frames]} for l in layers]}


def facts():
    out = {"MovieClip/" + c.name: clip(c) for c in bpy.data.movieclips}
    out.update({"Mask/" + m.name: mask(m) for m in bpy.data.masks})
    out.update({"Annotation/" + a.name: annotation(a) for a in bpy.data.annotations})
    for c in bpy.data.cameras:
        out["Camera/" + c.name] = {"show_background_images": c.show_background_images, "background_images": [{**props(b, "CAMERA_BACKGROUND"), "clip_user": props(b.clip_user, "MOVIE_CLIP_USER")} for b in c.background_images]}
    for w in bpy.data.worlds:
        out["World/" + w.name] = {"light_settings": {"ao_factor": plain(w.light_settings.ao_factor), "distance": plain(w.light_settings.distance)}}
    s = bpy.context.scene
    out["Scene/" + s.name] = {"active_clip": plain(s.active_clip), "render": {"use_motion_blur": s.render.use_motion_blur}}
    return out


if __name__ == "__main__" and "--" in sys.argv:
    with open(sys.argv[-1], "w") as f:
        json.dump(facts(), f, indent=0, sort_keys=True)
