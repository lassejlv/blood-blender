# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes the mesh and the cases of the parity checks: python3 make.py

painted.json has two UV maps and two color attributes, layers.json attributes of every type that has
numbers. The other meshes are those of ../mesh_select/fixtures and tools/parity/fixtures. The cases are random but
the same on every run.
"""
import json
import math
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
SHARED = os.path.join(HERE, "../../../tools/parity/fixtures")
FLAGS = ["uv_seam", "sharp_edge", "sharp_face", "freestyle_edge", "freestyle_face"]
ALL = FLAGS + ["material_index", "crease_vert", "crease_edge", "bevel_weight_edge", "UVMap"]


def path(mesh):
    return os.path.join(SHARED, mesh[8:] + ".json") if mesh.startswith("fixture:") else os.path.join(HERE, "..", mesh)


def shape(mesh):
    with open(path(mesh), encoding="utf-8") as f:
        m = json.load(f)
    return {"verts": len(m["positions"]) // 3, "edges": len(m["edges"]) // 2, "faces": len(m["face_offsets"]) - 1}


def some(rng, count, most=8):
    """A few elements, or about a third of all."""
    if not count:
        return []
    n = rng.randint(1, min(most, count)) if rng.random() < 0.6 else max(1, count // 3)
    return sorted(rng.sample(range(count), n))


V, E, F = ("verts",), ("edges",), ("faces",)
MODES = [V, E, F, ("verts", "edges"), ("edges", "faces"), ("verts", "edges", "faces")]
PATCH, WALLS, MARKS, CELLS, RODS = ("./../mesh_select/fixtures/%s.json" % n for n in ("patch", "walls", "marks", "cells", "rods"))
MIXED = [PATCH, MARKS, WALLS, CELLS, "fixture:suzanne", "fixture:cylinder", "fixture:torus"]


def make(name, seed, count, meshes, modes, props, attributes=ALL, hide=0.3):
    rng = random.Random(seed)
    with open(os.path.join(HERE, name + ".jsonl"), "w", encoding="utf-8", newline="\n") as f:
        for _ in range(count):
            mesh, keys = rng.choice(meshes), rng.choice(modes)
            size = shape(mesh)
            if not size[keys[0]]:
                mesh, size = PATCH, shape(PATCH)
            case = {"mesh": mesh, "select": {k: some(rng, size[k]) if k == keys[0] else [] for k in keys}, "attributes": attributes}
            if rng.random() < hide:
                case["hide"] = {"faces": some(rng, size["faces"])}
            case["props"] = props(rng, case, size)
            # What is hidden is never selected.
            if "hide" in case:
                case["hide"]["faces"] = [i for i in case["hide"]["faces"] if i not in case["select"].get("faces", ())]
            json.dump(case, f, separators=(",", ":"))
            f.write("\n")


def nothing(*_):
    return {}


def clear(rng, *_):
    return {"clear": rng.random() < 0.5}


def erase(rng, case, size):
    """What there is to delete depends on the select mode."""
    key = next(iter(case["select"]))
    case["select"][key] = some(rng, size[key], 20)
    return {"type": rng.choice({"verts": ("VERT",), "edges": ("VERT", "EDGE", "EDGE_FACE"), "faces": ("VERT", "EDGE", "FACE", "EDGE_FACE", "ONLY_FACE")}[key])}


def loose(rng, case, size):
    key = next(iter(case["select"]))
    if rng.random() < 0.7:
        case["select"][key] = list(range(size[key]))
    if rng.random() < 0.3:
        case["others"] = [{"mesh": "fixture:loose_parts", "select": {k: [0] if k == key else [] for k in case["select"]}, "attributes": ALL}]
    return {k: rng.random() < 0.6 for k in ("use_verts", "use_edges", "use_faces")}


def run(rng, size, mesh):
    """A few rows of edges next to each other, as someone would select them."""
    with open(path(mesh), encoding="utf-8") as f:
        edges = json.load(f)["edges"]
    pairs = [edges[i:i + 2] for i in range(0, len(edges), 2)]
    on = set()
    for _ in range(rng.randint(1, 3)):
        at = rng.randrange(len(pairs))
        for _ in range(rng.randint(1, 8)):
            on.add(at)
            near = [i for i, p in enumerate(pairs) if i not in on and set(p) & set(pairs[at])]
            if not near:
                break
            at = rng.choice(near)
    return sorted(on)


def melt(rng, case, size):
    key = next(iter(case["select"]))
    if key == "edges" and rng.random() < 0.6:
        case["select"][key] = run(rng, size, case["mesh"])
        case.pop("hide", None)
    out = {"use_face_split": rng.random() < 0.4}
    if key == "verts":
        out["use_boundary_tear"] = rng.random() < 0.4
    if key == "edges":
        out.update(use_verts=rng.random() < 0.7, use_preserve_quads=rng.random() < 0.5)
        if rng.random() < 0.6:
            out["angle_threshold"] = round(rng.uniform(0, 3.14), 4)
    return out if key != "faces" else {"use_verts": rng.random() < 0.5}


def melt_mode(rng, case, size):
    out = melt(rng, case, size)
    if rng.random() < 0.5:
        out.pop("use_verts", None)
    return out


def melt_loop(rng, case, size):
    return {"use_face_split": melt(rng, case, size)["use_face_split"]}


def close(rng, size, mesh):
    """Vertices near one of them, some of which merge."""
    with open(path(mesh), encoding="utf-8") as f:
        m = json.load(f)["positions"]
    at = [m[i:i + 3] for i in range(0, len(m), 3)]
    a = at[rng.randrange(len(at))]
    order = sorted(range(len(at)), key=lambda i: sum((x - y) ** 2 for x, y in zip(at[i], a)))
    return sorted(order[:rng.randint(2, 30)])


def join(rng, case, size):
    key = next(iter(case["select"]))
    if key == "verts":
        case["select"][key] = close(rng, size, case["mesh"])[:rng.choice((3, 30))]
        kinds = ["CENTER", "CURSOR", "COLLAPSE", "COLLAPSE", "FIRST", "LAST"]
    else:
        kinds = ["CENTER", "COLLAPSE", "COLLAPSE"]
        if key == "edges" and rng.random() < 0.6:
            case["select"][key] = run(rng, size, case["mesh"])
            case.pop("hide", None)
    kind = rng.choice(kinds)
    if kind in ("FIRST", "LAST") or key == "verts" and rng.random() < 0.3:
        on = case["select"][key]
        case["history"] = [[key, i] for i in rng.sample(on, min(3, len(on)))]
    if rng.random() < 0.3:
        case["matrix"] = [1, 0, 0, 0.5, 0, 0, -2, 0.25, 0, 1, 0, 1, 0, 0, 0, 1]
    return {"type": kind, "uvs": rng.random() < 0.5}


def doubles(rng, case, size):
    key = next(iter(case["select"]))
    if rng.random() < 0.6:
        case["select"][key] = close(rng, size, case["mesh"]) if key == "verts" else list(range(size[key]))
        case.pop("hide", None)
    return {"threshold": rng.choice((0.0001, 0.1, 0.3, 0.5, 0.9)), "use_centroid": rng.random() < 0.5, "use_unselected": rng.random() < 0.4}


def fold(rng, case, size):
    key = next(iter(case["select"]))
    if key == "edges" and rng.random() < 0.6:
        case["select"][key] = run(rng, size, case["mesh"])
        case.pop("hide", None)
    return {}


def turn(rng, case, size):
    if rng.random() < 0.4:
        case["select"]["edges"] = [rng.randrange(size["edges"])]
    elif rng.random() < 0.5:
        case["select"]["edges"] = run(rng, size, case["mesh"])
    return {"use_ccw": rng.random() < 0.5}


def split(rng, case, size):
    fold(rng, case, size)
    return {"type": rng.choice(("EDGE", "VERT"))}


def limited(rng, case, size):
    key = next(iter(case["select"]))
    if rng.random() < 0.6:
        case["select"][key] = list(range(size[key]))
        case.pop("hide", None)
    return {"angle_limit": rng.choice((0.0873, 0.3, 0.7, 1.5)), "use_dissolve_boundaries": rng.random() < 0.3,
            "delimit": [n for n in ("NORMAL", "MATERIAL", "SEAM", "SHARP", "UV") if rng.random() < 0.3]}


def thin(rng, case, size):
    key = next(iter(case["select"]))
    if rng.random() < 0.7:
        case["select"][key] = list(range(size[key]))
        case.pop("hide", None)
    return {"threshold": rng.choice((0.0001, 0.05, 0.15, 0.3))}


PAINTED = "./fixtures/painted.json"


def painted(rng):
    with open(path(MARKS), encoding="utf-8") as f:
        m = json.load(f)
    n = m["face_offsets"][-1]
    numbers = lambda size: [round(rng.random(), 4) for _ in range(n * size)]
    m["attributes"]["Second"] = {"domain": "corner", "size": 2, "type": "FLOAT2", "data": numbers(2)}
    for name in ("Paint", "Light"):
        m["attributes"][name] = {"domain": "corner", "size": 4, "type": "FLOAT_COLOR", "data": numbers(4)}
    with open(path(PAINTED), "w", encoding="utf-8", newline="\n") as f:
        json.dump(m, f, separators=(",", ":"))
        f.write("\n")


def shuffled(rng, case, size):
    case["active_uv"], case["active_color"] = rng.choice(("UVMap", "Second")), rng.choice(("Paint", "Light"))
    return {}


def shuffled_ccw(rng, case, size):
    shuffled(rng, case, size)
    return {"use_ccw": rng.random() < 0.5}


def smooth(rng, *_):
    return {"factor": rng.choice((0.5, 1.0, -0.3)), "repeat": rng.randint(1, 5), **{k: rng.random() < 0.8 for k in ("xaxis", "yaxis", "zaxis")}}


def flatten(rng, case, size):
    if "faces" in case["select"]:
        case["select"] = {k: some(rng, size["faces"]) if k == "faces" else [] for k in case["select"]}
        case.pop("hide", None)
    return {"factor": rng.choice((1.0, 0.5)), "repeat": rng.randint(1, 20)}


def link(rng, case, size):
    key = "verts"
    case["may_cancel"] = True
    if rng.random() < 0.7:
        near = close(rng, size, case["mesh"])
        case["select"][key] = sorted(rng.sample(near, 2)) if rng.random() < 0.6 else near
        if rng.random() < 0.5:
            case.pop("hide", None)
    elif rng.random() < 0.5:
        case["select"][key] = sorted(rng.sample(range(size[key]), 2))
    return {}


LAYERS = "./fixtures/layers.json"
SIZES = {"FLOAT": 1, "INT": 1, "BOOLEAN": 1, "INT8": 1, "FLOAT_VECTOR": 3, "QUATERNION": 4, "FLOAT4X4": 16, "INT16_2D": 2, "INT32_2D": 2, "FLOAT4": 4, "FLOAT_COLOR": 4,
         "BYTE_COLOR": 4, "FLOAT2": 2}
KINDS_OF = {
    "a_float": ("FLOAT", "point"), "a_int": ("INT", "face"), "a_bool": ("BOOLEAN", "edge"), "a_vector": ("FLOAT_VECTOR", "point"), "a_quat": ("QUATERNION", "point"),
    "a_matrix": ("FLOAT4X4", "face"), "a_int8": ("INT8", "edge"), "a_short2": ("INT16_2D", "corner"), "a_int2": ("INT32_2D", "corner"), "a_float4": ("FLOAT4", "edge"),
    "c_point": ("FLOAT_COLOR", "point"), "c_corner": ("BYTE_COLOR", "corner"), "c_byte": ("BYTE_COLOR", "point"), "c_float": ("FLOAT_COLOR", "corner"),
    "uv_one": ("FLOAT2", "corner"), "uv_two": ("FLOAT2", "corner"), ".sculpt_mask": ("FLOAT", "point"), ".sculpt_face_set": ("INT", "face"),
    "skin_modifier_radius": ("FLOAT2", "point"), "skin_modifier_root": ("BOOLEAN", "point"), "custom_normal": ("INT16_2D", "corner")}
PLAIN = [n for n in KINDS_OF if n[:2] in ("a_", "c_", "uv")]
COLORS, UVS = [n for n in PLAIN if n[0] == "c"], [n for n in PLAIN if n[0] == "u"]


def layers_file(rng):
    with open(path(PATCH), encoding="utf-8") as f:
        m = json.load(f)
    count = {"point": len(m["positions"]) // 3, "edge": len(m["edges"]) // 2, "face": len(m["face_offsets"]) - 1, "corner": m["face_offsets"][-1]}
    one = {"INT": lambda: rng.randint(-300, 300), "BOOLEAN": lambda: rng.randint(0, 1), "INT8": lambda: rng.randint(-128, 127), "INT16_2D": lambda: rng.randint(-3000, 3000),
           "INT32_2D": lambda: rng.randint(-300, 300), "BYTE_COLOR": lambda: rng.randint(0, 255), "FLOAT_COLOR": lambda: round(rng.random(), 4)}

    def quat():
        q = [rng.gauss(0, 1) for _ in range(4)]
        n = math.sqrt(sum(x * x for x in q))
        return [round(x / n, 6) for x in q]

    m["attributes"] = {}
    for name, (kind, domain) in KINDS_OF.items():
        n = count[domain]
        make_one = one.get(kind, lambda: round(rng.uniform(-3, 3), 4))
        data = [x for _ in range(n) for x in quat()] if kind == "QUATERNION" else [make_one() for _ in range(n * SIZES[kind])]
        m["attributes"][name] = {"domain": domain, "size": SIZES[kind], "type": kind, "data": data}
    with open(path(LAYERS), "w", encoding="utf-8", newline="\n") as f:
        json.dump(m, f, separators=(",", ":"))
        f.write("\n")


def with_layers(name, seed, count, props, edit=0.5, need=(), mode="w"):
    """Cases with a few attributes in any order. need: groups of names of which one has to be there."""
    rng = random.Random(seed)
    size = shape(PATCH)
    with open(os.path.join(HERE, name + ".jsonl"), mode, encoding="utf-8", newline="\n") as f:
        for _ in range(count):
            have = set(rng.sample(PLAIN, rng.randint(1, 7)))
            for names in need:
                have.add(rng.choice(names))
            have = sorted(have)
            rng.shuffle(have)
            case = {"mesh": LAYERS, "layers": have, "edit": rng.random() < edit}
            keys = rng.choice(MODES)
            case["select"] = {k: some(rng, size[k]) if k == keys[0] else [] for k in keys}
            case["active"] = rng.choice(have)
            colors, uvs = [n for n in have if n in COLORS], [n for n in have if n in UVS]
            if colors:
                case["active_color"], case["render_color"] = rng.choice(colors), rng.choice(colors)
            if uvs:
                case["active_uv"], case["render_uv"] = rng.choice(uvs), rng.choice(uvs)
            case["props"] = props(rng, case)
            json.dump(case, f, separators=(",", ":"))
            f.write("\n")


TYPES = ["FLOAT", "INT", "BOOLEAN", "FLOAT_VECTOR", "FLOAT_COLOR", "QUATERNION", "FLOAT4X4", "INT8", "INT16_2D", "INT32_2D", "FLOAT2", "FLOAT4", "BYTE_COLOR"]
DOMAINS = ["POINT", "EDGE", "FACE", "CORNER"]


def new_layer(rng, case):
    if rng.random() < 0.3:
        case["groups"] = ["Mass", "Attribute"]
    case["may_cancel"] = True
    return {"name": rng.choice(("", "Mass", "Mass.007", "position", "sharp_face", "material_index", rng.choice(case["layers"]))), "domain": rng.choice(DOMAINS),
            "data_type": rng.choice([*TYPES, "STRING", "FLOAT2", "FLOAT_COLOR"])}


def elsewhere(rng, case):
    """Domains of curves, instances and grease pencil, which a mesh refuses, and text, which nothing turns into."""
    case["may_cancel"] = True
    if rng.random() < 0.25:
        return {"domain": "POINT", "data_type": "STRING"}
    return {"domain": rng.choice(("CURVE", "INSTANCE", "LAYER")), "data_type": "FLOAT"}


def turned(rng, case):
    """Conversions through sines and arc tangents, on which C libraries differ in the last bit."""
    name = rng.choice(("a_quat", "a_quat", "a_matrix", "a_vector", "a_float", "uv_one", "a_quat"))
    if name not in case["layers"]:
        case["layers"].append(name)
    case["active"] = name
    if name == "uv_one":
        case["active_uv"] = case["render_uv"] = name
    # Mixing whole matrices goes through more angles than the tolerance is for.
    return {"domain": rng.choice(("FACE", "CORNER") if name == "a_matrix" else DOMAINS), "data_type": rng.choice(("FLOAT2", "FLOAT_VECTOR", "FLOAT4", "QUATERNION")) if name == "a_quat" else "QUATERNION"}


def new_color(rng, case):
    case["may_cancel"] = True
    return {"name": rng.choice(("Color", "", "sharp_edge", rng.choice(case["layers"]))), "domain": rng.choice(("POINT", "CORNER")), "data_type": rng.choice(("FLOAT_COLOR", "BYTE_COLOR")),
            "color": [round(rng.random(), 3) for _ in range(4)]}


def converted(rng, case):
    if rng.random() < 0.2:
        case["groups"] = ["Attribute", "Mass"]
        return {"mode": "VERTEX_GROUP"}
    domain, kind = rng.choice(DOMAINS), rng.choice(TYPES)
    # Those are in "turned", which has a tolerance.
    if KINDS_OF[case["active"]][0] == "QUATERNION" and kind in ("FLOAT2", "FLOAT_VECTOR"):
        kind = "FLOAT4"
    if case["active"] == "a_quat" and domain in ("EDGE", "FACE"):
        domain = "CORNER"
    if kind == "QUATERNION" and KINDS_OF[case["active"]][0] in ("FLOAT4X4", "FLOAT_VECTOR", "FLOAT", "FLOAT2"):
        kind = "FLOAT"
    return {"domain": domain, "data_type": kind}


def converted_color(rng, case):
    return {"domain": rng.choice(("POINT", "CORNER")), "data_type": rng.choice(("FLOAT_COLOR", "BYTE_COLOR"))}


def rendered(rng, case):
    case["may_cancel"] = True
    return {"name": rng.choice([*case["layers"], *COLORS, *[n for n in case["layers"] if n in COLORS]])}


def filled(rng, case):
    case["may_cancel"] = True
    number = lambda: round(rng.uniform(-2, 2), 3)
    case["props"] = {}
    if rng.random() < 0.4:
        keys = list(case["select"])
        # Rotations are left to "turned".
        case["others"] = [{"mesh": LAYERS, "layers": ["%s=%s" % (case["active"], rng.choice([n for n in PLAIN if n != "a_quat"]))], "select": {k: some(rng, 60) if k == keys[0] else [] for k in keys}}]
    return {"value_float": number(), "value_float_vector_2d": [number(), number()], "value_float_vector_3d": [number() for _ in range(3)],
            "value_float_vector_4d": [number() for _ in range(4)], "value_int": rng.randint(-100, 100), "value_int_vector_2d": [rng.randint(-100, 100) for _ in range(2)],
            "value_color": [round(rng.random(), 3) for _ in range(4)], "value_bool": rng.random() < 0.5}


def new_uv(rng, case):
    if rng.random() < 0.4:
        case["layers"] = [n for n in case["layers"] if n not in UVS] or ["a_float"]
        case.pop("active_uv", None)
        case.pop("render_uv", None)
        case["active"] = rng.choice(case["layers"])
    return {}


def extra(names, share=1.0, alone=None):
    """Adds layers that the operator is about. alone: the domain on which edit mode has nothing else,
    because Blender frees the layer there without moving the ones after it, which then hold garbage."""
    def props(rng, case):
        if alone and case["edit"]:
            case["layers"] = [n for n in case["layers"] if KINDS_OF[n][1] != alone] or ["a_short2"]
            case["active"] = rng.choice(case["layers"])
            for key, group in (("color", COLORS), ("uv", UVS)):
                have = [n for n in case["layers"] if n in group]
                for k in ("active_" + key, "render_" + key):
                    case.pop(k, None)
                    if have:
                        case[k] = rng.choice(have)
        for n in names:
            if rng.random() < share:
                case["layers"].insert(rng.randint(0, len(case["layers"])), n)
        case["may_cancel"] = True
        return {}
    return props


BENT, FREE, TURNED, EVEN, LEVEL = ("./fixtures/%s.json" % n for n in ("bent", "free", "turned", "even", "level"))
NORMALS = ["custom_normal", "sharp_edge", "sharp_face", "__mod_weightednormals_faceweight"]


def normals_files(rng, other):
    """bent.json is the mesh with marks and custom normals, free.json has them as vectors, and turned.json
    is a torus with a hole and custom normals where some faces look the wrong way. In even.json and level.json, otherwise like bent.json and turned.json,
    the corners of a vertex agree, as they do in a mesh that edit mode has seen before."""
    def write(name, m):
        with open(path(name), "w", encoding="utf-8", newline="\n") as f:
            json.dump(m, f, separators=(",", ":"))
            f.write("\n")

    def custom(m, agree=False):
        # Most are near the normal the corner has by itself.
        if agree:
            pairs = [[other.randint(0, 9000), other.randint(-32767, 32767)] for _ in range(len(m["positions"]) // 3)]
            m["attributes"]["custom_normal"]["data"] = [x for v in m["corner_verts"] for x in pairs[v]]
            return
        data = [rng.randint(-32767, 32767) if rng.random() < 0.3 else rng.randint(0, 9000) for _ in range(2 * len(m["corner_verts"]))]
        m["attributes"]["custom_normal"] = {"domain": "corner", "size": 2, "type": "INT16_2D", "data": data}

    with open(path(MARKS), encoding="utf-8") as f:
        m = json.load(f)
    m["attributes"] = {k: v for k, v in m["attributes"].items() if k in ("sharp_edge", "sharp_face")}
    custom(m)
    write(BENT, m)
    m["attributes"]["custom_normal"] = {"domain": "point", "size": 3, "type": "FLOAT_VECTOR", "data": [round(rng.uniform(-1, 1), 4) for _ in m["positions"]]}
    write(FREE, m)
    with open(path(BENT), encoding="utf-8") as f:
        m = json.load(f)
    custom(m, True)
    write(EVEN, m)
    with open(path("fixture:torus"), encoding="utf-8") as f:
        m = json.load(f)
    m = {k: m[k] for k in ("positions", "edges", "face_offsets", "corner_verts", "corner_edges")}
    m["attributes"] = {}
    for a, b in zip(m["face_offsets"], m["face_offsets"][1:]):
        if rng.random() < 0.3:
            m["corner_verts"][a + 1:b] = m["corner_verts"][a + 1:b][::-1]
            m["corner_edges"][a:b] = m["corner_edges"][a:b][::-1]
    custom(m)
    write(TURNED, m)
    custom(m, True)
    write(LEVEL, m)


def corner_of(rng, case):
    """A vertex, and then a face it belongs to, which stand for one corner."""
    with open(path(case["mesh"]), encoding="utf-8") as f:
        m = json.load(f)
    face = rng.randrange(len(m["face_offsets"]) - 1)
    vert = rng.choice(m["corner_verts"][m["face_offsets"][face]:m["face_offsets"][face + 1]])
    case.pop("hide", None)
    case["select"] = {"verts": [vert], "faces": [face]}
    case["history"] = [["verts", vert], ["faces", face]]


def on_corners(props, share=0.2):
    def inner(rng, case, size):
        if rng.random() < share:
            corner_of(rng, case)
        return props(rng, case, size)
    return inner


def one_of(rng, case, size):
    key = next(iter(case["select"]))
    case["select"][key] = [rng.randrange(size[key])]


def with_faces(props):
    """In every mode the faces are what is selected."""
    def inner(rng, case, size):
        case["select"] = {k: some(rng, size[k], 30) if k == "faces" else [] for k in case["select"]}
        return props(rng, case, size)
    return inner


def locked(rng):
    return [rng.random() < 0.3 for _ in range(3)] if rng.random() < 0.3 else [False] * 3


def part(rng):
    return round(rng.random(), 3) if rng.random() < 0.5 else 1.0


def turn_view(rng):
    q = [rng.gauss(0, 1) for _ in range(4)]
    n = math.sqrt(sum(x * x for x in q))
    return [round(x / n, 6) for x in q]


def flattened(rng, case, size):
    key = next(iter(case["select"]))
    case["select"][key] = some(rng, size[key], 20)
    out = {"method": rng.choice(("BEST_FIT", "NORMAL", "VIEW")), "factor": part(rng), "lock": locked(rng)}
    if out["method"] == "VIEW":
        case["view"] = turn_view(rng)
    return out


def region(rng, mesh):
    """Faces that hang together."""
    with open(path(mesh), encoding="utf-8") as f:
        m = json.load(f)
    faces = [set(m["corner_edges"][a:b]) for a, b in zip(m["face_offsets"], m["face_offsets"][1:])]
    on = {rng.randrange(len(faces))}
    for _ in range(rng.randint(0, 8)):
        edge = set().union(*(faces[i] for i in on))
        near = [i for i, f in enumerate(faces) if i not in on and f & edge]
        if near:
            on.add(rng.choice(near))
    return sorted(on)


def circled(rng, case, size):
    case["may_cancel"] = True
    if "faces" in case["select"] and size["faces"]:
        case["select"] = {k: region(rng, case["mesh"]) if k == "faces" else [] for k in case["select"]}
    else:
        # One row. When a later one is straight, Blender cancels but leaves the earlier ones moved.
        with open(path(case["mesh"]), encoding="utf-8") as f:
            edges = json.load(f)["edges"]
        pairs = [edges[i:i + 2] for i in range(0, len(edges), 2)]
        first = rng.randrange(len(pairs))
        on, seen, end = [first], set(pairs[first]), pairs[first][1]
        for _ in range(rng.randint(2, 9)):
            near = [i for i, p in enumerate(pairs) if end in p and len(seen & set(p)) == 1]
            if not near:
                break
            on.append(rng.choice(near))
            end = next(v for v in pairs[on[-1]] if v != end)
            seen.add(end)
        case["select"] = {"edges": sorted(on)}
    case.pop("hide", None)
    if rng.random() < 0.5:
        case["mirror"] = {"axes": rng.choice(([1, 0, 0], [0, 1, 0], [1, 1, 0])), "merge": rng.random() < 0.8}
        case["mirror"]["axes"] = [bool(x) for x in case["mirror"]["axes"]]
    return {"factor": part(rng), "fit_method": rng.choice(("LEAST_SQUARE", "CONTRACT")), "angle": round(rng.uniform(-3, 3), 3) if rng.random() < 0.4 else 0.0,
            "use_custom_radius": rng.random() < 0.3, "custom_radius": round(rng.uniform(0, 2), 3), "regular": rng.random() < 0.6, "flatten": part(rng), "lock": locked(rng)}


def rows(props):
    """Rows of edges, some of which meet or go around."""
    def inner(rng, case, size):
        case["may_cancel"] = True
        case["select"]["edges"] = run(rng, size, case["mesh"])
        case.pop("hide", None)
        return props(rng)
    return inner


def ordered(rng, case, size):
    """What there is of every kind can be selected, whatever the mode."""
    case["select"] = {k: some(rng, size[k], 12) for k in case["select"]}
    case["matrix"] = [round(x, 4) for x in placed(rng)]
    out = {"type": rng.choice(("VIEW_ZAXIS", "VIEW_XAXIS", "CURSOR_DISTANCE", "MATERIAL", "SELECTED", "RANDOMIZE", "REVERSE")), "reverse": rng.random() < 0.4, "seed": rng.randint(0, 50)}
    if rng.random() < 0.7:
        out["elements"] = sorted(rng.sample(("VERT", "EDGE", "FACE"), rng.randint(1, 3)))
    if out["type"].startswith("VIEW"):
        case["view"] = turn_view(rng)
    case["cursor_at"] = vector(rng)
    keys = list(case["select"])
    if keys == ["verts"] and case["select"]["verts"]:
        case["history"] = [["verts", v] for v in case["select"]["verts"][:3]]
    return out


def placed(rng):
    """A turned and moved object, row by row."""
    w, x, y, z = turn_view(rng)
    turn = [[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]]
    return [n for row in turn for n in (*row, rng.uniform(-2, 2))] + [0, 0, 0, 1]


def one_by_one(rng, case, size):
    """Vertices or edges selected in order: any few, or some along a way."""
    case["may_cancel"] = True
    case.pop("hide", None)
    key = next(iter(case["select"]))
    with open(path(case["mesh"]), encoding="utf-8") as f:
        flat = json.load(f)["edges"]
    pairs = [flat[i:i + 2] for i in range(0, len(flat), 2)]
    if key == "edges":
        on = [rng.randrange(len(pairs))]
        for _ in range(rng.randint(0, 3)):
            a = set(pairs[on[-1]])
            # The next one is across a face or two.
            near = [i for i, p in enumerate(pairs) if i not in on and not a & set(p) and any(set(q) & a and set(q) & set(p) for q in pairs)]
            if not near:
                break
            on.append(rng.choice(near))
    else:
        on = [rng.randrange(size["verts"])]
        for _ in range(rng.randint(1, 5)):
            near = {v for p in pairs if on[-1] in p for v in p}
            far = {v for p in pairs if near & set(p) for v in p}
            pick = [v for v in (sorted(near if rng.random() < 0.2 else far)) if v not in on]
            if not pick:
                break
            on.append(rng.choice(pick))
    case["select"] = {k: sorted(on) if k == key else [] for k in case["select"]}
    case["history"] = [[key, i] for i in on]
    return {}


def eased(rng, *_):
    return {"repeat": rng.randint(1, 3), "lambda_factor": round(10 ** rng.uniform(-3, 0.5), 4), "lambda_border": round(10 ** rng.uniform(-4, 0), 5), "use_x": rng.random() < 0.8, "use_y": rng.random() < 0.8,
            "use_z": rng.random() < 0.8, "preserve_volume": rng.random() < 0.5}


def sheets(rng):
    """scored.json: a bent sheet with loose edges in and on its faces."""
    n = 5
    at = [[x - 2, y - 2, round(0.15 * math.sin(x * 1.3) + 0.1 * math.cos(y), 4)] for y in range(n) for x in range(n)]
    faces = [[y * n + x, y * n + x + 1, (y + 1) * n + x + 1, (y + 1) * n + x] for y in range(n - 1) for x in range(n - 1)]
    edges = sorted({tuple(sorted((f[i], f[(i + 1) % 4]))) for f in faces for i in range(4)})
    inside = lambda f, u, v: [round(sum(w * at[i][k] for w, i in zip(((1 - u) * (1 - v), u * (1 - v), u * v, (1 - u) * v), f)), 4) for k in range(3)]
    wires = {}
    for i, f in enumerate(faces):
        kind = i % 6
        new = []
        if kind == 0:
            new = [(f[0], f[2])]
        elif kind == 1:
            at.append(inside(f, 0.5, 0.5))
            new = [(f[0], len(at) - 1), (f[1], len(at) - 1)]
        elif kind == 2:
            at += [inside(f, 0.3, 0.4), inside(f, 0.7, 0.6)]
            new = [(len(at) - 2, len(at) - 1)]
        elif kind == 3:
            at += [inside(f, *p) for p in ((0.3, 0.3), (0.7, 0.35), (0.6, 0.7))]
            k = len(at) - 3
            new = [(k, k + 1), (k + 1, k + 2), (k + 2, k)]
        elif kind == 4:
            at += [inside(f, 0.4, 0.3), inside(f, 0.6, 0.7)]
            new = [(f[0], len(at) - 2), (len(at) - 2, len(at) - 1), (len(at) - 1, f[2])]
        wires[i] = [len(edges) + k for k in range(len(new))]
        edges += new
    index = {tuple(sorted(e)): i for i, e in enumerate(edges)}
    m = {"positions": [x for p in at for x in p], "edges": [v for e in edges for v in e], "face_offsets": [4 * i for i in range(len(faces) + 1)], "corner_verts": [v for f in faces for v in f],
         "corner_edges": [index[tuple(sorted((f[i], f[(i + 1) % 4])))] for f in faces for i in range(4)], "attributes": {}}
    with open(path("./fixtures/scored.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(m, f, separators=(",", ":"))
        f.write("\n")
    return m, wires


def welds(name, seed, count):
    rng = random.Random(seed)
    m, wires = sheets(rng)
    with open(os.path.join(HERE, name + ".jsonl"), "w", encoding="utf-8", newline="\n") as f:
        for i in range(count):
            # Loose edges that do not touch a face are assigned in the order of memory addresses, so there is one such face at most.
            alone = [k for k, w in wires.items() if k % 6 in (2, 3)]
            faces = rng.sample([k for k, w in wires.items() if w and k not in alone], rng.randint(0, 5)) + rng.sample(alone, rng.randint(0, 1))
            faces = faces or [rng.choice(alone)]
            edges = sorted(e for k in faces for e in wires[k])
            case = {"mesh": "./fixtures/scored.json", "select": {"edges": edges, "faces": sorted(faces)}, "attributes": ["UVMap"], "props": {}}
            json.dump(case, f, separators=(",", ":"))
            f.write("\n")


def shape_files(rng):
    """shapes.json has offsets for shape keys, field.json more faces than one group of Reorder Mesh Spatially."""
    with open(path(PATCH), encoding="utf-8") as f:
        m = json.load(f)
    m["attributes"] = {"key_%d" % k: {"domain": "point", "size": 3, "type": "FLOAT_VECTOR", "data": [round(rng.uniform(-0.5, 0.5), 3) for _ in m["positions"]]} for k in range(3)}
    n = 53
    at = [x for i in range(n) for k in range(n) for x in (round(k + rng.uniform(-0.3, 0.3), 2), round(0.7 * i + rng.uniform(-0.2, 0.2), 2), round(rng.uniform(-1, 1), 2))] + [99, 0, 0]
    faces = [[i * n + k, i * n + k + 1, (i + 1) * n + k + 1, (i + 1) * n + k] for i in range(n - 1) for k in range(n - 1)]
    edges = {}
    corners = [edges.setdefault(tuple(sorted((f[j], f[(j + 1) % 4]))), len(edges)) for f in faces for j in range(4)]
    field = {"positions": at, "edges": [v for e in edges for v in e], "face_offsets": [4 * i for i in range(len(faces) + 1)], "corner_verts": [v for f in faces for v in f], "corner_edges": corners,
             "attributes": {"material_index": {"domain": "face", "size": 1, "type": "INT", "data": [i // 40 % 3 for i in range(len(faces))]},
                            "a_float": {"domain": "point", "size": 1, "type": "FLOAT", "data": list(range(len(at) // 3))}}}
    for name, mesh in ("shapes", m), ("field", field):
        with open(path("./fixtures/%s.json" % name), "w", encoding="utf-8", newline="\n") as f:
            json.dump(mesh, f, separators=(",", ":"))
            f.write("\n")


def spatial(name, seed, count):
    rng = random.Random(seed)
    field = {"mesh": "./fixtures/field.json", "edit": False, "select": {"verts": [1, 60]}, "props": {}}
    with open(os.path.join(HERE, name + ".jsonl"), "w", encoding="utf-8", newline="\n") as f:
        cases = [{**field, "layers": ["a_float"], "active": "a_float"}, {**field, "layers": ["a_float", "material_index"], "active": "a_float"}]
        for _ in range(count):
            have = sorted(rng.sample(PLAIN, rng.randint(1, 5)))
            # A name with a meaning of its own.
            have = [n for n in have if n != "a_int"] + ["material_index=a_int"]
            cases.append({"mesh": LAYERS, "layers": have, "edit": False, "select": {"verts": []}, "active": have[0].split("=")[0], "props": {}})
        for case in cases:
            json.dump(case, f, separators=(",", ":"))
            f.write("\n")


def shapes(name, seed, count, props):
    rng = random.Random(seed)
    names = ["Basis", "Wide", "Tall", "Odd"]
    size = shape(PATCH)

    def one():
        n = 0 if rng.random() < 0.1 else rng.randint(1, 4)
        keys = [{"name": k, "relative": rng.randrange(n) if i else 0, **({"offsets": "key_%d" % (i - 1)} if i else {}), **({"lock": True} if rng.random() < 0.08 else {})} for i, k in enumerate(names[:n])]
        return {"mesh": "./fixtures/shapes.json", "keys": keys, "active": rng.randrange(n) if n else 0, "select": {"verts": some(rng, size["verts"], 30) if rng.random() < 0.95 else []}}

    with open(os.path.join(HERE, name + ".jsonl"), "w", encoding="utf-8", newline="\n") as f:
        for _ in range(count):
            case = one()
            if rng.random() < 0.3:
                case["others"] = [one()]
                # Blender goes on after a locked mesh, but scripts get an error.
                for key in (*case["keys"], *case["others"][0]["keys"]):
                    key.pop("lock", None)
            case["props"] = props(rng, [k["name"] for k in case["keys"]])
            json.dump(case, f, separators=(",", ":"))
            f.write("\n")


def edges_apart(rng, case, size):
    """Not at vertices: with custom normals Blender opens many that are not selected too."""
    case["select"] = {k: some(rng, size[k]) if k == next(iter(case["select"])) else [] for k in case["select"]}
    return {"type": "EDGE"}


def across(rng, case, _):
    """Two corners of a face that are not neighbours, or one each of two faces at an edge."""
    with open(path(case["mesh"]), encoding="utf-8") as f:
        m = json.load(f)
    ends = m["face_offsets"]
    faces = [m["corner_verts"][a:b] for a, b in zip(ends, ends[1:])]
    case.pop("hide", None)
    while True:
        a = rng.choice(faces)
        b = rng.choice([f for f in faces if len(set(f) & set(a)) == 2] or [a])
        one, two = [v for v in a if v not in b], [v for v in b if v not in a]
        if rng.random() < 0.5 and len(a) > 3:
            i = rng.randrange(len(a))
            pair = [a[i], a[(i + 2) % len(a)]]
        elif one and two:
            pair = [rng.choice(one), rng.choice(two)]
        else:
            continue
        case["select"]["verts"] = sorted(pair)
        case["may_cancel"] = True
        return {}


def averaged(rng, *_):
    return {"average_type": rng.choice(("CUSTOM_NORMAL", "FACE_AREA", "CORNER_ANGLE")), "weight": rng.choice((1, 20, 50, 70, 100)), "threshold": rng.choice((0.0, 0.01, 1.0, 5.0))}


def vector(rng):
    return [round(rng.uniform(-2, 2), 3) for _ in range(3)]


def with_vector(rng, case, size):
    mode = rng.choice(("COPY", "PASTE", "PASTE", "ADD", "MULTIPLY", "RESET"))
    if mode == "COPY" and "history" not in case:
        # More than one is an error.
        case["select"] = {rng.choice(("verts", "faces")): []}
        case.pop("hide", None)
        one_of(rng, case, size)
    case["normal_vector"] = vector(rng)
    return {"mode": mode, "absolute": rng.random() < 0.5}


def pointed(rng, *_):
    out = {"mode": rng.choice(("COORDINATES", "MOUSE")), "target_location": vector(rng), "invert": rng.random() < 0.3, "align": rng.random() < 0.4, "spherize": rng.random() < 0.4}
    return {**out, "spherize_strength": round(rng.random(), 3)}


def strength(rng, *_):
    return {"set": rng.random() < 0.6, "face_strength": rng.choice(("WEAK", "MEDIUM", "STRONG"))}


if __name__ == "__main__":
    painted(random.Random(19))
    layers_file(random.Random(28))
    make("clear", 1, 40, MIXED, MODES, clear, FLAGS)
    make("sharp", 2, 50, MIXED, MODES, lambda rng, *_: {"clear": rng.random() < 0.5, "use_verts": rng.random() < 0.5}, FLAGS)
    make("shade", 3, 40, [*MIXED, MARKS, MARKS, MARKS], MODES, nothing, FLAGS)
    make("angle", 4, 50, MIXED, [E, ("edges", "faces"), F], lambda rng, *_: {"angle": round(rng.uniform(0.02, 1.6), 4), "extend": rng.random() < 0.5}, FLAGS)
    make("erase", 5, 120, [*MIXED, RODS], [V, E, F], erase)
    make("loose", 6, 60, [PATCH, MARKS, RODS, "fixture:loose_parts", "fixture:suzanne"], MODES, loose)
    make("melt_verts", 7, 120, [*MIXED, RODS], [V], melt)
    make("melt_edges", 8, 160, [*MIXED, "fixture:ico_sphere"], [E], melt)
    make("melt_faces", 9, 80, MIXED, [F], melt)
    make("melt_mode", 10, 80, MIXED, [V, E, F], melt_mode)
    make("melt_loop", 11, 80, MIXED, [E], melt_loop)
    make("collapse", 12, 80, [*MIXED, RODS], [V, E, F], fold)
    make("join", 13, 160, [*MIXED, RODS], [V, V, E, F], join)
    make("doubles", 14, 120, [*MIXED, RODS], [V, V, E, F], doubles)
    make("turn", 15, 100, [PATCH, MARKS, "fixture:suzanne", "fixture:ico_sphere", "fixture:torus", "fixture:cylinder"], [E], turn)
    make("split", 16, 100, [*MIXED, RODS], [V, E, F], split)
    make("limited", 17, 140, [*MIXED, "fixture:grid", "fixture:ico_sphere"], [V, E, F, ("edges", "faces")], limited)
    make("thin", 18, 80, [*MIXED, "fixture:three_fins"], [V, E, F], thin)
    MAPS = ["UVMap", "Second", "Paint", "Light"]
    make("shuffled", 20, 16, [PAINTED], [E, F, ("edges", "faces")], shuffled, MAPS)
    make("shuffled_ccw", 21, 24, [PAINTED], [F, ("edges", "faces")], shuffled_ccw, MAPS)
    make("turned", 22, 30, MIXED, [F, ("edges", "faces")], nothing)
    make("smooth", 23, 60, [*MIXED, RODS], MODES, smooth)
    make("planar", 24, 50, [*MIXED, "fixture:concave"], [F, ("edges", "faces")], flatten)
    make("link", 25, 200, [*MIXED, "fixture:grid", "fixture:uv_sphere", "fixture:concave"], [V, ("verts", "edges")], link)
    make("concave", 26, 40, [PATCH, MARKS, "fixture:concave", CELLS], [F, V], nothing)
    make("bent", 27, 50, [*MIXED, "fixture:concave"], [F, ("edges", "faces")], lambda rng, *_: {"angle_limit": rng.choice((0.02, 0.0873, 0.3, 1.0))})
    normals_files(random.Random(46), random.Random(68))
    WITH = [BENT, BENT, TURNED, PATCH, "fixture:cylinder"]
    make("outward", 47, 80, [TURNED, TURNED, BENT, CELLS, MARKS, "fixture:suzanne"], [F, ("edges", "faces")], with_faces(lambda rng, *_: {"inside": rng.random() < 0.5}), NORMALS)
    make("flip", 48, 80, WITH, [F, ("verts", "faces"), V], on_corners(lambda rng, case, _: {"only_clnors": "faces" not in case["select"] or rng.random() < 0.5}), NORMALS)
    make("normals_merge", 49, 60, WITH, MODES, on_corners(nothing), NORMALS)
    make("normals_average", 51, 120, WITH, MODES, averaged, NORMALS)
    make("normals_vector", 52, 120, WITH, MODES, on_corners(with_vector), NORMALS)
    make("normals_point", 53, 80, WITH, MODES, on_corners(pointed), NORMALS)
    make("normals_faces", 54, 60, WITH, [F, ("edges", "faces")], with_faces(lambda rng, *_: {"keep_sharp": rng.random() < 0.5}), NORMALS)
    make("normals_smooth", 55, 60, [*WITH, FREE], MODES, on_corners(lambda rng, *_: {"factor": round(rng.random(), 3)}), NORMALS)
    make("strength", 56, 40, WITH, [F, ("edges", "faces")], with_faces(strength), NORMALS)
    KEEP = [EVEN, EVEN, LEVEL]
    make("keep_delete", 57, 80, KEEP, [V, E, F], erase, NORMALS)
    make("keep_verts", 58, 60, KEEP, [V], melt, NORMALS)
    make("keep_edges", 59, 80, KEEP, [E], melt, NORMALS)
    make("keep_faces", 60, 50, KEEP, [F], melt, NORMALS)
    make("keep_mode", 61, 40, KEEP, [V, E, F], melt_mode, NORMALS)
    make("keep_collapse", 62, 40, KEEP, [V, E, F], fold, NORMALS)
    make("keep_merge", 63, 80, KEEP, [V, V, E, F], join, NORMALS)
    make("keep_doubles", 64, 80, KEEP, [V, V, E, F], lambda rng, case, size: {**doubles(rng, case, size), "use_sharp_edge_from_normals": rng.random() < 0.6}, NORMALS)
    make("keep_split", 65, 60, KEEP, [E, F, ("edges", "faces")], edges_apart, NORMALS)
    make("keep_limited", 66, 80, KEEP, [V, E, F, ("edges", "faces")], limited, NORMALS)
    make("keep_connect", 67, 80, KEEP, [V, ("verts", "edges")], across, NORMALS)
    HOLES = [PATCH, MARKS, "fixture:grid", "fixture:grid", "fixture:cylinder", "fixture:torus", "fixture:uv_sphere"]
    LINES = [*HOLES, RODS, "fixture:suzanne"]
    PLACE = ["UVMap"]
    # On a cylinder or torus many vertices are at the same angle, and which comes first is up to std::sort.
    make("flatten", 69, 120, [m for m in (*MIXED, RODS) if m not in ("fixture:cylinder", "fixture:torus")], [F, F, E, V], flattened, PLACE)
    make("circle", 70, 200, [*HOLES, RODS], [F, F, ("edges", "faces"), E], circled, PLACE)
    make("relax", 71, 120, LINES, [E], rows(lambda rng: {"iterations": rng.randint(1, 6), "even_spacing": rng.random() < 0.5, "interpolation": rng.choice(("CUBIC", "LINEAR"))}), PLACE)
    make("space", 72, 120, LINES, [E], rows(lambda rng: {"factor": part(rng), "interpolation": rng.choice(("CUBIC", "LINEAR")), "lock": locked(rng)}), PLACE)
    make("fit", 73, 120, LINES, [E], rows(lambda rng: {"factor": part(rng), "method": rng.choice(("SPREAD", "SPREAD_EVENLY", "PROJECT")), "lock": locked(rng), "delete_strokes": rng.random() < 0.5}), PLACE)
    make("order", 74, 140, [*MIXED, RODS], MODES, ordered)
    make("path", 75, 200, [PATCH, MARKS, "fixture:grid", "fixture:uv_sphere", RODS, "fixture:suzanne"], [V, V, E], one_by_one)
    make("laplace", 76, 80, [PATCH, MARKS, "fixture:grid", "fixture:uv_sphere", "fixture:torus", "fixture:suzanne"], [V, F, F], lambda rng, case, size: (case["select"].update({k: some(rng, size[k], 40) for k in list(case["select"])[:1]}), eased(rng))[1], PLACE)
    welds("weld", 77, 60)
    shape_files(random.Random(78))
    spatial("spatial", 79, 12)
    shapes("blend", 80, 100, lambda rng, keys: {**({"shape": rng.choice(keys)} if keys else {}), "blend": round(rng.uniform(-1.5, 1.5), 3), "add": rng.random() < 0.5})
    shapes("propagate", 81, 60, lambda *_: {})
    with_layers("layer_add", 29, 90, new_layer)
    with_layers("layer_remove", 30, 80, nothing)
    with_layers("layer_convert", 31, 160, converted, edit=0)
    with_layers("layer_turn", 44, 40, turned, edit=0)
    for name in "layer_add", "layer_convert":
        with_layers(name, 45, 12, elsewhere, edit=0, mode="a")
    with_layers("color_add", 32, 60, new_color)
    with_layers("color_remove", 33, 60, nothing, need=[COLORS])
    with_layers("color_copy", 34, 30, nothing, edit=0, need=[COLORS])
    with_layers("color_convert", 35, 50, converted_color, edit=0, need=[COLORS])
    with_layers("color_render", 36, 40, rendered, need=[COLORS])
    with_layers("layer_set", 37, 120, filled, edit=1)
    with_layers("uv_add", 38, 50, new_uv)
    with_layers("uv_remove", 39, 40, nothing, need=[UVS])
    with_layers("mask", 40, 30, extra([".sculpt_mask", ".sculpt_face_set"], 0.8, "point"))
    with_layers("face_sets", 43, 30, extra([".sculpt_mask", ".sculpt_face_set"], 0.8, "face"))
    with_layers("skin", 41, 30, extra(["skin_modifier_radius", "skin_modifier_root"], 0.5))
    with_layers("normals", 42, 30, extra(["custom_normal"], 0.5))
