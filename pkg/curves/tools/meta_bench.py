# SPDX-License-Identifier: GPL-3.0-or-later
"""Times Blender on the families of the bench_polygonize_* functions in meta/polygonize.blood:

    blender --background --factory-startup --python pkg/curves/tools/meta_bench.py
"""
import time

import bpy

for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob)
for kind, size in (("BALL", 0.1), ("BALL", 0.03), ("CUBE", 0.1)):
    mb = bpy.data.metaballs.new("M")
    mb.resolution = size
    for i in range(125):
        e = mb.elements.new(type=kind)
        e.co = (i // 25 * 0.9, i // 5 % 5 * 0.9, i % 5 * 0.9)
        e.radius = 1.0
        e.size_x, e.size_y, e.size_z = 0.2, 0.1, 0.15
    ob = bpy.data.objects.new("M", mb)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    times = []
    for _ in range(25):
        mb.update_tag()
        start = time.perf_counter()
        dg.update()
        times.append(time.perf_counter() - start)
    faces = len(ob.evaluated_get(dg).to_mesh().polygons)
    times.sort()
    print("%s %g: %d faces, median %.2f ms, best %.2f ms" % (kind, size, faces, times[12] * 1000, times[0] * 1000))
    bpy.data.objects.remove(ob)
