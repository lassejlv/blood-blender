# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender 5.3.1 node_composite_corner_pin.cc and node_composite_plane_track_deform.cc.
Run: ~/blender/blender -b --factory-startup --python pkg/pixels/oracle/plane.py
"""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tracking import clip_editor, new_clip, place, track

UNIT = ((0, 0), (1, 0), (1, 1), (0, 1))
QUAD = ((.12, .13), (.9, .21), (.82, .92), (.17, .74))
LEFT = ((.02, .29), (.76, .06), (.80, .82), (.05, .9))
RIGHT = ((.28, .04), (.95, .36), (.73, .98), (.26, .66))


def pin(c, photo, tilted):
    sockets = ("Lower Left", "Lower Right", "Upper Right", "Upper Left")
    for name, image, quad, interp, ex, ey in (
            ("standard", photo, QUAD, "Bilinear", "Clip", "Clip"),
            ("nearest", photo, LEFT, "Nearest", "Clip", "Repeat"),
            ("cubic", photo, RIGHT, "Bicubic", "Extend", "Clip"),
            ("ewa", photo, QUAD, "Anisotropic", "Repeat", "Extend"),
            ("repeat", photo, LEFT, "Bilinear", "Repeat", "Extend"),
            ("tilted", tilted, RIGHT, "Bilinear", "Clip", "Clip"),
            ("identity", photo, UNIT, "Bicubic", "Clip", "Clip"),
            ("crossed", photo, (QUAD[1], QUAD[0], *QUAD[2:]), "Bilinear", "Clip", "Clip")):
        values = dict(zip(sockets, quad))
        values.update({"Interpolation": interp, "Extension X": ex, "Extension Y": ey})
        n = c.node("CompositorNodeCornerPin", values, {"Image": image})
        c.want(name, n.outputs["Image"])
        if name in ("crossed", "identity"):
            c.value("constant", n.outputs["Plane"])
        else:
            c.want(name + "_mask", n.outputs["Plane"])


def plane_track(c, name, samples, width=27, height=19):
    clip = new_clip(c, name, width, height)
    clip.frame_start = 1
    for index, (x, y) in enumerate(QUAD):
        track(clip, "t%d" % index, [(3, x, y)])
    with clip_editor(clip):
        bpy.ops.clip.create_plane_track()
    clip.frame_start = 3
    plane = clip.tracking.plane_tracks[0]
    for frame, points in samples:
        if not plane.markers.find_frame(frame):
            plane.markers.insert_frame(frame)
        plane.markers.find_frame(frame).corners = points
    for frame in {m.frame for m in plane.markers} - {f for f, _ in samples}:
        plane.markers.delete_frame(frame)
    assert [m.frame for m in plane.markers] == [f for f, _ in samples]
    return dict(clip=clip, tracking_object=clip.tracking.objects[0].name, plane_track_name=plane.name)


def deform(c, photo, tilted):
    plane = plane_track(c, "plane", [(2, LEFT), (3, QUAD), (4, RIGHT)])
    gap = plane_track(c, "gap", [(1, LEFT), (3, QUAD), (5, RIGHT)])
    for name, image, props, samples, shutter in (
            ("plane", photo, plane, 0, .5), ("motion", photo, plane, 7, .8),
            ("long", photo, plane, 64, 1), ("step", photo, gap, 4, 1), ("turned", tilted, plane, 1, 1),
            ("missing", photo, dict(plane, plane_track_name="unknown"), 0, .5)):
        values = {"Motion Blur": samples != 0, "Samples": samples or 16, "Shutter": shutter}
        n = c.node("CompositorNodePlaneTrackDeform", values, {"Image": image}, props)
        c.want(name, n.outputs["Image"])
        if name == "missing":
            c.value("constant", n.outputs["Plane"])
        else:
            c.want(name + "_mask", n.outputs["Plane"])
    color = c.node("CompositorNodeCombineColor", {"Red": .3, "Green": .2, "Blue": -.1, "Alpha": .7}).outputs[0]
    for kind, props in (("CornerPin", {}), ("PlaneTrackDeform", plane)):
        n = c.node("CompositorNode" + kind, links={"Image": color}, props=props)
        if kind == "CornerPin":
            n.inputs["Lower Left"].default_value = QUAD[0]
        for socket in n.outputs:
            c.value("constant", socket)


if __name__ == "__main__":
    cases = place.Place()
    cases.scene.frame_set(5)
    source = cases.named("photo")
    turned = cases.node("CompositorNodeTransform", {"X": 1.3, "Y": -2.4, "Angle": .29,
                                                   "Scale": .8}, {"Image": source}).outputs[0]
    pin(cases, source, turned)
    deform(cases, source, turned)
    cases.run("plane")
