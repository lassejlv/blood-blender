# SPDX-License-Identifier: GPL-3.0-or-later
"""Random edits with Blender's bmesh module, and the mesh after each run of them.

    blender --background --factory-startup --python edits.py

Writes edits.json beside this file. Elements are named by their place in the iteration order at the
time of the edit, so a port that hands out elements in another order fails at the next step.
"""
import json
import math
import os
import random

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
SHAPES = os.path.join(HERE, "../../../tools/parity/fixtures")


def load(name):
    with open(os.path.join(SHAPES, name + ".json")) as f:
        d = json.load(f)
    p, e, off, cv = d["positions"], d["edges"], d["face_offsets"], d["corner_verts"]
    me = bpy.data.meshes.new(name)
    me.from_pydata([p[i:i + 3] for i in range(0, len(p), 3)], [e[i:i + 2] for i in range(0, len(e), 2)],
                   [cv[off[i]:off[i + 1]] for i in range(len(off) - 1)])
    rng = random.Random(name)
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", [round(rng.random(), 3) for _ in range(2 * len(me.loops))])
    a = me.attributes.new("heat", "FLOAT", "POINT")
    a.data.foreach_set("value", [round(rng.random(), 3) for _ in me.vertices])
    a = me.attributes.new("count", "INT", "EDGE")
    a.data.foreach_set("value", [rng.randrange(100) for _ in me.edges])
    a = me.attributes.new("mark", "BOOLEAN", "FACE")
    a.data.foreach_set("value", [rng.random() < 0.3 for _ in me.polygons])
    a = me.attributes.new("paint", "BYTE_COLOR", "CORNER")
    a.data.foreach_set("color_srgb", [rng.randrange(256) / 255 for _ in range(4 * len(me.loops))])
    a = me.attributes.new("material_index", "INT", "FACE")
    a.data.foreach_set("value", [rng.randrange(3) for _ in me.polygons])
    a = me.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
    a.data.foreach_set("value", [rng.random() < 0.2 for _ in me.edges])
    return me


def dump(me):
    def get(coll, prop, n, kind=float):
        out = [kind(0)] * (len(coll) * n)
        coll.foreach_get(prop, out)
        return out
    out = {
        "positions": get(me.vertices, "co", 3),
        "edges": get(me.edges, "vertices", 2, int),
        "face_offsets": get(me.polygons, "loop_start", 1, int) + [len(me.loops)],
        "corner_verts": get(me.loops, "vertex_index", 1, int),
        "corner_edges": get(me.loops, "edge_index", 1, int),
        "attributes": [],
    }
    for a in me.attributes:
        if a.name in ("position", ".edge_verts", ".corner_vert", ".corner_edge"):
            continue
        prop, n = {"FLOAT2": ("vector", 2), "FLOAT_VECTOR": ("vector", 3), "BYTE_COLOR": ("color_srgb", 4)}.get(a.data_type, ("value", 1))
        v = [0.0] * (len(a.data) * n)
        a.data.foreach_get(prop, v)
        if a.data_type == "BYTE_COLOR":
            v = [round(x * 255) for x in v]
        if a.data_type in ("BOOLEAN", "INT"):
            v = [int(x) for x in v]
        else:
            v = [short(x) for x in v]
        out["attributes"].append({"name": a.name, "type": a.data_type, "domain": a.domain, "data": v})
    out["positions"] = [short(x) for x in out["positions"]]
    return out


def short(x):
    """Nine digits name an f32 exactly."""
    return x if isinstance(x, int) else float("%.9g" % x)


def index(bm):
    for seq in (bm.verts, bm.edges, bm.faces):
        seq.index_update()
        seq.ensure_lookup_table()


def trace(bm):
    """A number that changes with the order of vertices, edges, faces and corners."""
    h = 7
    for e in bm.edges:
        h = (h * 31 + e.verts[0].index * 3 + e.verts[1].index) % 1000003
    for f in bm.faces:
        for l in f.loops:
            h = (h * 31 + l.vert.index * 3 + l.edge.index) % 1000003
    for v in bm.verts:
        for e in v.link_edges:
            h = (h * 31 + e.index) % 1000003
    return h


def step(bm, rng, ops):
    """One random edit. Returns what the port has to repeat, or None when it did not apply."""
    index(bm)
    op = rng.choice(ops)
    if op == "edge_split":
        e = rng.choice(bm.edges)
        side, fac = rng.randrange(2), round(rng.uniform(0.1, 0.9), 3)
        i = e.index
        bmesh.utils.edge_split(e, e.verts[side], fac)
        return [op, i, side, fac]
    if op == "face_split":
        f = rng.choice(bm.faces)
        n = len(f.verts)
        if n < 4:
            return None
        a = rng.randrange(n)
        b = (a + rng.randrange(2, n - 1)) % n
        if bm.edges.get((f.verts[a], f.verts[b])):
            return None
        i = f.index
        bmesh.utils.face_split(f, f.verts[a], f.verts[b])
        return [op, i, a, b]
    if op == "face_split_n":
        f = rng.choice(bm.faces)
        n = len(f.verts)
        if n < 4 or f.normal.length < 0.5:
            return None
        a = rng.randrange(n)
        b = (a + rng.randrange(2, n - 1)) % n
        c = f.calc_center_median()
        cos = [[round(x, 4) for x in f.verts[a].co.lerp(c, t).lerp(f.verts[b].co, t * 0.3)] for t in (0.4, 0.9)]
        i = f.index
        bmesh.utils.face_split(f, f.verts[a], f.verts[b], coords=[Vector(x) for x in cos])
        return [op, i, a, b] + cos[0] + cos[1]
    if op == "face_join":
        e = rng.choice(bm.edges)
        if len(e.link_faces) != 2:
            return None
        i, d = e.index, rng.randrange(2)
        fs = list(e.link_faces)
        if fs[0] is fs[1]:
            return None
        out = bmesh.utils.face_join(fs, bool(d))
        return [op, i, d, 0 if out is None else 1]
    if op == "vert_dissolve":
        v = rng.choice(bm.verts)
        i = v.index
        ok = bmesh.utils.vert_dissolve(v)
        return [op, i, int(ok)]
    if op == "vert_collapse_edge":
        v = rng.choice(bm.verts)
        if len(v.link_edges) != 2:
            return None
        i, k = v.index, rng.randrange(2)
        e = v.link_edges[k]
        try:
            bmesh.utils.vert_collapse_edge(v, e)
        except ValueError:
            pass
        return [op, i, k]
    if op == "vert_collapse_faces":
        v = rng.choice(bm.verts)
        if len(v.link_edges) != 2 or len(v.link_faces) == 0:
            return None
        i, k, fac, join = v.index, rng.randrange(2), round(rng.random(), 3), rng.randrange(2)
        e = v.link_edges[k]
        try:
            bmesh.utils.vert_collapse_faces(v, e, fac, bool(join))
        except ValueError:
            pass
        return [op, i, k, fac, join]
    if op == "edge_rotate":
        e = rng.choice(bm.edges)
        i, ccw = e.index, rng.randrange(2)
        out = bmesh.utils.edge_rotate(e, bool(ccw))
        return [op, i, ccw, 0 if out is None else 1]
    if op == "face_flip":
        f = rng.choice(bm.faces)
        i = f.index
        bmesh.utils.face_flip(f)
        return [op, i]
    if op == "loop_separate":
        f = rng.choice(bm.faces)
        i, k = f.index, rng.randrange(len(f.loops))
        bmesh.utils.loop_separate(f.loops[k])
        return [op, i, k]
    if op == "vert_separate":
        v = rng.choice(bm.verts)
        if len(v.link_edges) < 3:
            return None
        n = len(v.link_edges)
        ks = sorted(rng.sample(range(n), 2))
        i = v.index
        es = [v.link_edges[k] for k in ks]
        bmesh.utils.vert_separate(v, es)
        return [op, i] + ks
    if op == "vert_kill":
        v = rng.choice(bm.verts)
        i = v.index
        bm.verts.remove(v)
        return [op, i]
    if op == "edge_kill":
        e = rng.choice(bm.edges)
        i = e.index
        bm.edges.remove(e)
        return [op, i]
    if op == "face_kill":
        f = rng.choice(bm.faces)
        i = f.index
        bm.faces.remove(f)
        return [op, i]
    if op == "edge_new":
        a, b = rng.sample(range(len(bm.verts)), 2)
        if bm.edges.get((bm.verts[a], bm.verts[b])):
            return None
        bm.edges.new((bm.verts[a], bm.verts[b]))
        return [op, a, b]
    if op == "face_new":
        n = rng.randrange(3, 6)
        vs = rng.sample(range(len(bm.verts)), n)
        if bm.faces.get([bm.verts[i] for i in vs]):
            return None
        bm.faces.new([bm.verts[i] for i in vs])
        return [op] + vs
    if op in ("select", "hide"):
        kind = rng.randrange(3)
        seq = (bm.verts, bm.edges, bm.faces)[kind]
        i, on = rng.randrange(len(seq)), int(rng.random() < 0.7)
        getattr(seq[i], op + "_set")(bool(on))
        return [op, i, on, kind]
    if op == "select_mode":
        k = rng.randrange(1, 8)
        bm.select_mode = {m for b, m in ((1, "VERT"), (2, "EDGE"), (4, "FACE")) if k & b}
        return [op, k]
    if op == "flush":
        k = rng.randrange(3)
        if k == 2:
            bm.select_flush_mode()
        else:
            bm.select_flush(bool(k))
        return [op, k]
    if op == "delete":
        context = rng.choice(["VERTS", "EDGES", "FACES_ONLY", "EDGES_FACES", "FACES", "FACES_KEEP_BOUNDARY", "TAGGED_ONLY"])
        geom = [x for x in ([v for v in bm.verts] if context in ("VERTS", "TAGGED_ONLY") else []) +
                ([e for e in bm.edges] if context in ("EDGES", "EDGES_FACES", "TAGGED_ONLY") else []) +
                ([f for f in bm.faces] if context.startswith("FACES") or context == "TAGGED_ONLY" else []) if rng.random() < 0.1]
        kinds = [{"BMVert": 0, "BMEdge": 1, "BMFace": 2}[type(x).__name__] for x in geom]
        at = [x.index for x in geom]
        bmesh.ops.delete(bm, geom=geom, context=context)
        return [op, ["VERTS", "EDGES", "FACES_ONLY", "EDGES_FACES", "FACES", "FACES_KEEP_BOUNDARY", "TAGGED_ONLY"].index(context)] + [y for x in zip(kinds, at) for y in x]
    raise ValueError(op)


LOCAL = ["edge_split", "face_split", "face_split", "face_split_n", "face_join", "vert_dissolve", "edge_rotate", "face_flip"]
ALL = LOCAL + ["vert_collapse_edge", "vert_collapse_faces", "loop_separate", "vert_separate", "vert_kill", "edge_kill", "face_kill", "edge_new", "face_new"]
MARKS = ["select"] * 6 + ["hide", "hide", "select_mode", "flush", "flush", "delete", "edge_split", "face_split", "face_join", "vert_dissolve"]
SEEDS = int(os.environ.get("SEEDS", "1"))


def main():
    cases = []
    for shape in os.environ.get("SHAPES", "").split() or ("cube", "grid", "cylinder", "three_fins", "loose_parts", "concave"):
        for seed, (ops, count) in enumerate([(LOCAL, 6), (ALL, 12), (ALL, 30), (MARKS, 30)] * SEEDS):
            rng = random.Random("%s %d" % (shape, seed))
            me = load(shape)
            start = dump(me)
            bm = bmesh.new()
            bm.from_mesh(me)
            bm.normal_update()
            steps, counts = [], []
            for _ in range(count * 3):
                if len(steps) == count or not bm.faces or len(bm.verts) < 8 or len(bm.edges) < 2:
                    break
                bm.normal_update()
                s = step(bm, rng, ops)
                if s:
                    steps.append(s)
                    index(bm)
                    counts.append([len(bm.verts), len(bm.edges), len(bm.faces), trace(bm)])
            bm.normal_update()
            normals = [short(x) for v in bm.verts for x in v.normal] + [short(x) for f in bm.faces for x in f.normal]
            bm.to_mesh(me)
            bm.free()
            cases.append({"name": "%s %d" % (shape, seed), "start": start, "steps": steps, "counts": counts, "end": dump(me), "normals": normals})
    with open(os.environ.get("OUT", os.path.join(HERE, "edits.json")), "w") as f:
        f.write("[\n" + ",\n".join(json.dumps(c, separators=(",", ":")) for c in cases) + "\n]\n")
    print("wrote", len(cases), "cases")


main()
