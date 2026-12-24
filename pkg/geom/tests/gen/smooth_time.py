# SPDX-License-Identifier: GPL-3.0-or-later
"""Times the smoothing modifiers on the grids of smooth/smooth_bench.blood: the best of five runs
with the modifier, less the best without it.
~/blender/blender --background --threads 1 --python pkg/geom/tests/gen/smooth_time.py"""
import time

import bpy
import numpy


def grid(n):
    w = n + 1
    y, x = numpy.divmod(numpy.arange(w * w), w)
    co = numpy.stack([x * 0.01, y * 0.01, numpy.random.default_rng(1).random(w * w) * 0.01], 1).astype(numpy.float32)
    q = (numpy.arange(n)[:, None] * w + numpy.arange(n)).ravel()
    me = bpy.data.meshes.new("grid")
    me.vertices.add(w * w)
    me.vertices.foreach_set("co", co.ravel())
    me.loops.add(n * n * 4)
    me.loops.foreach_set("vertex_index", numpy.stack([q, q + 1, q + w + 1, q + w], 1).ravel())
    me.polygons.add(n * n)
    me.polygons.foreach_set("loop_start", numpy.arange(n * n) * 4)
    me.update(calc_edges=True)
    ob = bpy.data.objects.new("grid", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def once(ob):
    ob.data.update_tag()
    t = time.perf_counter()
    ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices[0].co
    return (time.perf_counter() - t) * 1000


def measure(n, name, kind, runs=5, **props):
    ob = grid(n)
    once(ob)
    # A modifier that does nothing costs the copy of the mesh too.
    mod = ob.modifiers.new("m", 'SMOOTH')
    mod.iterations = 0
    base = min(once(ob) for _ in range(runs))
    ob.modifiers.clear()
    mod = ob.modifiers.new("m", kind)
    for k, v in props.items():
        setattr(mod, k, v)
    print("%-18s %8.1f ms" % (name, min(once(ob) for _ in range(runs)) - base), flush=True)
    bpy.data.objects.remove(ob)


measure(1000, "smooth", 'SMOOTH', factor=0.5, iterations=5)
measure(1000, "corrective", 'CORRECTIVE_SMOOTH')
measure(1000, "corrective length", 'CORRECTIVE_SMOOTH', smooth_type='LENGTH_WEIGHTED')
measure(200, "laplacian", 'LAPLACIANSMOOTH', runs=2, lambda_factor=0.5, lambda_border=0.1)
