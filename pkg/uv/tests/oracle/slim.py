# SPDX-License-Identifier: GPL-3.0-or-later
"""`uv.unwrap(method="MINIMUM_STRETCH")`: iterations, holes, closed meshes, weights, pins, mirrored
pins, charts that fail, and dragging pins with Live Unwrap on."""
import os
import random
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np

import fix

out = {}
cases = []


def unwrap(ob, **options):
    """Blender remembers the options of the last call, so all of them are given."""
    how = {"iterations": 10, "no_flip": False, "use_weights": False, "weight_group": "", "weight_factor": 1.0} | options
    fix.edit(ob)
    bpy.ops.uv.unwrap(method="MINIMUM_STRETCH", **how)
    return fix.uvs(fix.done(ob))


def start(mesh, make):
    """The object of a mesh with a conformal UV map. The meshes of fix.MESHES are in unwrap.fix; the
    others go into this file, once."""
    ob = fix.add(mesh, make())
    fix.edit(ob)
    bpy.ops.uv.unwrap(method="CONFORMAL")
    me = fix.done(ob)
    if mesh + ".positions" not in out and make is not fix.MESHES.get(mesh):
        out.update(fix.mesh(mesh, me))
    return ob


def shift(ob, verts, move):
    """Pin every corner of some vertices, each moved by up to `move`."""
    layer = ob.data.uv_layers.active
    corner_verts = fix.get(ob.data.loops, "vertex_index", 1, np.int32)
    pins = np.isin(corner_verts, verts)
    flat = fix.uvs(ob.data).reshape(-1, 2)
    for v in verts:
        flat[corner_verts == v] += np.array([rng.uniform(-move, move), rng.uniform(-move, move)], np.float32)
    layer.uv.foreach_set("vector", flat.ravel())
    pin(ob, pins)
    return pins


def pin(ob, pins):
    ob.data.attributes.new(".pn." + ob.data.uv_layers.active.name, "BOOLEAN", "CORNER").data.foreach_set("value", pins)


def record(case, mesh, ob, iterations, pins=None, weights=None, **options):
    """Unwrap `ob` from the same UVs for each number of iterations."""
    me = ob.data
    cases.append(f"{case}:{mesh}")
    before = fix.uvs(me)
    if pins is not None:
        out[case + ".uvs"] = before
        out[case + ".pins"] = pins
    if weights is not None:
        group = ob.vertex_groups.new(name="w")
        for v, w in enumerate(weights):
            group.add([v], w, "REPLACE")
        options.update(use_weights=True, weight_group="w")
    out[case + ".options"] = np.array([options.get("weight_factor", 0.0), options.get("no_flip", False)], np.float32)
    for n in iterations:
        me.uv_layers.active.uv.foreach_set("vector", before)
        out[f"{case}.{n}"] = unwrap(ob, iterations=n, **options)


def live(case, mesh, ob, pins, dragged, move):
    """Drag some of the pins with Live Unwrap on: `uv_parametrizer_slim_live_*`."""
    me = ob.data
    before = fix.uvs(me)
    out[case + ".uvs"] = before
    out[case + ".pins"] = pins
    out[case + ".dragged"] = dragged
    # Live Unwrap uses the method of the last unwrap.
    unwrap(ob, iterations=1)
    me.uv_layers.active.uv.foreach_set("vector", before)
    fix.edit(ob)
    with fix.uv_editor():
        bpy.ops.uv.select_all(action="DESELECT")
    fix.done(ob).attributes[".uv_select_vert"].data.foreach_set("value", dragged)
    bpy.ops.object.mode_set(mode="EDIT")
    with fix.uv_editor():
        editor = bpy.context.space_data.uv_editor
        editor.use_live_unwrap = True
        bpy.ops.transform.translate(value=(move[0], move[1], 0.0))
        editor.use_live_unwrap = False
    after = fix.uvs(fix.done(ob))
    assert np.abs(after - before).max() > 0.01
    out[case + ".live"] = after


bpy.context.scene.tool_settings.use_uv_select_sync = False
rng = random.Random(3)
sheet = lambda: fix.hills(n=9)
count = len(sheet().verts)

record("hills", "sheet", start("sheet", sheet), [0, 1, 10, 100])
# Blender does not make this mesh the same way every time, so it is not taken from unwrap.fix.
record("ball", "ball", start("ball", lambda: fix.sphere(12, 6)), [1, 10, 100])
for name in ("holes", "torus", "cube_cut", "cylinder", "star", "monkey", "cube"):
    record(name, name, start(name, fix.MESHES[name]), [1, 10, 100] if name in ("holes", "torus") else [10])

wave = [0.5 + 0.5 * np.sin(0.7 * v) for v in range(count)]
out["weights"] = np.array(wave, np.float32)
for factor in (0.5, 1.0, 5.0, -3.0):
    record(f"weights{factor}", "sheet", start("sheet", sheet), [1, 10, 100], weights=wave, weight_factor=factor)

for n in (1, 2, 3, 6):
    for k in "abcd":
        ob = start("sheet", sheet)
        record(f"pins{n}{k}", "sheet", ob, [10] if k > "a" else [1, 10, 100], shift(ob, rng.sample(range(count), n), 0.06))

# Pins where the mirror image of the map would have them.
for no_flip in (False, True):
    ob = start("sheet", sheet)
    flat = fix.uvs(ob.data).reshape(-1, 2)
    flat[:, 0] = 1 - flat[:, 0]
    ob.data.uv_layers.active.uv.foreach_set("vector", flat.ravel())
    rng = random.Random(8)
    record(f"mirror{int(no_flip)}", "sheet", ob, [1, 10], shift(ob, rng.sample(range(count), 4), 0.03), no_flip=no_flip)

# With pins, the last bits decide whether Blender's line search goes on or stops. This is what it
# makes of one case when the mesh is scaled by less than a millionth in between.
for k in range(8):
    ob = start("sheet", sheet)
    for v in ob.data.vertices:
        v.co = v.co * (1 + k * 7e-8)
    ob.data.uv_layers.active.uv.foreach_set("vector", out["mirror0.uvs"])
    pin(ob, out["mirror0.pins"])
    out[f"mirror0.again{k}"] = unwrap(ob)

# Pins in one spot leave no map to start from: the chart fails and Blender puts it at zero.
for n in (2, 4):
    ob = start("sheet", sheet)
    pins = np.isin(fix.get(ob.data.loops, "vertex_index", 1, np.int32), rng.sample(range(count), n))
    flat = fix.uvs(ob.data).reshape(-1, 2)
    flat[pins] = (0.25, 0.5)
    ob.data.uv_layers.active.uv.foreach_set("vector", flat.ravel())
    pin(ob, pins)
    record(f"fail{n}", "sheet", ob, [10], pins)
    assert (out[f"fail{n}.10"].reshape(-1, 2)[~pins] == 0).all()

for k in range(3):
    ob = start("sheet", sheet)
    verts = rng.sample(range(count), 5)
    pins = shift(ob, verts, 0.0)
    dragged = np.isin(fix.get(ob.data.loops, "vertex_index", 1, np.int32), verts[: k + 1])
    live(f"live{k}", "sheet", ob, pins, dragged, (0.05, 0.03 * k))

out["cases"] = np.frombuffer(" ".join(cases).encode(), np.uint8)
fix.write("slim", out)
