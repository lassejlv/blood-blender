# SPDX-License-Identifier: GPL-3.0-or-later
"""Times Blender on 10,000 characters of the default font, glyphs already loaded: `to_curve`, which is the
layout, the outlines and a copy of the settings."""
import time

import bpy

cu = bpy.data.curves.new("t", "FONT")
cu.body = "".join(" " if i % 7 == 6 else chr(97 + i % 26) for i in range(10000))
cu.text_boxes[0].width = 30
ob = bpy.data.objects.new("t", cu)
bpy.context.scene.collection.objects.link(ob)
dg = bpy.context.evaluated_depsgraph_get()
ev = ob.evaluated_get(dg)
points = sum(len(s.bezier_points) for s in ev.to_curve(dg).splines)
best = 1e9
for _ in range(30):
    t = time.perf_counter()
    ev.to_curve(dg)
    best = min(best, time.perf_counter() - t)
    ev.to_curve_clear()
print("to_curve %.3f ms, %d points" % (best * 1e3, points))
