# SPDX-License-Identifier: GPL-3.0-or-later
"""Times Blender on a grid of about a million quads, for comparison with formats.bench:

    ~/blender/blender --background --factory-startup --python pkg/formats/testdata/bench.py -- /tmp/bench obj
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy

import dump
import scenes

OPS = {
    "obj": (lambda p: bpy.ops.wm.obj_export(filepath=p, check_existing=False), lambda p: bpy.ops.wm.obj_import(filepath=p)),
    "stl": (lambda p: bpy.ops.wm.stl_export(filepath=p, check_existing=False), lambda p: bpy.ops.wm.stl_import(filepath=p)),
    "ply": (lambda p: bpy.ops.wm.ply_export(filepath=p, check_existing=False), lambda p: bpy.ops.wm.ply_import(filepath=p)),
    "glb": (lambda p: bpy.ops.export_scene.gltf(filepath=p, export_format="GLB"), lambda p: bpy.ops.import_scene.gltf(filepath=p)),
    "fbx": (lambda p: bpy.ops.export_scene.fbx(filepath=p), lambda p: bpy.ops.wm.fbx_import(filepath=p)),
    "usdc": (lambda p: bpy.ops.wm.usd_export(filepath=p), lambda p: bpy.ops.wm.usd_import(filepath=p)),
    "abc": (lambda p: bpy.ops.wm.alembic_export(filepath=p), lambda p: bpy.ops.wm.alembic_import(filepath=p)),
}


def grid(n):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=n, y_subdivisions=n)
    o = bpy.context.object
    m = o.data
    import numpy as np
    co = np.zeros(len(m.vertices) * 3, dtype=np.float32)
    m.vertices.foreach_get("co", co)
    co[2::3] = np.sin(co[0::3] * 20) * np.cos(co[1::3] * 17) * 0.1
    m.vertices.foreach_set("co", co)
    m.polygons.foreach_set("use_smooth", [True] * len(m.polygons))
    m.update()
    return o


if __name__ == "__main__":
    folder, kinds = sys.argv[sys.argv.index("--") + 1], sys.argv[sys.argv.index("--") + 2:]
    os.makedirs(folder, exist_ok=True)
    for kind in kinds or OPS:
        dump.clear()
        grid(1000)
        path = os.path.join(folder, "grid." + kind)
        t = time.perf_counter()
        OPS[kind][0](path)
        wrote = time.perf_counter() - t
        dump.clear()
        t = time.perf_counter()
        OPS[kind][1](path)
        print("BENCH %s: Blender writes in %.0f ms, reads in %.0f ms, %.0f MB" % (
            kind, wrote * 1000, (time.perf_counter() - t) * 1000, os.path.getsize(path) / 1e6))
