# SPDX-License-Identifier: GPL-3.0-or-later
"""What the checks of bpy start from: a scene with nothing else in the file, and functions to fill it."""
SETUP = """
import bpy, math, os, sys, tempfile
from mathutils import Color, Euler, Matrix, Vector
C, D = bpy.context, bpy.data
for kind in ("objects", "meshes", "materials", "node_groups", "images", "actions", "armatures", "cameras", "lights", "curves", "texts"):
    for x in list(getattr(D, kind)): getattr(D, kind).remove(x)
S = C.scene; S.cursor.location = S.cursor.rotation_euler = (0, 0, 0); S.frame_set(1)

def grid(name="M", n=3, m=2, gap=0):
    me = D.meshes.new(name)
    me.from_pydata([(x, y, .1 * x * y) for y in range(m + 1) for x in range(n + 1)], [], [(y * (n + 1) + x, y * (n + 1) + x + 1, (y + 1) * (n + 1) + x + 1, (y + 1) * (n + 1) + x) for y in range(m) for x in range(n)])
    uv = me.uv_layers.new(name="UV")
    for p in me.polygons:
        for i in p.loop_indices: v = me.vertices[me.loops[i].vertex_index].co; uv.data[i].uv = (v.x + (gap if p.index % n >= n // 2 else 0), v.y)
    return me

def add(name, data=None):
    o = D.objects.new(name, data); S.collection.objects.link(o); return o

def near(m, n=4): return tuple(tuple(round(x, n) + 0 for x in r) for r in m) if isinstance(m, Matrix) else tuple(round(x, n) + 0 for x in m)
def said(f, *a, **k):
    import io, contextlib
    out = io.StringIO()
    with contextlib.redirect_stdout(out): r = f(*a, **k)
    return r, out.getvalue()
"""


def on(more):
    return SETUP + more
