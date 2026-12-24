# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender 5.3.1 CPU, node_composite_keying_screen.cc and cached_resources/intern/keying_screen.cc.

~/blender/blender -b --factory-startup --python pkg/pixels/oracle/keying_screen.py
"""
import os
import sys

import bpy
import numpy as np
import OpenImageIO as oiio

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comp
import pxf

c = comp.Cases()
w, h = 24, 16
frame = comp.noise(w, h, 199, alpha=False)
corners = [(-2, -2), (2, -2), (2, 2), (-2, 2)]
quad = [(-2.1, -1.5), (1.5, -2.5), (2.25, 1.75), (-2.5, 2.25)]
markers = [
    ((4.5, 4.5), (0, 0), corners, False),
    ((18, 7), (-0.75, 0.5), quad, False),
    ((9.5, 14), (1.75, 0.75), corners, False),
    ((13, 5), (0, 0), corners, True),
    ((22, 10), (4, 0), corners, False),
]


def tracked_clip(ext):
    byte = ext == "png"
    path = os.path.join(c.dir, "markers." + ext)
    data = (frame * 255).astype(np.uint8) if byte else frame
    out = oiio.ImageOutput.create(path)
    assert out.open(path, oiio.ImageSpec(w, h, 4, oiio.UINT8 if byte else oiio.FLOAT))
    assert out.write_image(np.ascontiguousarray(data[::-1]))
    out.close()
    pxf.save("keying_screen/in_" + ext, data / np.float32(255) if byte else data)
    clip = bpy.data.movieclips.load(path)
    assert clip.size[:] == (w, h)
    tracking = clip.tracking.objects.active
    rows = []
    for i, (pos, offset, shape, disabled) in enumerate(markers):
        track = tracking.tracks.new(name=f"marker_{i}", frame=1)
        marker = track.markers[0]
        marker.co = (pos[0] / w, pos[1] / h)
        marker.pattern_corners = [(x / w, y / h) for x, y in shape]
        marker.search_min = (-6 / w, -6 / h)
        marker.search_max = (6 / w, 6 / h)
        track.offset = (offset[0] / w, offset[1] / h)
        marker.mute = disabled
        rows.append([*marker.co, *track.offset, *marker.search_min, *marker.search_max,
                     *(v for p in marker.pattern_corners for v in p), marker.mute])
    pxf.save("keying_screen/markers", np.float32(rows))
    return clip


for ext in ("exr", "png"):
    clip = tracked_clip(ext)
    for smoothness in (0, 0.37, 1):
        n = c.node("CompositorNodeKeyingScreen", {0: smoothness},
                   props={"clip": clip, "tracking_object": "Missing" if smoothness == 1 else clip.tracking.objects.active.name})
        c.want(f"{ext}_{int(smoothness * 100)}", n.outputs[0])

empty = c.node("CompositorNodeKeyingScreen").outputs[0]
c.want("empty", c.node("CompositorNodeBlankImage", {"Size": (1, 1)}, {"Color": empty}).outputs[0])
c.run("keying_screen")
