# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes the cases of the parity checks: python3 make.py

The meshes are those of ../mesh_select/fixtures and tools/parity/fixtures. The cases are random but
the same on every run.
"""
import json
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


if __name__ == "__main__":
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
