# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes shapes.json and parity.json: python3 pkg/hair/parity.py"""
import json
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
R = random.Random(7)


def walk(n):
    """The points of one hair."""
    p = [R.uniform(-2, 2), R.uniform(-2, 2), 0.0]
    out = []
    for _ in range(n):
        out.append([round(x, 4) for x in p])
        p = [p[0] + R.uniform(-0.4, 0.4), p[1] + R.uniform(-0.4, 0.4), p[2] + R.uniform(0.2, 0.5)]
    return out


def shape(sizes, types, cyclic=None, handles=None):
    n = sum(sizes)
    positions = [p for s in sizes for p in walk(s)]
    a = {
        "radius": ["POINT", "FLOAT", [round(R.uniform(0.01, 0.1), 4) for _ in range(n)]],
        "tilt": ["POINT", "FLOAT", [round(R.uniform(-1, 1), 4) for _ in range(n)]],
        "number": ["POINT", "INT", [R.randrange(100) for _ in range(n)]],
        "shade": ["CURVE", "FLOAT_COLOR", [[round(R.random(), 3) for _ in range(4)] for _ in sizes]],
        "surface_uv_coordinate": ["CURVE", "FLOAT2", [[round(R.random(), 3) for _ in range(2)] for _ in sizes]],
    }
    if cyclic:
        a["cyclic"] = ["CURVE", "BOOLEAN", cyclic]
    if "BEZIER" in types:
        a["handle_type_left"] = ["POINT", "INT8", [R.choice([0, 1, 2, 3]) for _ in range(n)]]
        a["handle_type_right"] = ["POINT", "INT8", [R.choice([0, 1, 2, 3]) for _ in range(n)]]
        a["handle_left"] = ["POINT", "FLOAT_VECTOR", [[round(x + R.uniform(-0.3, 0), 4) for x in p] for p in positions]]
        a["handle_right"] = ["POINT", "FLOAT_VECTOR", [[round(x + R.uniform(0, 0.3), 4) for x in p] for p in positions]]
    if "NURBS" in types:
        a["nurbs_order"] = ["CURVE", "INT8", [R.choice([3, 4]) for _ in sizes]]
        a["knots_mode"] = ["CURVE", "INT8", [i % 3 for i in range(len(sizes))]]
        a["nurbs_weight"] = ["POINT", "FLOAT", [round(R.uniform(0.5, 2), 3) for _ in range(n)]]
    return {"sizes": sizes, "positions": positions, "types": types, "attributes": a}


SHAPES = {
    "hair": shape([5, 1, 8, 3, 2, 6], ["CATMULL_ROM"] * 6),
    "loops": shape([5, 7, 4, 6], ["POLY", "CATMULL_ROM", "POLY", "CATMULL_ROM"], [True, True, False, True]),
    "bezier": shape([4, 5, 2, 6], ["BEZIER"] * 4, [False, True, False, True]),
    "mixed": shape([6, 5, 7, 4, 5, 6], ["BEZIER", "POLY", "NURBS", "CATMULL_ROM", "NURBS", "BEZIER"], [True, False, True, False, False, False]),
}


def points(shape, seed, share=0.5):
    r = random.Random(seed)
    return [r.random() < share for _ in range(sum(SHAPES[shape]["sizes"]))]


def picked(shape, seed, share=0.5, **more):
    """A shape with some of its points selected, and handles where it has Bezier curves."""
    a = {".selection": ["POINT", "BOOLEAN", points(shape, seed, share)]}
    if "BEZIER" in SHAPES[shape]["types"]:
        a[".selection_handle_left"] = ["POINT", "BOOLEAN", points(shape, seed + 100, share)]
        a[".selection_handle_right"] = ["POINT", "BOOLEAN", points(shape, seed + 200, share)]
    return {"name": "Hair", "shape": shape, "attributes": a, **more}


def whole(shape, seed, share=0.5, **more):
    """A shape with some of its curves selected."""
    r = random.Random(seed)
    on = [r.random() < share for _ in SHAPES[shape]["sizes"]]
    names = [".selection"] + ([".selection_handle_left", ".selection_handle_right"] if "BEZIER" in SHAPES[shape]["types"] else [])
    return {"name": "Hair", "shape": shape, "attributes": {n: ["CURVE", "BOOLEAN", on] for n in names}, "data": {"selection_domain": "CURVE"}, **more}


def soft(shape, seed, **more):
    r = random.Random(seed)
    v = [round(max(0, r.uniform(-0.6, 1)), 3) for _ in range(sum(SHAPES[shape]["sizes"]))]
    return {"name": "Hair", "shape": shape, "attributes": {".selection": ["POINT", "FLOAT", v]}, **more}


def plain(shape, **more):
    return {"name": "Hair", "shape": shape, **more}


POINTS = [[picked(s, i)] for i, s in enumerate(["hair", "loops", "bezier", "mixed"])]
CURVES = [[whole(s, i)] for i, s in enumerate(["hair", "loops", "bezier", "mixed"])]
TWO = [[picked("mixed", 11), picked("loops", 12, name="Other")], [whole("bezier", 13), picked("hair", 14, name="Other")]]
SPARSE = [[picked(s, 20 + i, 0.2)] for i, s in enumerate(["hair", "loops", "bezier", "mixed"])]
DENSE = [[picked(s, 30 + i, 0.8)] for i, s in enumerate(["loops", "bezier", "mixed"])]
NONE = [[picked("mixed", 1, 0.0)]]
ALL = [[plain("mixed")], [plain("hair")]]
CHECKS = []


def check(op, objects, props=({},), sweep=None, area="curves", **more):
    cases = [{"objects": o, **({"props": p} if p else {})} for o in objects for p in props]
    c = {"name": op, "feature": "op.%s.%s" % (area, op), "driver": "./oracle.py:run", "tolerance": {"abs": 2e-6, "rel": 2e-6},
         "case": {"shapes": "./shapes.json", **more}, "cases": cases}
    if sweep:
        c["sweep"] = sweep
    CHECKS.append(c)


check("select_all", POINTS + CURVES + NONE + TWO + [[soft("hair", 3)]], [{"action": a} for a in ("TOGGLE", "SELECT", "DESELECT", "INVERT")])
check("select_random", POINTS + CURVES + NONE + [[soft("hair", 3)], [plain("loops")]], [{"seed": 3}, {"seed": -5, "probability": 0.2}])
check("select_ends", POINTS + NONE + ALL + [[soft("hair", 4)]], [{}, {"amount_start": 2, "amount_end": 0}, {"amount_start": 1, "amount_end": 2}])
check("select_linked", SPARSE + NONE + [[soft("hair", 5)]] + TWO[:1])
check("select_more", SPARSE + POINTS + [[soft("loops", 6)], [soft("hair", 7)]])
check("select_less", DENSE + POINTS + [[soft("loops", 8)], [soft("hair", 9)]])
check("set_selection_domain", POINTS + CURVES + DENSE + [[soft("loops", 10)]], [{"domain": "POINT"}, {"domain": "CURVE"}])
check("duplicate", POINTS + CURVES + SPARSE + DENSE + ALL + TWO)
check("split", POINTS + SPARSE + DENSE + ALL)
check("delete", POINTS + CURVES + SPARSE + DENSE + TWO)
check("separate", POINTS + CURVES + SPARSE + DENSE + TWO[:1])
check("extrude", POINTS + SPARSE + DENSE + [[soft("hair", 15)], [plain("loops")]])
check("tilt_clear", POINTS + CURVES + ALL)
check("cyclic_toggle", POINTS + CURVES + SPARSE + ALL)
check("curve_type_set", CURVES + SPARSE + ALL, [{}, {"use_handles": True}], sweep=["type"], forget_unused=True)
check("switch_direction", CURVES + SPARSE + ALL)
check("subdivide", POINTS + DENSE + ALL, [{}, {"number_cuts": 3}])
check("handle_type_set", [[picked("bezier", 2)], [picked("mixed", 3)], [whole("mixed", 4)], [plain("bezier")]], sweep=["type"])
PLACE = [{}, {"radius": 2.5, "location": [1, 2, -3], "rotation": [0.3, -0.7, 1.1]}, {"radius": 0.5, "scale": [1, 2, 3], "location": [0, 0, 1]}]
MOVED = [0.8, -0.36, 0.48, 1.5, 0.6, 0.48, -0.64, -0.5, 0, 0.8, 0.6, 2, 0, 0, 0, 1]
for op in ("add_circle", "add_bezier"):
    check(op, [[picked("mixed", 5)], [whole("hair", 6)], [picked("loops", 7, matrix=MOVED)]], PLACE)

SIDE = 7


def ground(name, bend, uv=True, **more):
    """A bumpy sheet of quads and triangles with a UV map that is turned and stretched."""
    r = random.Random(5)
    lift = [[r.uniform(-bend, bend) for _ in range(SIDE)] for _ in range(SIDE)]
    verts = [[round(x - 3 + 0.1 * lift[y][x], 4), round(y - 3 + 0.2 * lift[x][y], 4), round(lift[y][x], 4)] for y in range(SIDE) for x in range(SIDE)]
    faces = []
    for y in range(SIDE - 1):
        for x in range(SIDE - 1):
            a = y * SIDE + x
            quad = [a, a + 1, a + 1 + SIDE, a + SIDE]
            faces += [quad] if (x + y) % 3 else [quad[:3], [quad[0], quad[2], quad[3]]]
    flat = [[round(0.1 + (i % SIDE) * 0.12 + (i // SIDE) * 0.01, 4), round(0.05 + (i // SIDE) * 0.13, 4)] for i in range(SIDE * SIDE)]
    m = {"name": name, "verts": verts, "faces": faces, **more}
    if uv:
        m["uv"] = [flat[v] for f in faces for v in f]
    return m


GROUND = [ground("Ground", 0.4, matrix=MOVED)]
ROOTED = {"surface": "Ground", "data": {"surface_uv_map": "UVMap"}}
check("snap_curves_to_surface", [[picked("hair", 1, **ROOTED)], [picked("mixed", 2, matrix=[0.5, 0, 0, 1, 0, 2, 0, -1, 0, 0, 1, 0.5, 0, 0, 0, 1], **ROOTED)]],
      sweep=["attach_mode"], meshes=GROUND, mode="OBJECT")
check("snap_curves_to_surface", [[picked("loops", 3, surface="Ground")], [picked("hair", 4, **ROOTED), picked("bezier", 5, name="Other", **ROOTED)]],
      meshes=GROUND, mode="SCULPT_CURVES")
check("curves_random_add", [[]], [{}, {"location": [1, 2, 3], "rotation": [0.1, 0.2, 0.3]}], area="object", mode="OBJECT")

check("surface_set", [[picked("hair", 1)], [picked("mixed", 2, matrix=[0.5, 0, 0, 1, 0, 2, 0, -1, 0, 0, 1, 0.5, 0, 0, 0, 1]), picked("loops", 3, name="Other")]],
      meshes=GROUND, active="Ground", mode="OBJECT", show=True)
check("surface_set", [[picked("bezier", 4, matrix=MOVED)]], meshes=[ground("Ground", 0.2, uv=False)], active="Ground", mode="OBJECT")
check("sculptmode_toggle", [[picked("hair", 1)]], mode="OBJECT")
check("sculptmode_toggle", [[picked("hair", 1)]], mode="SCULPT_CURVES")
SOFT = [{}, {"seed": 5, "constant_per_curve": False}, {"seed": -2, "partial": True}, {"partial": True, "constant_per_curve": False, "min": 0.4}, {"probability": 0.9}]
check("select_random", [[plain("hair")], [picked("loops", 1)], [whole("mixed", 2)], [soft("hair", 3)], NONE[0], [plain("bezier", data={"selection_domain": "CURVE"})]],
      SOFT, area="sculpt_curves", mode="SCULPT_CURVES")


def with_active(name, base, **more):
    return [{**base, "active_attribute": name, **more}]


VALUES = {"radius": {"value_float": 0.25}, "number": {"value_int": -7}, "shade": {"value_color": [0.1, 0.2, 0.3, 0.4]}, "surface_uv_coordinate": {"value_float_vector_2d": [0.5, -2]},
          "position": {"value_float_vector_3d": [1, 2, 3]}, "handle_type_left": {"value_int": 9}, "resolution": {"value_int": -4}, "cyclic": {"value_bool": True}}
EXTRA = {"resolution": ["CURVE", "INT", 6], "number": ["CURVE", "FLOAT", 0.5]}
for name, props in VALUES.items():
    for i, base in enumerate((picked("mixed", 40), whole("mixed", 41), plain("mixed"))):
        base = {**base, "attributes": {**base.get("attributes", {}), **({"resolution": EXTRA["resolution"]} if name == "resolution" else {})}}
        objects = with_active(name, base)
        if i == 0:
            other = picked("loops", 42, name="Other")
            objects.append({**other, "attributes": {**other["attributes"], "number": EXTRA["number"]}} if name == "number" else other)
        check("attribute_set", [objects], [props])
merged = {}
for c in CHECKS:
    key = json.dumps({k: v for k, v in c.items() if k != "cases"})
    merged.setdefault(key, {**c, "cases": []})["cases"] += c["cases"]
CHECKS = list(merged.values())

with open(os.path.join(HERE, "shapes.json"), "w") as f:
    f.write("{\n" + ",\n".join('"%s": %s' % (k, json.dumps(v)) for k, v in SHAPES.items()) + "\n}\n")
with open(os.path.join(HERE, "parity.json"), "w") as f:
    f.write('{"port": {"entry": "hair.checks.main"}, "checks": [\n')
    f.write(",\n".join(json.dumps({k: v for k, v in c.items() if k != "cases"})[:-1] + ', "cases": [\n  ' + ",\n  ".join(json.dumps(x) for x in c["cases"]) + "\n]}" for c in CHECKS))
    f.write("\n]}\n")
