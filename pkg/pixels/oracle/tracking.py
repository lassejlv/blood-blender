# SPDX-License-Identifier: GPL-3.0-or-later
"""UNFINISHED: only shows how to build tracking data in the real Blender without a window. Nothing reads
its output yet. It is meant to grow into the oracle for Track Position, Stabilize 2D and Plane Track
Deform.

What the C++ does that is easy to miss:
- tracking_stabilize.cc looks for F-curves on target_pos, target_rot and target_zoom, names the RNA no
  longer has (target_position, target_rotation, target_scale), so only the influences and weight_stab
  can be read at other frames.
- `use_animation` is turned off at the end of every gap that is filled, so frames after a gap in the
  autoscale loop use the influences of the current frame.
- BKE_tracking_marker_get is a binary search with an uneven upper bound; port it as written.
- mul_m4_m4m4 adds (0 + 1) + (2 + 3)."""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import place

c = place.Place()
path = os.path.join(c.dir, "clip.png")
i = bpy.data.images.new("clip", 40, 30)
i.filepath_raw, i.file_format = path, "PNG"
i.save()
clip = bpy.data.movieclips.load(path)
tracks = clip.tracking.tracks
for n, (x, y) in enumerate(((0.1, 0.2), (0.7, 0.2), (0.7, 0.7), (0.1, 0.7))):
    t = tracks.new(name="t%d" % n, frame=1)
    t.markers[0].co = x, y
    t.markers.insert_frame(5, co=(x + 0.05, y - 0.02 * n))
    t.select = True

# The operators need an editor that shows the clip; the factory startup file has a window to turn into one.
window = bpy.context.window_manager.windows[0]
area = window.screen.areas[0]
area.type = "CLIP_EDITOR"
space = area.spaces.active
space.clip, space.mode = clip, "TRACKING"
region = next(r for r in area.regions if r.type == "WINDOW")
with bpy.context.temp_override(window=window, area=area, region=region, space_data=space):
    bpy.ops.clip.stabilize_2d_add()
    bpy.ops.clip.stabilize_2d_rotation_add()
    bpy.ops.clip.create_plane_track()
plane = clip.tracking.plane_tracks[0]
plane.markers.insert_frame(4)
plane.markers.find_frame(4).corners = (0.1, 0.1), (0.9, 0.2), (0.8, 0.9), (0.2, 0.7)
print(len(clip.tracking.stabilization.tracks), len(clip.tracking.stabilization.rotation_tracks),
      [(m.frame, [tuple(p) for p in m.corners]) for m in plane.markers])
