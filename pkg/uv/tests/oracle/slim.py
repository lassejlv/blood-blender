# SPDX-License-Identifier: GPL-3.0-or-later
"""`uv.unwrap(method="MINIMUM_STRETCH")` of charts of triangles, for pkg/uv/slim."""
import os
import random
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np

import fix

out = {}
names = []


def triangles(bm):
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    return bm


def start(bm):
    """A mesh of triangles that already has a UV map without flips."""
    ob = fix.add("m", triangles(bm))
    fix.edit(ob)
    bpy.ops.uv.unwrap(method="CONFORMAL")
    fix.done(ob)
    return ob


def pin(ob, verts, move):
    """Pin every corner of some vertices and move each by up to `move`."""
    me = ob.data
    layer = me.uv_layers.active
    layer.pin_ensure()
    corner_verts = fix.get(me.loops, "vertex_index", 1, np.int32)
    for v in verts:
        dx, dy = rng.uniform(-move, move), rng.uniform(-move, move)
        for c in np.nonzero(corner_verts == v)[0]:
            c = int(c)
            at = layer.uv[c].vector
            layer.uv[c].vector = (at[0] + dx, at[1] + dy)
            layer.data[c].pin_uv = True


def record(name, ob, iterations, weights=None, **options):
    """Unwrap copies of `ob`, one for each number of iterations."""
    me = ob.data
    names.append(name)
    out.update(fix.mesh(name, me))
    out[name + ".pins"] = [d.pin_uv for d in me.uv_layers.active.data]
    if weights is not None:
        out[name + ".weights"] = np.array(weights, np.float32)
        group = ob.vertex_groups.new(name="w")
        for v, w in enumerate(weights):
            group.add([v], w, "REPLACE")
        options.update(use_weights=True, weight_group="w")
    out[name + ".options"] = np.array([options.get("weight_factor", 0.0), options.get("no_flip", False)], np.float64)
    before = fix.uvs(me)
    for n in iterations:
        me.uv_layers.active.uv.foreach_set("vector", before)
        fix.edit(ob)
        bpy.ops.uv.unwrap(method="MINIMUM_STRETCH", iterations=n, **options)
        out[f"{name}.{n}"] = fix.uvs(fix.done(ob))


def live(name, ob, selected, move):
    """Drag some of the pins with Live Unwrap on: `uv_parametrizer_slim_live_*`."""
    me = ob.data
    names.append(name)
    out.update(fix.mesh(name, me))
    out[name + ".pins"] = [d.pin_uv for d in me.uv_layers.active.data]
    before = fix.uvs(me)
    fix.edit(ob)
    # Live Unwrap uses the method of the last unwrap.
    bpy.ops.uv.unwrap(method="MINIMUM_STRETCH", iterations=1)
    fix.done(ob).uv_layers.active.uv.foreach_set("vector", before)
    fix.edit(ob)
    with fix.uv_editor():
        bpy.ops.uv.select_all(action="DESELECT")
        bm = bmesh.from_edit_mesh(me)
        for f in bm.faces:
            for l in f.loops:
                l.uv_select_vert = l.vert.index in selected
        bmesh.update_edit_mesh(me)
        out[name + ".selected"] = [l.uv_select_vert for f in bm.faces for l in f.loops]
        bpy.context.space_data.uv_editor.use_live_unwrap = True
        bpy.ops.transform.translate(value=(move[0], move[1], 0.0))
        bpy.context.space_data.uv_editor.use_live_unwrap = False
    out[name + ".live"] = fix.uvs(fix.done(ob))


bpy.context.scene.tool_settings.use_uv_select_sync = False
rng = random.Random(3)
record("hills", start(fix.hills(n=10)), [0, 1, 10, 100])
record("holes", start(fix.hills(n=10, seed=5, holes=4)), [1, 10, 100])
record("sphere", start(fix.sphere(12, 8)), [1, 10, 100])
record("torus", start(fix.torus(16, 8)), [1, 10, 100])
record("cube", start(fix.seam_where(fix.cube(3), lambda e: e.calc_face_angle(0) > 0.1 and not (e.verts[0].co.z < -0.99 and e.verts[1].co.z < -0.99))), [1, 10, 100])

n = len(fix.hills(n=10).verts)
wave = [0.5 + 0.5 * np.sin(0.7 * v) for v in range(n)]
for factor in (0.5, 1.0, 5.0, -3.0):
    record(f"weights{factor}", start(fix.hills(n=10)), [1, 10, 100], wave, weight_factor=factor)
for count in (1, 2, 3, 6):
    for k in range(3):
        ob = start(fix.hills(n=10, seed=k))
        pin(ob, rng.sample(range(n), count), 0.06)
        record(f"pins{count}{'abc'[k]}", ob, [1, 10, 100])

for k in range(3):
    ob = start(fix.hills(n=8, seed=k))
    pins = rng.sample(range(len(ob.data.vertices)), 5)
    pin(ob, pins, 0.0)
    live(f"live{k}", ob, pins[: k + 1], (0.05, 0.03 * k))

# Pins in one spot leave no map to start from: the chart fails and Blender puts it at zero.
for count in (2, 4):
    ob = start(fix.hills(n=6))
    pins = rng.sample(range(len(ob.data.vertices)), count)
    pin(ob, pins, 0.0)
    corner_verts = fix.get(ob.data.loops, "vertex_index", 1, np.int32)
    for c in np.nonzero(np.isin(corner_verts, pins))[0]:
        ob.data.uv_layers.active.uv[int(c)].vector = (0.25, 0.5)
    record(f"fail{count}", ob, [10])

# Pins where the mirror image of the map would have them.
for no_flip in (False, True):
    ob = start(fix.hills(n=8, seed=4))
    rng = random.Random(8)
    for d in ob.data.uv_layers.active.uv:
        d.vector = (1.0 - d.vector[0], d.vector[1])
    pin(ob, rng.sample(range(len(ob.data.vertices)), 4), 0.03)
    record(f"mirror{int(no_flip)}", ob, [1, 10], no_flip=no_flip)

out["names"] = np.frombuffer(" ".join(names).encode(), np.uint8)
fix.write("slim", out)
print({k: np.abs(v).max() for k, v in out.items() if k.startswith("fail") and k.endswith(".10")})
