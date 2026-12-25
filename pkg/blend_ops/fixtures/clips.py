# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes clips.blend, with a tracked clip, a mask and an annotation in which every property the document knows has an
unusual value, and clips.json with what Blender says about them.

    ~/blender/blender -b --factory-startup -P pkg/blend_ops/fixtures/clips.py
"""
import importlib.util
import json
import os
import random
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path[:0] = [HERE, os.path.join(TOP, "tools", "parity", "oracle")]
import clip_facts  # noqa: E402
import facts  # noqa: E402

spec = importlib.util.spec_from_file_location("tracking_oracle", os.path.join(TOP, "pkg", "tracking", "oracle.py"))
tracking = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tracking)
rnd = random.Random(7)
KEEP = {"name", "frame", "frame_number", "filepath", "directory", "source", "frame_duration", "is_valid", "has_bundle", "clip", "image", "use_proxy", "use_proxy_custom_directory", "frame_start", "id", "parent", "sub_parent", "hide_select",
        "type", "active_layer_index", "active_track_index", "active_rotation_track_index", "units", "info", "co", "search_min", "search_max", "distortion_model"}


def shake(x, table):
    """Sets every property of the table to something it was not."""
    for id in facts.TABLE[table]:
        p = x.bl_rna.properties.get(id)
        if p is None or p.is_readonly or id in KEEP:
            continue
        if p.type == "BOOLEAN":
            setattr(x, id, not getattr(x, id))
        elif p.type in ("INT", "FLOAT"):
            low, high = max(p.soft_min, -20), min(p.soft_max, 20)
            value = (lambda: rnd.randint(int(low), int(high))) if p.type == "INT" else (lambda: rnd.uniform(low, high))
            setattr(x, id, [value() for _ in range(p.array_length)] if p.is_array else value())
        elif p.type == "ENUM":
            setattr(x, id, rnd.choice([i.identifier for i in p.enum_items if i.identifier != getattr(x, id)]))


def run(clip, name, **more):
    with tracking.editor(clip, None):
        bpy.context.space_data.clip_user.frame_current = bpy.context.scene.frame_current
        assert "FINISHED" in getattr(bpy.ops.clip, name)(**more), name


picture = os.path.join(TOP, "pkg", "tracking", "shots", "floor_0001.png")
rows = lambda x, y, n=6: [[f, x + 0.01 * f + rnd.uniform(-0.02, 0.02), y - 0.005 * f + rnd.uniform(-0.02, 0.02), f == 4, f % 2 == 0] for f in range(1, n)]
tracks = {name: {"markers": rows(*at), "location": name in "AC", "rotation": name in "BC"} for name, at in {"A": (0.2, 0.2), "B": (0.8, 0.25), "C": (0.75, 0.75), "D": (0.25, 0.7), "Lonely": (0.5, 0.5)}.items()}
clip = tracking.make_clip({"file": picture, "tracks": tracks, "stabilization": {}, "annotation": {"layers": [[[[[0.1, 0.2], [0.7, 0.3], [0.4, 0.9]]]], [[[[0.5, 0.5]]], [[[0.0, 1.0], [1.0, 0.25]], [[0.3, 0.3]]]]], "active": 1}})
clip.name = "Floor"
scene = bpy.context.scene
scene.frame_set(1)
ob = clip.tracking.objects[0]
for t in ob.tracks:
    t.select = t.name != "Lonely"
run(clip, "create_plane_track")
scene.frame_set(4)
for t in ob.tracks:
    t.select = t.name != "Lonely"
run(clip, "keyframe_insert")
run(clip, "copy_tracks")
run(clip, "tracking_object_new")
run(clip, "paste_tracks")
clip.tracking.active_object_index = 0
for t in (*ob.tracks, *clip.tracking.objects[1].tracks):
    shake(t, "TRACKING_TRACK")
ob.plane_tracks[0].name = "Table"
shake(ob.plane_tracks[0], "TRACKING_PLANE_TRACK")
shake(clip.tracking.objects[1], "TRACKING_OBJECT")
shake(clip, "MOVIE_CLIP")
clip.frame_start = 3
clip.use_proxy = clip.use_proxy_custom_directory = True
clip.proxy.directory = "//proxies/"
for x, table in ((clip.proxy, "MOVIE_CLIP_PROXY"), (clip.tracking.camera, "TRACKING_CAMERA"), (clip.tracking.settings, "TRACKING_SETTINGS"), (clip.tracking.dopesheet, "TRACKING_DOPESHEET"), (clip.tracking.stabilization, "TRACKING_STABILIZATION")):
    shake(x, table)
clip.tracking.camera.distortion_model = "BROWN"
for f, bits in zip(tracking.knots(ob.tracks[1]), (1, 2, 3, 0, 1)):
    f[0] |= bits << 2
ob.tracks.active = ob.tracks["C"]
clip.colorspace_settings.name = "Linear Rec.709"

# A solved one, whose cameras and points come from the solver.
import math  # noqa: E402

solved = {"P%d" % i: {"markers": [[f, 0.5 + (x - 0.09 * f) / (z - 0.05 * f) * 1.1, 0.5 + (y + 0.03 * f) / (z - 0.05 * f) * 1.5, 0, 0] for f in range(1, 7)]}
          for i, (x, y, z) in enumerate((rnd.uniform(-2, 2), rnd.uniform(-1.5, 1.5), rnd.uniform(5, 9)) for _ in range(12))}
shot = tracking.make_clip({"file": picture, "tracks": solved, "stabilization": {}, "object": {"keyframe_a": 1, "keyframe_b": 6}})
shot.name = "Shot"
scene.camera = bpy.data.objects["Camera"]
run(shot, "solve_camera")

point = lambda x, y, left="AUTO", right="AUTO", **more: {"co": [x, y], "handle_left": [x - 0.05, y - 0.02], "handle_right": [x + 0.05, y + 0.03], "weight": rnd.random() / 10, "handle_left_type": left, "handle_right_type": right, **more}
splines = [{"use_cyclic": True, "points": [point(0.7, 0.5, "FREE", "VECTOR", select_control_point=True), point(0.6, 0.7, "ALIGNED", "ALIGNED", select_left_handle=True, feather=[[0.2, 0.9, False], [0.7, 0.6, True]]), point(0.2, 0.4, "ALIGNED_DOUBLESIDE", "ALIGNED_DOUBLESIDE")]},
           {"use_cyclic": False, "points": [point(0.1, 0.1, track=["POINT_TRACK", "Camera", "A"]), point(0.3, 0.2, track=["PLANE_TRACK", "Camera", "Table"])]}]
mask = tracking.make_mask({"layers": [{"splines": splines, "active": [0, 1]}, {"splines": [], "hide_select": True}], "keys": [[1, 0, 0], [5, 0.1, 0.05, 1]]}, clip)
mask.name = "Hole"
for l in mask.layers:
    shake(l, "MASK_LAYER")
    for s in l.splines:
        shake(s, "MASK_SPLINE")
mask.active_layer_index = 1
shake(mask, "MASK")

drawing = clip.annotation
for l in drawing.layers:
    shake(l, "ANNOTATION_LAYER")
    for f in l.frames:
        shake(f, "ANNOTATION_FRAME")
        for s in f.strokes:
            shake(s, "ANNOTATION_STROKE")
drawing.layers[1].frames[1].strokes[1].display_mode = "2DSPACE"

camera = bpy.data.cameras["Camera"]
camera.show_background_images = True
for c in (clip, None):
    b = camera.background_images.new()
    shake(b, "CAMERA_BACKGROUND")
    b.source, b.clip = "MOVIE_CLIP", c
    shake(b.clip_user, "MOVIE_CLIP_USER")
scene.active_clip = shot
scene.render.use_motion_blur = True
world = bpy.data.worlds["World"]
world.light_settings.ao_factor, world.light_settings.distance = 0.25, 3.5
file = os.path.join(HERE, "clips.blend")
# Saved once before, so that the pictures are found beside it.
bpy.ops.wm.save_as_mainfile(filepath=file)
for x in (clip, shot):
    x.filepath = "//../../tracking/shots/" + os.path.basename(picture)
    x.use_fake_user = True
mask.use_fake_user = True

bpy.ops.wm.save_as_mainfile(filepath=file, compress=True, relative_remap=False)
bpy.ops.wm.open_mainfile(filepath=file)
with open(os.path.join(HERE, "clips.json"), "w") as out:
    json.dump(clip_facts.facts(), out, indent=0, sort_keys=True)
