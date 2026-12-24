# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes the meshes and cases of the parity checks: ~/blender/blender -b --factory-startup -P make.py

patch.json    a wavy grid with a hole, n-gons, seams, sharp edges, materials, a cut UV map, wire and
              loose parts
walls.json    sheets that meet along edges with three and four faces, some of them turned over
*.jsonl       random cases, the same on every run
"""
import json
import math
import os
import random

import bmesh
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
SHARED = os.path.join(HERE, "../../../tools/parity/fixtures")


def save(name, lines):
    with open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n") as f:
        for x in lines:
            json.dump(x, f, separators=(",", ":"))
            f.write("\n")


def write(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    save(name + ".json", [{
        "positions": [round(x, 5) for v in me.vertices for x in v.co], "edges": [i for e in me.edges for i in e.vertices],
        "face_offsets": [p.loop_start for p in me.polygons] + [len(me.loops)],
        "corner_verts": [c.vertex_index for c in me.loops], "corner_edges": [c.edge_index for c in me.loops],
        "attributes": {
            "uv_seam": {"domain": "edge", "size": 1, "type": "BOOLEAN", "data": [int(e.use_seam) for e in me.edges]},
            "sharp_edge": {"domain": "edge", "size": 1, "type": "BOOLEAN", "data": [int(e.use_edge_sharp) for e in me.edges]},
            "material_index": {"domain": "face", "size": 1, "type": "INT", "data": [p.material_index for p in me.polygons]},
            "UVMap": {"domain": "corner", "size": 2, "type": "FLOAT2", "data": [round(x, 5) for u in me.uv_layers[0].uv for x in u.vector]},
        },
    }])


def patch(rng):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=11, y_segments=9, size=2)
    for v in bm.verts:
        v.co.z = 0.3 * math.sin(2 * v.co.x) * math.cos(3 * v.co.y)

    def faces(places):
        bm.faces.ensure_lookup_table()
        return [bm.faces[i] for i in places]

    bmesh.ops.delete(bm, geom=faces((37, 38, 48, 49)), context="FACES")
    groups = [faces(g) for g in ((5, 6), (20, 21, 22), (60, 61, 72), (81, 82, 83))]
    thirds = faces((30, 31, 55))
    for g in groups:
        bmesh.ops.dissolve_faces(bm, faces=g)
    bmesh.ops.triangulate(bm, faces=thirds)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        f.material_index = 0 if rng.random() < 0.7 else rng.randint(1, 2)
        for l in f.loops:
            l[uv].uv = l.vert.co.x + (5 if f.calc_center_median().y > 0.7 else 0), l.vert.co.y
    for e in bm.edges:
        e.seam = rng.random() < 0.1
        e.smooth = rng.random() > 0.1
    chain = [min(bm.verts, key=lambda v: v.co.x + v.co.y)]
    for i in range(5):
        chain.append(bm.verts.new((-2.2 - 0.2 * i, -2.2, 0)))
        bm.edges.new(chain[-2:])
    bm.edges.new((chain[3], bm.verts.new((-3, -3, 0))))
    for y in (0, 1):
        bm.verts.new((4, y, 0))
    for y in (0, 2):
        bm.faces.new([bm.verts.new((3 + a, y + b, a * b)) for a, b in ((0, 0), (0.5, 0), (0.5, 0.5), (0, 0.5))])
    return bm


def walls(rng):
    bm = bmesh.new()
    n = 5

    def sheet(at):
        return [[bm.verts.new(at(i, k)) for k in range(4)] for i in range(n)]

    spine = sheet(lambda i, k: (i, 0, k))
    for a in range(4):
        x, y = math.cos(a * math.tau / 4 + 0.2), 0.3 * math.sin(a * math.tau / 4 + 0.2)
        rows = [spine] + [sheet(lambda i, k: (i, s * x, k + s * y)) for s in (1, 2)]
        for near, far in zip(rows, rows[1:]):
            for i in range(n - 1 if a < 3 else 2):
                for k in range(3):
                    f = bm.faces.new((near[i][k], near[i + 1][k], far[i + 1][k], far[i][k]))
                    if rng.random() < 0.3:
                        f.normal_flip()
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for l in f.loops:
            l[uv].uv = l.vert.co.x, l.vert.co.z
    return bm


def shape(name):
    path = os.path.join(HERE, "..", name) if name.startswith("./") else os.path.join(SHARED, name[8:] + ".json")
    with open(path, encoding="utf-8") as f:
        m = json.load(f)
    return {"verts": len(m["positions"]) // 3, "edges": len(m["edges"]) // 2, "faces": len(m["face_offsets"]) - 1}


def some(rng, count, most=6):
    """A few elements, or about a third of all."""
    n = rng.randint(1, min(most, count)) if rng.random() < 0.6 else count // 3
    return sorted(rng.sample(range(count), n))


def start(rng, meshes, modes):
    mesh, keys = rng.choice(meshes), rng.choice(modes)
    size = shape(mesh)
    case = {"mesh": mesh, "select": {k: some(rng, size[k]) if k == keys[0] else [] for k in keys}}
    if rng.random() < 0.3:
        # Hiding a vertex or an edge would have to hide the faces on it as well.
        case["hide"] = {"faces": some(rng, size["faces"])}
    return case, size


V, E, F = ("verts",), ("edges",), ("faces",)
MODES = [V, E, F, ("verts", "edges"), ("edges", "faces"), ("verts", "edges", "faces")]
PATCH, WALLS = "./fixtures/patch.json", "./fixtures/walls.json"
ALL = [PATCH, PATCH, WALLS, "fixture:suzanne", "fixture:cylinder", "fixture:loose_parts", "fixture:torus"]

LOOP = ("SEAM", "SHARP", "NGONS", "INNER_CORNERS", "OUTER_CORNERS")
RING = ("SEAM", "SHARP", "MATERIAL", "NGONS")
FACE = ("SEAM", "SHARP", "MATERIAL")
LINKED = ("NORMAL", "MATERIAL", "SEAM", "SHARP", "UV")


def flags(rng, names):
    return [n for n in names if rng.random() < 0.35]


def pick(name, names):
    def props(rng, case, size):
        on = case["select"].get("edges")
        out = {"object_index": 0, "edge_index": rng.choice(on) if on and rng.random() < 0.4 else rng.randrange(size["edges"])}
        for key, items in ((name, names), ("delimit_face_loop", FACE)):
            if rng.random() < 0.7:
                out[key] = flags(rng, items)
        how = rng.choice(("extend", "deselect", "toggle", None, None))
        if how:
            out[how] = True
        if rng.random() < 0.4:
            out["vert_index" if rng.random() < 0.5 else "face_index"] = rng.randrange(min(size["verts"], size["faces"]))
        case["times"] = rng.randint(1, 3)
        return out
    return props


def multi(name, names):
    return lambda rng, case, size: {name: flags(rng, names)} if rng.random() < 0.7 else {}


def linked_pick(rng, case, size):
    key = next(iter(case["select"]))
    first = {"verts": 0, "edges": size["verts"], "faces": size["verts"] + size["edges"]}[key]
    return {"delimit": flags(rng, LINKED), "object_index": 0, "index": first + rng.randrange(size[key]), "deselect": rng.random() < 0.4}


def boundary(rng, case, size):
    case["select"]["edges"] = sorted(rng.sample(range(size["edges"]), size["edges"] // 3))
    return {"extend": rng.random() < 0.5, **multi("delimit_edge_loop", LOOP)(rng, case, size)}


def make(name, seed, count, meshes, modes, props):
    rng = random.Random(seed)
    cases = []
    for _ in range(count):
        case, size = start(rng, meshes, modes)
        case["props"] = props(rng, case, size)
        # What is hidden is never selected, so it cannot be in the history either.
        for key, i in case.get("history", ()):
            if key == "faces" and i in case.get("hide", {}).get("faces", ()):
                case["hide"]["faces"].remove(i)
        cases.append(case)
    save(name + ".jsonl", cases)


write("patch", patch(random.Random(1)))
write("walls", walls(random.Random(2)))
make("select_all", 3, 24, ALL, MODES, lambda rng, *_: {"action": rng.choice(("TOGGLE", "SELECT", "DESELECT", "INVERT"))})
make("step", 4, 60, ALL, MODES, lambda rng, *_: {"use_face_step": rng.random() < 0.5})
make("linked", 5, 80, ALL, MODES, lambda rng, *_: {"delimit": flags(rng, LINKED)})
make("linked_pick", 6, 60, ALL, [V, E, F], linked_pick)
make("loop", 7, 120, ALL, MODES, pick("delimit_edge_loop", LOOP))
make("ring", 8, 120, ALL, MODES, pick("delimit_edge_ring", RING))
make("loop_multi", 9, 60, ALL, [E, ("edges", "faces")], multi("delimit_edge_loop", LOOP))
make("ring_multi", 10, 60, ALL, [E, ("edges", "faces")], multi("delimit_edge_ring", RING))
make("boundary_multi", 11, 40, [PATCH, WALLS], [E], boundary)


# --- by what an element is like ---------------------------------------------------------------------


def turn(rng):
    q = [rng.gauss(0, 1) for _ in range(4)]
    n = math.sqrt(sum(x * x for x in q))
    return [round(x / n, 6) for x in q]


def place(rng):
    """A matrix with a turn, a scale and a shift, row by row."""
    from mathutils import Matrix, Quaternion
    m = Matrix.LocRotScale([rng.uniform(-2, 2) for _ in range(3)], Quaternion(turn(rng)), [rng.uniform(0.4, 2) for _ in range(3)])
    return [round(x, 5) for row in m for x in row]


def last(rng, case, size, key, count=1):
    """Puts a few selected elements in the history."""
    on = case["select"][key]
    case["history"] = [[key, i] for i in rng.sample(on, min(count, len(on)))]


def hidden(rng, case, size):
    case["hide"] = {"faces": some(rng, size["faces"], 20)}
    return {"select": rng.random() < 0.6}


def mode(rng, case, size):
    if rng.random() < 0.5:
        last(rng, case, size, next(iter(case["select"])), 2)
    others = [k for k in ("VERT", "EDGE", "FACE")]
    now = {"verts": "VERT", "edges": "EDGE", "faces": "FACE"}
    alone = now[next(iter(case["select"]))] if len(case["select"]) == 1 else None
    action = rng.choice(("ENABLE", "TOGGLE", "TOGGLE", "DISABLE")) if not alone else rng.choice(("ENABLE", "TOGGLE"))
    have = [now[k] for k in case["select"]]
    choices = [k for k in others if (k in have) == (action == "DISABLE")] if action != "TOGGLE" else [k for k in others if k != alone]
    if not choices:
        action, choices = "TOGGLE", others
    return {"type": rng.choice(choices), "action": action, "use_extend": rng.random() < 0.4, "use_expand": rng.random() < 0.5}


def sides(rng, *_):
    return {"number": rng.randint(3, 8), "type": rng.choice(("LESS", "EQUAL", "GREATER", "NOTEQUAL")), "extend": rng.random() < 0.5}


def poles(rng, *_):
    return {"pole_count": rng.randint(0, 6), "type": rng.choice(("LESS", "EQUAL", "GREATER", "NOTEQUAL")), "extend": rng.random() < 0.5,
            "exclude_nonmanifold": rng.random() < 0.5}


def manifold(rng, *_):
    return {k: rng.random() < 0.5 for k in ("extend", "use_wire", "use_boundary", "use_multi_face", "use_non_contiguous", "use_verts")}


def chance(rng, case, size):
    if rng.random() < 0.3:
        case["others"] = [{"mesh": "fixture:cube", "select": {}}, {"mesh": "fixture:torus", "select": {}}]
    return {"ratio": round(rng.random(), 3), "seed": rng.randint(0, 1000), "action": rng.choice(("SELECT", "DESELECT"))}


def ungrouped(rng, case, size):
    case["groups"] = {n: [[i, round(rng.random(), 3)] for i in some(rng, size["verts"], 20)] for n in ("a", "b")}
    return {"extend": rng.random() < 0.5}


def axis(rng, case, size):
    last(rng, case, size, "verts")
    if rng.random() < 0.8:
        case["matrix"] = place(rng)
    if rng.random() < 0.3:
        case["others"] = [{"mesh": "fixture:torus", "select": {}, "matrix": place(rng)}]
    case["view"], case["cursor"] = turn(rng), turn(rng)
    return {"orientation": rng.choice(("GLOBAL", "LOCAL", "NORMAL", "GIMBAL", "VIEW", "CURSOR", "PARENT")), "sign": rng.choice(("POS", "NEG", "ALIGN")),
            "axis": rng.choice("XYZ"), "threshold": rng.choice((0.0001, 0.05, 0.3))}


def mirror(rng, *_):
    return {"axis": rng.sample("XYZ", rng.randint(1, 2)), "extend": rng.random() < 0.5}


def checker(rng, case, size):
    key = next(iter(case["select"]))
    if rng.random() < 0.7:
        case["select"][key] = list(range(size[key])) if rng.random() < 0.5 else sorted(rng.sample(range(size[key]), size[key] * 2 // 3))
    if rng.random() < 0.7 or key == "faces":
        last(rng, case, size, key)
    return {"skip": rng.randint(1, 3), "nth": rng.randint(1, 3), "offset": rng.randint(-4, 4)}


def ring_checker(rng, case, size):
    """The rim of a cylinder and the rows of a torus: closed chains, which are counted one way round."""
    case["mesh"] = "fixture:" + rng.choice(("cylinder", "torus"))
    size = shape(case["mesh"])
    case.pop("hide", None)
    key = next(iter(case["select"]))
    with open(os.path.join(SHARED, case["mesh"][8:] + ".json"), encoding="utf-8") as f:
        m = json.load(f)
    bm = bmesh.new()
    verts = [bm.verts.new(m["positions"][i:i + 3]) for i in range(0, len(m["positions"]), 3)]
    for a, b in zip(m["face_offsets"], m["face_offsets"][1:]):
        bm.faces.new([verts[i] for i in m["corner_verts"][a:b]])
    pairs = {frozenset(m["edges"][i:i + 2]): i // 2 for i in range(0, len(m["edges"]), 2)}
    bm.verts.index_update()
    bm.faces.index_update()
    bm.faces.ensure_lookup_table()
    loop = rng.choice([f for f in bm.faces if len(f.verts) == 4]).loops[rng.randint(0, 1)]
    chain = [loop]
    while True:
        l = chain[-1].link_loop_next.link_loop_next.link_loop_radial_next
        if l is loop or len(l.face.verts) != 4 or len(chain) > 500:
            break
        chain.append(l)
    got = {"faces": [l.face.index for l in chain], "verts": [l.vert.index for l in chain],
           "edges": [pairs[frozenset((l.link_loop_next.vert.index, l.link_loop_next.link_loop_next.vert.index))] for l in chain]}[key]
    case["select"][key] = sorted(set(got))
    last(rng, case, size, key)
    bm.free()
    return {"skip": rng.randint(1, 3), "nth": rng.randint(1, 3), "offset": rng.randint(-4, 4)}


def follow(rng, case, size):
    """Two elements close to each other, so that something can lie beyond them."""
    key = next(iter(case["select"]))
    a = rng.randrange(size[key])
    b = min(size[key] - 1, max(0, a + rng.choice((-12, -11, -2, -1, 1, 2, 3, 10, 11))))
    if a == b:
        b = (a + 1) % size[key]
    case["select"] = {key: sorted((a, b))}
    case["history"] = [[key, a], [key, b]]
    case["times"] = rng.randint(1, 4)
    return {}


def back(rng, case, size):
    last(rng, case, size, next(iter(case["select"])), 3)
    case["times"] = rng.randint(1, 2)
    return {}


PLAIN = [PATCH, "fixture:suzanne", "fixture:grid", "fixture:torus", "fixture:uv_sphere", "fixture:ico_sphere"]
EVEN = ["fixture:suzanne", "fixture:torus", "fixture:cylinder", "fixture:uv_sphere", "fixture:cube", "fixture:grid"]
make("hide", 20, 50, ALL, MODES, lambda rng, *_: {"unselected": rng.random() < 0.5})
make("reveal", 21, 50, ALL, MODES, hidden)
make("mode", 22, 80, ALL, MODES, mode)
make("sides", 23, 40, ALL, MODES, sides)
make("poles", 24, 50, ALL, MODES, poles)
make("extend", 25, 24, [PATCH, "fixture:loose_parts"], MODES, lambda rng, *_: {"extend": rng.random() < 0.5})
make("manifold", 26, 50, ALL, [V, E, ("edges", "faces")], manifold)
make("random", 27, 40, ALL, MODES, chance)
make("sharp", 28, 30, ALL, MODES, lambda rng, *_: {"sharpness": round(rng.uniform(0.01, 2), 4)})
make("ungrouped", 29, 20, ALL, [V, ("verts", "edges")], ungrouped)
make("axis", 30, 90, PLAIN, [V], axis)
make("mirror", 31, 60, EVEN, MODES, mirror)
make("checker", 32, 80, ALL, [V, E, F], checker)
make("ring_checker", 33, 40, ["fixture:torus"], [V, E, F], ring_checker)
make("next", 34, 90, PLAIN, [V, E, F], follow)
make("previous", 35, 30, PLAIN, [V, E, F], back)
