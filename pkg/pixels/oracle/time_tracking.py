# SPDX-License-Identifier: GPL-3.0-or-later
"""Time Blender 5.3.1 node_composite_{corner_pin,plane_track_deform,stabilize_2d}.cc.
Best of ten, subtracting an otherwise identical render with the node bypassed.
    taskset -c 2 ~/blender/blender -b --factory-startup -t 1 --python pkg/pixels/oracle/time_tracking.py
"""
import os
import shutil
import sys
import time

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plane
import tracking

w, h = 640, 360
c = plane.place.Place()
c.scene.frame_set(5)
c.scene.render.resolution_x, c.scene.render.resolution_y, c.scene.render.resolution_percentage = w, h, 100
c.tree.nodes.remove(c.file)
img = c.image(np.full((h, w, 4), .625, dtype=np.float32))
under = c.image(np.full((h, w, 4), .125, dtype=np.float32))
c.tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
out = c.tree.nodes.new("NodeGroupOutput")
sockets = ("Lower Left", "Lower Right", "Upper Right", "Upper Left")
pin = c.node("CompositorNodeCornerPin", dict(zip(sockets, plane.QUAD)), {"Image": img}).outputs[0]
props = plane.plane_track(c, "plane", [(2, plane.LEFT), (3, plane.QUAD), (4, plane.RIGHT)], w, h)


def deform(samples):
    values = {"Motion Blur": samples > 1, "Samples": samples, "Shutter": .8}
    return c.node("CompositorNodePlaneTrackDeform", values, {"Image": img}, props).outputs[0]


clip = tracking.new_clip(c, "stab", w, h)
tracking.track(clip, "a", [(1, .1, .2), (3, .15, .25)])
with tracking.clip_editor(clip):
    bpy.ops.clip.stabilize_2d_add()
clip.tracking.stabilization.use_2d_stabilization = True
stabilized = c.node("CompositorNodeStabilize", links={"Image": img}, props={"clip": clip}).outputs[0]
cases = {"base": img, "corner": pin, "plane": deform(1), "motion": deform(7),
         "mix": c.onto(under, img), "stabilize": c.onto(under, stabilized)}
best = dict.fromkeys(cases, float("inf"))
for _ in range(10):
    for name, src in cases.items():
        c.tree.links.new(src, out.inputs[0])
        start = time.perf_counter()
        bpy.ops.render.render()
        best[name] = min(best[name], (time.perf_counter() - start) * 1000)
for name in ("corner", "plane", "motion", "stabilize"):
    print(name, "%.2f ms" % (best[name] - best["mix" if name == "stabilize" else "base"]))
shutil.rmtree(c.dir)
