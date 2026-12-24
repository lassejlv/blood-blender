# SPDX-License-Identifier: GPL-3.0-or-later
"""Movie Distortion with every lens model, for pkg/pixels/comp/distortion_tests.blood.

Also reads Image Coordinates and Image Info from an image whose data window is larger than its display
window, which only this node makes."""
import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import place

c = place.Place()
photo, wild = c.named("photo"), c.named("wild")


def clip(model, w=40, h=30, focal=38, principal=(0.1, -0.2), aspect=1, **k):
    path = os.path.join(c.dir, "clip_%d.png" % len(bpy.data.movieclips))
    i = bpy.data.images.new("clip", w, h)
    i.filepath_raw, i.file_format = path, "PNG"
    i.save()
    m = bpy.data.movieclips.load(path)
    assert m.size[:] == (w, h)
    t = m.tracking.camera
    t.distortion_model, t.focal_length_pixels, t.principal_point, t.pixel_aspect = model, focal, principal, aspect
    for name, v in k.items():
        setattr(t, name, v)
    return m


CLIPS = {
    "polynomial": clip("POLYNOMIAL", k1=-0.35, k2=0.2, k3=0.05),
    "polynomial_out": clip("POLYNOMIAL", k1=0.4, k2=0.1, aspect=1.25),
    "division": clip("DIVISION", division_k1=0.25, division_k2=-0.1),
    "division_in": clip("DIVISION", division_k1=-0.3, division_k2=0.02, principal=(0, 0)),
    "nuke": clip("NUKE", nuke_k1=0.2, nuke_k2=0.05, nuke_p1=0.1, nuke_p2=-0.07),
    "nuke_in": clip("NUKE", nuke_k1=-0.15, nuke_k2=0.03, aspect=0.8),
    "brown": clip("BROWN", brown_k1=-0.2, brown_k2=0.1, brown_k3=-0.03, brown_k4=0.01, brown_p1=0.03, brown_p2=-0.02),
    "brown_out": clip("BROWN", brown_k1=0.3, brown_p1=-0.05),
    "none": clip("POLYNOMIAL"),
}


def node(image, name, how):
    return c.node("CompositorNodeMovieDistortion", {"Type": how}, {"Image": image}, {"clip": CLIPS[name]}).outputs[0]


for name in CLIPS:
    for how in ("Undistort", "Distort"):
        c.want("%s_%s" % (name, how.lower()), node(wild, name, how))
wide = node(photo, "polynomial_out", "Distort")
c.want("wide", wide)
c.want("twice", node(wide, "division", "Distort"))
c.want("wide_onto", c.onto(wild, wide))
tilt = c.node("CompositorNodeTransform", {"X": 4.5, "Y": -2.6, "Angle": math.radians(33), "Scale": 1.4}, {"Image": wide}).outputs[0]
c.want("wide_tilted", c.onto(wild, tilt))
for out in c.node("CompositorNodeImageCoordinates", links={"Image": wide}).outputs:
    c.want("wide_" + out.name.lower(), out, "RGBA")
for image in (wide, tilt):
    for out in c.node("CompositorNodeImageInfo", links={"Image": image}).outputs:
        c.value("wide_info", out)
c.run("distortion")
