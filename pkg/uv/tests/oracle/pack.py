# SPDX-License-Identifier: GPL-3.0-or-later
"""UV maps before and after `uv.pack_islands`, with every option at least once.

`pack.fix` holds sets of islands and what became of them. Each case is a row of `cases`: the set,
rotate method, scale, merge, margin method, pin method, shape method, target. The numbers are those of
the enums in GEO_uv_pack.hh; pin method 0 is `pin=False`. `CASES=name` runs one group only."""
import contextlib
import ctypes
import math
import os
import random
import sys
import time

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np

import fix

# Some library that Blender 5.3.1 loads on Linux makes the processor flush subnormal floats to zero.
# Then `edge_length_squared < 1e-40f` in uv_pack.cc never holds, islands with corners in one place
# divide zero by zero, and the packer does not see them. Take the default back (FE_DFL_ENV), so
# that the numbers are those of the code as it is written.
ctypes.CDLL("libm.so.6").fesetenv(ctypes.c_void_p(-1))

ROTATE = ["NONE", "AXIS_ALIGNED", "AXIS_ALIGNED_X", "AXIS_ALIGNED_Y", "CARDINAL", "ANY"]
MARGIN = ["SCALED", "ADD", "FRACTION"]
PIN = ["NONE", "IGNORE", "ROTATION", "ROTATION_SCALE", "SCALE", "LOCKED"]
SHAPE = ["AABB", "CONVEX", "CONCAVE"]
TARGET = ["SQUARE", "CLOSEST_UDIM", "ACTIVE_UDIM", "ORIGINAL_AABB", "CUSTOM_REGION"]

rng = random.Random(21)


def ngon(n, rough=0.0, stretch=1.0):
    """A round polygon; `rough` makes it concave, `stretch` long and thin."""
    ring = []
    for i in range(n):
        a = 2 * math.pi * (i + rng.uniform(0, 0.5)) / n
        r = 1 - rng.uniform(0, rough)
        ring.append((r * math.cos(a) * stretch, r * math.sin(a) / stretch))
    return [ring]


def comb(teeth):
    """A concave face with long teeth."""
    top = []
    for i in range(teeth):
        top += [(i, 0.2), (i, 1.0), (i + 0.5, 1.0), (i + 0.5, 0.2)]
    return [[(0, 0), (teeth - 0.5, 0)] + top[::-1]]


def frame(inner=0.7):
    """Four quads around a hole that other islands fit in."""
    a = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    b = [(x * inner, y * inner) for x, y in a]
    return [[a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]] for i in range(4)]


def quad(w=1.0, h=1.0):
    return [[(0, 0), (w, 0), (w, h), (0, h)]]


def put(shape, size, angle, x, y):
    c, s = math.cos(angle) * size, math.sin(angle) * size
    return [[(c * u - s * v + x, s * u + c * v + y) for u, v in face] for face in shape]


def scatter(shapes, sizes, turn=True):
    return [put(s, k, rng.uniform(0, 7) if turn else 0.0, 3 * (i % 20), 3 * (i // 20)) for i, (s, k) in enumerate(zip(shapes, sizes))]


def mixed():
    shapes = [ngon(rng.randint(3, 9), rng.choice([0, 0.3, 0.7]), rng.choice([1, 1, 2, 4])) for _ in range(16)]
    shapes += [comb(3), comb(5), frame(), frame(0.85), quad(1, 0.02), quad(2, 0.1)]
    return scatter(shapes, [10 ** rng.uniform(-1.2, 0) for _ in shapes])


def layout(name, islands):
    """A flat mesh with one face for each polygon, and its positions for UVs."""
    bm = bmesh.new()
    layer = bm.loops.layers.uv.new("UVMap")
    for i, island in enumerate(islands):
        verts = {}
        for face in island:
            keys = [tuple(round(c, 9) for c in p) for p in face]
            for k in keys:
                if k not in verts:
                    verts[k] = bm.verts.new((0, 0, 0))
            # A flat face has corners in one place, which need vertices of their own.
            own = len(set(keys)) < len(keys)
            f = bm.faces.new([bm.verts.new((0, 0, 0)) if own else verts[k] for k in keys])
            for l, k in zip(f.loops, keys):
                l[layer].uv = k
    return fix.add(name, bm)


def projected(name):
    ob = fix.add(name, fix.MESHES[name]())
    fix.edit(ob)
    with fix.uv_editor():
        bpy.ops.uv.smart_project(island_margin=0.0)
    fix.done(ob)
    return ob


SETS = {
    "mixed": lambda: layout("mixed", mixed()),
    "few": lambda: layout("few", scatter([ngon(8, 0.5), ngon(5, 0.2), comb(4)], [1, 0.9, 0.3])),
    "one": lambda: layout("one", scatter([ngon(7, 0.4, 1.5)], [0.3])),
    "squares11": lambda: layout("squares11", scatter([quad()] * 11, [0.1] * 11)),
    "squares18": lambda: layout("squares18", scatter([quad()] * 18, [0.1] * 18)),
    "squares19": lambda: layout("squares19", scatter([quad()] * 19, [0.1] * 19)),
    "squares26": lambda: layout("squares26", scatter([quad()] * 26, [0.1] * 26)),
    "squares37": lambda: layout("squares37", scatter([quad()] * 37, [0.1] * 37)),
    "thin": lambda: layout("thin", scatter([quad(1, rng.choice([0.0, 1e-4, 0.005, 0.03])) for _ in range(12)] + [ngon(3, 0, 8) for _ in range(12)],
                                          [rng.uniform(0.2, 1) for _ in range(24)])),
    "overlap": lambda: layout("overlap", [put(ngon(rng.randint(3, 6), 0.3), 0.25, rng.uniform(0, 7), rng.uniform(0, 3), rng.uniform(0, 3)) for _ in range(30)]),
    "monkey": lambda: projected("monkey"),
    "star": lambda: projected("star"),
    "cylinder": lambda: projected("cylinder"),
    "small200": lambda: layout("small200", scatter([ngon(rng.randint(3, 6), 0.4) for _ in range(200)], [rng.uniform(0.02, 0.05) for _ in range(200)])),
    "sizes130": lambda: layout("sizes130", scatter([ngon(rng.randint(3, 6), 0.4, rng.choice([1, 2])) for _ in range(130)], [10 ** rng.uniform(-3, 0) for _ in range(130)])),
    "boxes1200": lambda: layout("boxes1200", scatter([quad(rng.uniform(0.2, 1), rng.uniform(0.2, 1)) for _ in range(1200)], [0.1] * 1200, turn=False)),
}


def case(name, rotate="ANY", scale=True, merge=False, margin_method="SCALED", margin=0.001, pin="NONE", shape="CONCAVE", target="SQUARE", aspect=1):
    return dict(name=name, rotate=rotate, scale=scale, merge=merge, margin_method=margin_method, margin=margin,
                pin=pin, shape=shape, target=target, aspect=aspect)


GROUPS = {
    "options": [case("mixed", rotate=r, shape=s) for r in ROTATE for s in SHAPE]
    + [case("mixed", margin_method=m, margin=0.01, shape=s) for m in MARGIN for s in SHAPE]
    + [case("mixed", pin=p, shape=s, rotate=r) for p in PIN[2:] for s in SHAPE for r in ("ANY", "NONE")]
    + [case("mixed", pin=p, margin_method="FRACTION", margin=0.01) for p in PIN[2:]]
    + [case("mixed", scale=False, shape=s) for s in SHAPE]
    + [case("mixed", scale=False, rotate="CARDINAL", margin_method="ADD", margin=0.02)]
    + [case("mixed", target=t, margin=0.01) for t in TARGET[1:]]
    + [case("mixed", target=t, margin=0.01, rotate="NONE", shape="AABB") for t in TARGET[3:]]
    + [case("mixed", aspect=2, rotate=r, shape=s) for r in ("ANY", "CARDINAL", "NONE") for s in ("AABB", "CONCAVE")]
    + [case("mixed", margin=0.0), case("mixed", margin=0.0, margin_method="FRACTION"), case("mixed", margin=0.05)],
    "sets": [case(n, shape=s, rotate=r) for n in ("few", "one", "thin", "monkey", "star", "cylinder") for s in SHAPE for r in ("ANY", "CARDINAL", "NONE")]
    + [case(n, shape=s) for n in ("squares11", "squares18", "squares19", "squares26", "squares37") for s in ("AABB", "CONCAVE")]
    + [case("overlap", merge=True, shape=s, rotate=r) for s in SHAPE for r in ("ANY", "NONE")]
    + [case("overlap", merge=True, pin="LOCKED"), case("overlap", merge=True, pin="SCALE"), case("overlap")]
    + [case(n, margin_method="FRACTION", margin=0.02) for n in ("few", "one", "thin", "monkey", "star")],
    "many": [case("small200", shape=s, rotate=r) for s in SHAPE for r in ("ANY", "NONE")]
    + [case("small200", margin_method="FRACTION", margin=0.003)]
    + [case("sizes130", shape=s) for s in SHAPE] + [case("sizes130", margin_method="FRACTION", margin=0.003)],
    "boxes": [case("boxes1200", shape="AABB"), case("boxes1200", shape="AABB", rotate="NONE")],
}

ts = bpy.context.scene.tool_settings
ts.use_uv_select_sync = False
image = bpy.data.images.new("wide", 64, 32)


def material(ob, aspect):
    """Give the faces an image that is `aspect` times as wide as it is high."""
    ob.data.materials.clear()
    if aspect == 1:
        return
    mat = bpy.data.materials.new("wide")
    mat.use_nodes = True
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = image
    mat.node_tree.nodes.active = node
    ob.data.materials.append(mat)


def run(ob, before, pins, c):
    material(ob, c["aspect"])
    fix.edit(ob)
    with contextlib.nullcontext() if c["target"] == "SQUARE" else fix.uv_editor():
        if c["target"] != "SQUARE":
            space = bpy.context.space_data
            space.image = None
            space.uv_editor.tile_grid_shape = (3, 2)
            space.cursor_location = (2.4, 1.3)
        bm = bmesh.from_edit_mesh(ob.data)
        layer = bm.loops.layers.uv.active
        for l, p, k in zip((l for f in bm.faces for l in f.loops), before.reshape(-1, 2), pins):
            l[layer].uv = p
            l[layer].pin_uv = bool(k)
        bmesh.update_edit_mesh(ob.data)
        start = time.perf_counter()
        bpy.ops.uv.pack_islands(
            udim_source="CLOSEST_UDIM" if c["target"] == "SQUARE" else c["target"],
            rotate=c["rotate"] != "NONE", **({"rotate_method": c["rotate"]} if c["rotate"] != "NONE" else {}),
            scale=c["scale"], merge_overlap=c["merge"], margin_method=c["margin_method"], margin=c["margin"],
            pin=c["pin"] != "NONE", **({"pin_method": c["pin"]} if c["pin"] != "NONE" else {}), shape_method=c["shape"])
        took = time.perf_counter() - start
    return fix.uvs(fix.done(ob)), took


for group, cases in GROUPS.items():
    if os.environ.get("CASES", group) != group:
        continue
    out, rows, margins, times, sets = {}, [], [], [], []
    names = list(dict.fromkeys(c["name"] for c in cases))
    for i, name in enumerate(names):
        ob = SETS[name]()
        out.update(fix.mesh(name, ob.data))
        before = out[name + ".uvs"].copy()
        # Pins on one corner of every fourth face.
        pins = np.zeros(len(ob.data.loops), np.uint8)
        for k, start in enumerate(out[name + ".face_offsets"][:-1]):
            if k % 4 == 1:
                pins[start] = 1
        out[name + ".pins"] = pins
        for k, c in enumerate(cases):
            if c["name"] != name:
                continue
            after, took = run(ob, before, pins, c)
            out["after%d" % k] = after
            times.append((k, took))
        sets.append(name)
    for c in cases:
        rows += [names.index(c["name"]), ROTATE.index(c["rotate"]), int(c["scale"]), int(c["merge"]), MARGIN.index(c["margin_method"]),
                 PIN.index(c["pin"]), SHAPE.index(c["shape"]), TARGET.index(c["target"]), c["aspect"]]
        margins.append(c["margin"])
    out["cases"] = np.array(rows, np.int32)
    out["margins"] = np.array(margins, np.float32)
    out["seconds"] = np.array([t for _, t in sorted(times)], np.float32)
    fix.write("pack_" + group, out)
    for (k, t) in sorted(times):
        print("time", group, k, "%.4f" % t, cases[k])
