# SPDX-License-Identifier: GPL-3.0-or-later
"""blender -b --factory-startup -t 1 --python-exit-code 1 -P pkg/rig/tools/solved_clip.py

Films points in front of a moving camera, and more points on a thing that moves by itself, lets
Blender solve both, and keeps the clip for parity/tracking.py and its numbers for the port."""
import json
import os
import random
import tempfile
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

random.seed(51)
W, H, LENGTH, LENS = 640, 360, 12, 30 / 36
here = Path(__file__).resolve().parent.parent / "parity"
folder = tempfile.mkdtemp()
image = bpy.data.images.new("frame", W, H)
image.file_format = "PNG"
for f in range(1, LENGTH + 1):
    image.filepath_raw = os.path.join(folder, "%04d.png" % f)
    image.save()
clip = bpy.data.movieclips.load(os.path.join(folder, "0001.png"))
clip.name = "Solved"
clip.frame_start = 5
tracking = clip.tracking
tracking.camera.sensor_width, tracking.camera.focal_length = 36, 30


def shoot(tracks, path):
    for i in range(10):
        p = Vector((random.uniform(-2, 2), random.uniform(-1, 1), random.uniform(-9, -5)))
        t = tracks.new(name="T%02d" % i, frame=1)
        for f in range(1, LENGTH + 1):
            if i == 2 and f in (6, 7):
                continue
            q = path(f).inverted() @ p
            t.markers.insert_frame(f, co=(.5 + LENS * q[0] / -q[2], .5 + LENS * q[1] / -q[2] * W / H))


shoot(tracking.tracks, lambda f: Matrix.LocRotScale(Vector((.24 * f, .06 * f, .04 * f)), Matrix.Rotation(.024 * f, 3, "Y"), None))
thing = tracking.objects.new("thing")
thing.scale = 1.7
shoot(thing.tracks, lambda f: Matrix.LocRotScale(Vector((-.2 * f, .04 * f, .06 * f)), Matrix.Rotation(-.04 * f, 3, "Y"), None))
tracking.tracks[1].offset = (.05, -.03)
window = bpy.context.window_manager.windows[0]
area = window.screen.areas[0]
area.type = "CLIP_EDITOR"
area.spaces.active.clip = clip
data = {"size": list(clip.size), "frame_start": clip.frame_start, "sensor_width": tracking.camera.sensor_width,
        "focal": tracking.camera.focal_length_pixels, "scale": thing.scale, "objects": []}
for ob in tracking.objects:
    tracking.objects.active = ob
    ob.keyframe_a, ob.keyframe_b = 1, LENGTH
    with bpy.context.temp_override(window=window, area=area, region=[r for r in area.regions if r.type == "WINDOW"][0]):
        assert bpy.ops.clip.solve_camera() == {"FINISHED"}
    assert ob.reconstruction.is_valid, ob.name
    cameras = ob.reconstruction.cameras
    tracks = [ob.tracks[i] for i in range(3)]
    assert all(t.has_bundle for t in tracks)
    data["objects"].append({
        "frames": [c.frame for c in cameras], "matrices": [x for c in cameras for col in c.matrix.col for x in col],
        "tracks": [{"name": t.name, "offset": list(t.offset), "bundle": list(t.bundle), "frames": [m.frame for m in t.markers],
                    "co": [x for m in t.markers for x in m.co]} for t in tracks]})
clip.filepath = "//solved.png"
clip.use_fake_user = True
bpy.data.libraries.write(str(here / "solved.blend"), {clip}, compress=True)
(here / "solved.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")
print("focal", data["focal"], "cameras", len(data["objects"][0]["frames"]))
