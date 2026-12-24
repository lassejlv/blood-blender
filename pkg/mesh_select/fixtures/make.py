# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes the meshes and cases of the parity checks: ~/blender/blender -b --factory-startup -P make.py

patch.json    a wavy grid with a hole, n-gons, seams, sharp edges, materials, a cut UV map, wire and
              loose parts
walls.json    sheets that meet along edges with three and four faces, some of them turned over
marks.json    the patch with creases, bevel weights, Freestyle marks, flat faces and boolean attributes
cells.json    rooms of a building: faces inside a closed surface
copies.json   one shape four times over, moved, turned over and bent, its elements in any order
rods.json     closed and open rows of wire edges, some crossing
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


def write(name, bm, more={}):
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
            **more,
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
    if not count:
        return []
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


# --- regions, paths and what is alike --------------------------------------------------------------


def marks(rng):
    """Attributes for the patch."""
    size = shape(PATCH)

    def values(domain, key, share, kind="BOOLEAN", pick=lambda: 1):
        return {"domain": domain, "size": 1, "type": kind, "data": [pick() if rng.random() < share else 0 for _ in range(size[key])]}

    steps = lambda: rng.choice((0.25, 0.3, 0.5, 1.0))
    return {
        "crease_vert": values("point", "verts", 0.5, "FLOAT", steps), "crease_edge": values("edge", "edges", 0.5, "FLOAT", steps),
        "bevel_weight_edge": values("edge", "edges", 0.5, "FLOAT", steps), "freestyle_edge": values("edge", "edges", 0.2),
        "freestyle_face": values("face", "faces", 0.3), "sharp_face": values("face", "faces", 0.4),
        "picked_vert": values("point", "verts", 0.3), "picked_edge": values("edge", "edges", 0.1), "picked_face": values("face", "faces", 0.2),
    }


def with_uv(bm):
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for l in f.loops:
            l[uv].uv = l.vert.co.x, l.vert.co.y
    return bm


def cells(rng):
    """4 by 3 by 2 rooms with nearly all of the walls between them."""
    bm = bmesh.new()
    n = (4, 3, 2)
    at = {(x, y, z): bm.verts.new((x + rng.uniform(-0.2, 0.2), y + rng.uniform(-0.2, 0.2), 1.3 * z + rng.uniform(-0.2, 0.2)))
          for x in range(n[0] + 1) for y in range(n[1] + 1) for z in range(n[2] + 1)}
    for axis in range(3):
        u, v = [i for i in range(3) if i != axis]
        for p in at:
            if p[u] == n[u] or p[v] == n[v] or (0 < p[axis] < n[axis] and rng.random() < 0.15):
                continue
            ring = []
            for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
                q = list(p)
                q[u] += a
                q[v] += b
                ring.append(at[tuple(q)])
            bm.faces.new(ring)
    return with_uv(bm)


def copies(rng):
    one = bmesh.new()
    bmesh.ops.create_grid(one, x_segments=6, y_segments=5, size=1)
    one.faces.ensure_lookup_table()
    bmesh.ops.triangulate(one, faces=[one.faces[i] for i in (7, 15)])
    one.faces.ensure_lookup_table()
    bmesh.ops.dissolve_faces(one, faces=[one.faces[i] for i in (20, 21)])
    one.verts.index_update()
    bm = bmesh.new()
    parts = []
    for k in range(4):
        bend = rng.uniform(0, 0.4)
        verts = {}
        for v in rng.sample(list(one.verts), len(one.verts)):
            verts[v.index] = bm.verts.new((v.co.x * (1 + 0.3 * k) + 4 * k, v.co.y, bend * v.co.x ** 2))
        for f in rng.sample(list(one.faces), len(one.faces)):
            ring = [verts[v.index] for v in f.verts]
            turn = rng.randrange(len(ring))
            ring = ring[turn:] + ring[:turn]
            parts.append(ring[::-1] if k == 2 else ring)
    rng.shuffle(parts)
    for ring in parts:
        bm.faces.new(ring)
    return with_uv(bm)


def rods(rng):
    bm = bmesh.new()

    def row(points, closed=False):
        verts = [bm.verts.new(p) for p in points]
        for a, b in zip(verts, verts[1:] + verts[:1] if closed else verts[1:]):
            bm.edges.new((a, b))
        return verts

    row([(math.cos(i * math.tau / 14), math.sin(i * math.tau / 14), 0.2 * rng.random()) for i in range(14)], True)
    row([(3 + 0.5 * i, rng.random(), rng.random()) for i in range(12)])
    a = row([(3 + 0.5 * i, 4, 0) for i in range(9)])
    for s in (-1, 1):
        verts = row([(5, 4 + s * (i + 1), 0.3 * i) for i in range(4)])
        bm.edges.new((a[4], verts[0]))
    return with_uv(bm)


def flat(rng, case, size):
    if rng.random() < 0.3:
        case["others"] = [{"mesh": "fixture:cube", "select": {"faces": [0]}}]
    return {"sharpness": round(rng.choice((0.0175, 0.2, 0.5, 1.0)), 4)}


def patch_of(rng, mesh, most):
    """Faces that hang together."""
    path = os.path.join(HERE, "..", mesh) if mesh.startswith("./") else os.path.join(SHARED, mesh[8:] + ".json")
    with open(path, encoding="utf-8") as f:
        m = json.load(f)
    faces = [m["corner_verts"][a:b] for a, b in zip(m["face_offsets"], m["face_offsets"][1:])]
    on = [rng.randrange(len(faces))]
    want = rng.randint(2, most)
    while len(on) < want:
        verts = {v for i in on for v in faces[i]}
        near = [i for i, f in enumerate(faces) if i not in on and len(verts.intersection(f)) >= 2]
        if not near:
            break
        on.append(rng.choice(near))
    return sorted(on)


def border(rng, case, size):
    """Closed rows of edges, mostly: the rim of a few faces."""
    if rng.random() < 0.8:
        path = os.path.join(HERE, "..", case["mesh"]) if case["mesh"].startswith("./") else os.path.join(SHARED, case["mesh"][8:] + ".json")
        with open(path, encoding="utf-8") as f:
            m = json.load(f)
        count = {}
        for i in patch_of(rng, case["mesh"], 14):
            for e in m["corner_edges"][m["face_offsets"][i]:m["face_offsets"][i + 1]]:
                count[e] = count.get(e, 0) + 1
        rim = sorted(e for e, n in count.items() if n == 1)
        case["select"] = {k: rim if k == "edges" else [] for k in case["select"]}
        case.pop("hide", None)
    return {"select_bigger": rng.random() < 0.5}


def regions(rng, case, size):
    faces = []
    while len(faces) < 2:
        faces = patch_of(rng, case["mesh"], 9)
    case["select"] = {k: faces if k == "faces" else [] for k in case["select"]}
    if rng.random() < 0.3:
        case["select"]["faces"] = sorted({*case["select"]["faces"], *patch_of(rng, case["mesh"], 4)})
    if "hide" in case:
        case["hide"]["faces"] = [i for i in case["hide"]["faces"] if i not in case["select"]["faces"]] or [i for i in range(size["faces"]) if i not in case["select"]["faces"]][:1]
    return {}


def by_attribute(rng, case, size):
    case["active_attribute"] = "picked_" + rng.choice(("vert", "edge", "face"))
    return {}


KIND_OF = {"verts": "VERT", "edges": "EDGE", "faces": "FACE"}
# With a threshold of 0 the others compare how matrices and normals were rounded.
EXACT = ("VERT_CREASE", "EDGE_CREASE", "EDGE_BEVEL")
ALIKE = [x.identifier for x in bpy.ops.mesh.select_similar.get_rna_type().properties["type"].enum_items]


def alike(rng, case, size):
    key = next(iter(case["select"]))
    if not size["faces"]:
        case["mesh"], size = MARKS, shape(MARKS)
    kind = rng.choice([x for x in ALIKE if x.startswith(KIND_OF[key])])
    if rng.random() < 0.7:
        case["select"][key] = some(rng, size[key], 3)
    if kind in ("VERT_CREASE", "EDGE_CREASE", "EDGE_BEVEL", "EDGE_SEAM", "EDGE_SHARP", "EDGE_FREESTYLE", "FACE_MATERIAL", "FACE_SMOOTH", "FACE_FREESTYLE") and rng.random() < 0.9:
        case["mesh"] = MARKS
        size = shape(MARKS)
        case["select"][key] = some(rng, size[key], 3)
        case.pop("hide", None)
    if kind == "VERT_GROUPS":
        case["groups"] = {n: [[i, rng.choice((0, 0.5, 1))] for i in some(rng, size["verts"], 20)] for n in "abc"}
        on = rng.choice(case["groups"]["b"])[0]
        case["select"][key] = sorted({*case["select"][key], on})
    if case["mesh"] in (MARKS, PATCH):
        case["materials"] = rng.choice((["red", "blue", "red"], ["red", None, "blue"], ["red", "blue", "green"]))
    if rng.random() < 0.5:
        case["matrix"] = place(rng)
    if rng.random() < 0.4:
        mesh = rng.choice(("fixture:cube", MARKS))
        n = shape(mesh)
        case["others"] = [{"mesh": mesh, "matrix": place(rng), "select": {k: some(rng, n[k], 2) if k == key and rng.random() < 0.5 else [] for k in case["select"]}}]
        if mesh == MARKS:
            case["others"][0]["materials"] = ["blue", "red", "green"]
        if kind == "VERT_GROUPS":
            case["others"][0]["groups"] = {"c": [[0, 1], [3, 0.5]], "b": [[1, 1], [2, 0.2]]}
    case["select"][key] = case["select"][key] or [0]
    if any(set(case["select"][key]) & set(case.get("hide", {}).get(key, ())) for key in case["select"]):
        case.pop("hide")
    return {"type": kind, "compare": rng.choice(("EQUAL", "EQUAL", "GREATER", "LESS")), "threshold": rng.choice((0.0 if kind in EXACT else 0.001, 0.0001, 0.01, 0.1, 0.4))}


TAGS = ["uv_seam", "sharp_edge", "crease_edge", "bevel_weight_edge", "freestyle_edge"]


def way(rng, case, size):
    key = next(iter(case["select"]))
    out = {"edge_mode": rng.choice(("SEAM", "SHARP", "CREASE", "BEVEL", "FREESTYLE")) if key == "edges" and rng.random() < 0.6 else "SELECT",
           "use_face_step": rng.random() < 0.5, "use_topology_distance": rng.random() < 0.4, "use_fill": rng.random() < 0.3}
    if rng.random() < 0.4:
        out.update(skip=rng.randint(0, 3), nth=rng.randint(1, 3), offset=rng.randint(-4, 4))
    case["attributes"] = TAGS
    return out


def way_pick(rng, case, size):
    out = way(rng, case, size)
    key = next(iter(case["select"]))
    a = rng.randrange(size[key])
    case["select"][key] = sorted({a, *(case["select"][key] if rng.random() < 0.3 else ())})
    hidden = set(case.get("hide", {}).get("faces", ()))
    if key == "faces":
        hidden.discard(a)
        if hidden:
            case["hide"]["faces"] = sorted(hidden)
        else:
            case.pop("hide", None)
    if key == "faces" and rng.random() < 0.3:
        case["active_face"] = a
    else:
        case["history"] = [[key, a]]
    b = a if rng.random() < 0.05 else rng.randrange(size[key])
    out["index"] = {"verts": 0, "edges": size["verts"], "faces": size["verts"] + size["edges"]}[key] + b
    case["times"] = rng.randint(1, 2)
    return out


def way_select(rng, case, size):
    out = way(rng, case, size)
    key = next(iter(case["select"]))
    two = rng.sample(range(size[key]), 2)
    case["select"][key] = sorted(two)
    if "hide" in case and key == "faces":
        case["hide"]["faces"] = [i for i in case["hide"]["faces"] if i not in two] or [i for i in range(size["faces"]) if i not in two][:1]
    if rng.random() < 0.7:
        case["history"] = [[key, i] for i in two]
    if rng.random() < 0.2:
        case["others"] = [{"mesh": "fixture:torus", "select": {k: [3, 40] if k == key else [] for k in case["select"]}, "attributes": TAGS}]
    return out


def rows_of(mesh):
    """Vertices along edge loops, from Blender's own loops over quads and wire."""
    path = os.path.join(HERE, "..", mesh) if mesh.startswith("./") else os.path.join(SHARED, mesh[8:] + ".json")
    with open(path, encoding="utf-8") as f:
        m = json.load(f)
    near = {}
    for a, b in zip(m["edges"][::2], m["edges"][1::2]):
        near.setdefault(a, set()).add(b)
        near.setdefault(b, set()).add(a)
    quads = [m["corner_verts"][a:b] for a, b in zip(m["face_offsets"], m["face_offsets"][1:])]
    sides = {}
    for i, q in enumerate(quads):
        for v in q:
            sides.setdefault(v, set()).add(i)
    return near, sides


def row_from(rng, near, sides):
    a = rng.choice(sorted(near))
    row = [a, rng.choice(sorted(near[a]))]
    while len(row) < 60:
        x, y = row[-2:]
        ahead = [n for n in sorted(near[y]) if n != x and not (sides.get(n, set()) & sides.get(x, set()))]
        if len(ahead) != 1 or ahead[0] in row:
            break
        row.append(ahead[0])
    return row


def bend(rng, case, size):
    near, sides = rows_of(case["mesh"])
    on = set()
    for _ in range(rng.randint(1, 3)):
        row = max((row_from(rng, near, sides) for _ in range(4)), key=len)
        on.update(row if rng.random() < 0.25 else rng.sample(row, min(len(row), rng.randint(1, 5))))
    case["select"] = {k: sorted(on) if k == "verts" else [] for k in case["select"]}
    case.pop("hide", None)
    return {"factor": rng.choice((1.0, 1.0, 0.35)), "clamp_elevation": rng.choice(("NONE", "NONE", "RAISE", "LOWER")), "extend_loop": rng.random() < 0.5,
            "regular": rng.random() < 0.5, "lock": [rng.random() < 0.15 for _ in range(3)], "interpolation": rng.choice(("CUBIC", "CUBIC", "LINEAR"))}


MARKS, CELLS, COPIES, RODS = ("./fixtures/%s.json" % n for n in ("marks", "cells", "copies", "rods"))
write("marks", patch(random.Random(1)), marks(random.Random(40)))
write("cells", cells(random.Random(41)))
write("copies", copies(random.Random(42)))
write("rods", rods(random.Random(43)))
ROUND = [WALLS, "fixture:suzanne", "fixture:cylinder", "fixture:torus"]
make("flat", 44, 40, [*ALL, "fixture:cube"], [F, ("edges", "faces")], flat)
make("to_border", 45, 50, [*ALL, CELLS], [V, E, F, ("edges", "faces"), ("verts", "faces"), ("verts", "edges", "faces")], lambda *_: {})
make("to_region", 46, 60, [PATCH, WALLS, "fixture:suzanne", "fixture:torus", "fixture:uv_sphere", CELLS], [E, ("edges", "faces")], border)
make("interior", 47, 30, [CELLS, CELLS, WALLS, PATCH, "fixture:three_fins"], MODES, lambda *_: {})
make("by_attribute", 48, 24, [MARKS], MODES, by_attribute)
make("alike", 49, 260, [*ALL, MARKS], [V, E, F], alike)
make("regions", 50, 80, [COPIES, COPIES, PATCH, "fixture:suzanne", "fixture:torus", "fixture:grid", "fixture:cylinder"], [F, ("edges", "faces")], regions)
make("way_pick", 51, 160, [PATCH, *ROUND, MARKS, "fixture:grid"], [V, E, F], way_pick)
make("way_select", 52, 100, [PATCH, *ROUND, MARKS, "fixture:uv_sphere"], [V, E, F], way_select)
make("bend", 53, 140, [PATCH, RODS, RODS, "fixture:torus", "fixture:grid", "fixture:cylinder", "fixture:uv_sphere", "fixture:suzanne"], [V, ("verts", "edges")], bend)
