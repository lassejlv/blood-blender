# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes shapes.json and parity.json: python3 pkg/hair/parity.py"""
import json
import math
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


def lawn():
    """A patch of hair that stands up, a little bent."""
    r = random.Random(3)
    sizes = [r.choice([4, 6, 8]) for _ in range(25)]
    positions = []
    for i, n in enumerate(sizes):
        x, y = (i % 5) * 0.4 - 0.8 + r.uniform(-0.1, 0.1), (i // 5) * 0.4 - 0.8 + r.uniform(-0.1, 0.1)
        bend = (r.uniform(-0.05, 0.05), r.uniform(-0.05, 0.05))
        for k in range(n):
            t = k / (n - 1)
            positions.append([round(x + bend[0] * k * k * t, 4), round(y + bend[1] * k * k * t, 4), round(1.7 * t, 4)])
    return {"sizes": sizes, "positions": positions, "types": ["CATMULL_ROM"] * 25, "attributes": {"radius": ["POINT", "FLOAT", 0.02], "number": ["POINT", "INT", list(range(sum(sizes)))]}}


SHAPES["lawn"] = lawn()
MIDDLE = (787, 477)


def drag(*places):
    return [[MIDDLE[0] + x, MIDDLE[1] + y] for x, y in places]


ACROSS = drag((-150, 20), (-110, 25), (-60, 30), (-10, 35), (60, 30))
SHORT = drag((40, -20), (55, 0), (62, 25))
HALF = {".selection": ["POINT", "FLOAT", [round(random.Random(i).random() if i % 5 else 0, 3) for i in range(sum(SHAPES["lawn"]["sizes"]))]]}
SOME = {".selection": ["CURVE", "BOOLEAN", [i % 4 != 1 for i in range(25)]]}
GRASS = plain("lawn")
STROKES = [
    {"objects": [GRASS], "view": "front", "stroke": ACROSS},
    {"objects": [GRASS], "view": "side", "stroke": SHORT, "brush": {"size": 160, "strength": 0.6}},
    {"objects": [GRASS], "view": "front", "stroke": ACROSS, "brush": {"falloff_shape": "PROJECTED", "size": 140}},
    {"objects": [plain("lawn", matrix=MOVED)], "view": "deep", "stroke": ACROSS, "brush": {"size": 180, "strength": 0.8}},
    {"objects": [plain("lawn", matrix=MOVED)], "view": "deep", "stroke": SHORT, "brush": {"size": 220, "falloff_shape": "PROJECTED", "curve_distance_falloff_preset": "SHARP"}},
    {"objects": [{**GRASS, "attributes": HALF}], "view": "side", "stroke": ACROSS, "brush": {"size": 150}},
    {"objects": [{**GRASS, "attributes": SOME, "data": {"selection_domain": "CURVE"}}], "view": "front", "stroke": SHORT, "brush": {"size": 200}},
    {"objects": [plain("lawn", data={"use_mirror_x": True, "use_mirror_y": True})], "view": "side", "stroke": SHORT, "brush": {"size": 120}},
    {"objects": [plain("lawn", data={"use_mirror_x": True})], "view": "front", "stroke": SHORT, "brush": {"size": 120, "falloff_shape": "PROJECTED"}},
]


def brush(name, more=(), **settings):
    """The line under the mouse starts and ends 20 units away, where numbers of 32 bits are 2e-6 apart, and a stroke adds up several."""
    cases = [{**c, "brush": {**c.get("brush", {}), **settings}} if settings else c for c in STROKES] + list(more)
    CHECKS.append({"name": "brush " + name.lower(), "feature": "brush.curves_sculpt." + name, "driver": "./window.py:run", "tolerance": {"abs": 2e-5, "rel": 2e-5},
                   "case": {"shapes": "./shapes.json", "views": "./views.json", "mode": "SCULPT_CURVES"}, "cases": cases})


def turned(settings, *which, **more):
    return [{**STROKES[k], "brush": {**STROKES[k].get("brush", {}), **settings}, **more} for k in which]


for name in ("COMB", "SNAKE_HOOK", "DELETE"):
    brush(name)
brush("SMOOTH", [{**STROKES[0], "stroke": ACROSS * 4}])
brush("PINCH", turned({"direction": "SUBTRACT"}, 0, 2) + turned({}, 1, toggle="INVERT"))
brush("SELECTION_PAINT", turned({"direction": "SUBTRACT"}, 1, 5, 6) + turned({}, 2, toggle="INVERT") + turned({}, 5, toggle="SMOOTH"))
UNIFORM = {"settings": {"use_uniform_scale": True}}
brush("GROW_SHRINK", turned({"direction": "SUBTRACT"}, 0, 2, 3, 7) + turned(UNIFORM, 1, 2) + turned({**UNIFORM, "direction": "SUBTRACT"}, 0, 4) +
      turned({"direction": "SUBTRACT", "settings": {"minimum_length": 1.6}}, 0) + turned({}, 1, toggle="INVERT"))
# With less than full strength chance decides, and it hangs on the last bit of a distance.
brush("CUT", strength=1)


def rooted(k, spec=None, uv=True, **more):
    """A stroke over hair that stands on the ground."""
    c = {**STROKES[k], **more}
    first = c["objects"][0]
    matrix = first.get("matrix")
    data = {**first.get("data", {}), "surface_uv_map": "UVMap", **(spec or {})}
    return {**c, "objects": [{**first, "surface": "Ground", "data": data}], "meshes": [ground("Ground", 0.25, **({"matrix": matrix} if matrix else {}))],
            "before": [["curves.snap_curves_to_surface", {}]]}


HIT = {"use_sculpt_collision": True, "surface_collision_distance": 0.02}
DOWN = drag((20, 40), (25, -20), (30, -90), (30, -150), (35, -190))
brush("PUFF", [])
CHECKS[-1]["cases"] = [rooted(k, stroke=STROKES[k]["stroke"] * 4) for k in range(9)] + [rooted(1, HIT)]
brush("SLIDE", [])
LOW = drag((-90, -150), (-60, -140), (-20, -120), (30, -110))
CHECKS[-1]["cases"] = [rooted(k, stroke=LOW, brush={**STROKES[k].get("brush", {}), "size": 260}) for k in range(9)]
for name in ("COMB", "PINCH"):
    brush(name)
    CHECKS[-1]["cases"] = [rooted(k, HIT, stroke=DOWN, brush={**STROKES[k].get("brush", {}), "size": 200}) for k in (0, 1, 2, 7)]


def twister(n):
    """The first number of std::mt19937 that starts with n."""
    x = [n]
    for i in range(1, 398):
        x.append((1812433253 * (x[-1] ^ x[-1] >> 30) + i) & 0xffffffff)
    y = x[0] & 0x80000000 | x[1] & 0x7fffffff
    z = x[397] ^ y >> 1 ^ (0x9908b0df if y & 1 else 0)
    z ^= z >> 11
    z ^= z << 7 & 0x9d2c5680
    z ^= z << 15 & 0xefc60000
    return z ^ z >> 18


assert twister(5489) == 3499211612


def growing(k, random, settings, **more):
    c = rooted(k, **more)
    return {**c, "brush": {**c.get("brush", {}), "settings": settings}, "random": random, "seed": twister(random)}


def one_triangle(c, size):
    """The ground is a single triangle: with more, Blender visits them in the order of a search tree."""
    m = {**c["meshes"][0], "verts": [[-size, -size, 0.05], [size, -size, 0], [0, size, 0.1]], "faces": [[0, 1, 2]], "uv": [[0.1, 0.1], [0.9, 0.2], [0.4, 0.9]]}
    return {**c, "meshes": [m]}


ALIKE = {"use_length_interpolate": True, "use_radius_interpolate": True, "use_shape_interpolate": True, "use_point_count_interpolate": True}
SPOTS = drag((-60, -150), (30, -130), (120, -160))
CIRCLE = {"falloff_shape": "PROJECTED", "size": 240}
RES = {"resolution": ["CURVE", "INT", [3 + i % 9 for i in range(25)]]}
brush("ADD", [])
CHECKS[-1]["cases"] = [growing(k, 1, {}, stroke=SPOTS) for k in (0, 1, 3, 7)] + [growing(k, 1, ALIKE, stroke=SPOTS) for k in (0, 1, 3, 5, 6)] + [
    growing(0, 2, {"add_amount": 12, "curve_radius": 0.03, "points_per_curve": 5}, stroke=SPOTS, brush=CIRCLE),
    growing(1, 3, {**ALIKE, "add_amount": 20}, stroke=SPOTS, brush={**CIRCLE, "use_frontface": True}),
    growing(7, 4, {"add_amount": 7, "curve_length": 1.5}, stroke=SPOTS, brush=CIRCLE),
    growing(0, 5, {"use_shape_interpolate": True, "add_amount": 9}, stroke=SPOTS, brush=CIRCLE, objects=[plain("lawn", attributes=RES)]),
    one_triangle(growing(0, 6, {"add_amount": 15}, stroke=SPOTS, brush={"size": 200}), 3),
    one_triangle(growing(1, 7, {"add_amount": 15}, stroke=SPOTS, brush={"size": 500}), 0.9),
    one_triangle(growing(7, 8, {**ALIKE, "add_amount": 6}, stroke=SPOTS, brush={"size": 160, "use_frontface": True}), 3)]
brush("DENSITY", [])
WIDE = {**CIRCLE, "strength": 0.8}
CHECKS[-1]["cases"] = [growing(k, 10 + k, {**ALIKE, "minimum_distance": 0.12}, stroke=SPOTS, brush=WIDE) for k in (0, 1, 3, 5, 6, 7)] + [
    growing(1, 20, {"density_mode": "ADD", "minimum_distance": 0.05, "density_add_attempts": 40}, stroke=SPOTS, brush=WIDE),
    growing(1, 21, {"density_mode": "REMOVE", "minimum_distance": 0.6}, stroke=SPOTS, brush=WIDE),
    growing(0, 22, {"density_mode": "REMOVE", "minimum_distance": 0.5}, stroke=SPOTS, brush={"size": 300}),
    growing(7, 23, {"density_mode": "REMOVE", "minimum_distance": 0.6}, stroke=SPOTS, brush={"size": 260, "strength": 0.7}),
    growing(1, 24, {"minimum_distance": 0.7}, stroke=SPOTS, brush={"size": 400}),
    growing(1, 25, {"density_mode": "ADD", "minimum_distance": 0.6}, stroke=SPOTS, brush={"size": 300}, toggle="INVERT"),
    one_triangle(growing(0, 26, {"density_mode": "ADD", "minimum_distance": 0.1}, stroke=SPOTS, brush={"size": 240}), 3),
    one_triangle(growing(1, 27, {**ALIKE, "minimum_distance": 0.15}, stroke=SPOTS, brush={"size": 300, "strength": 0.6}), 3)]


def by_mouse(op, cases, area="sculpt_curves", mode="SCULPT_CURVES"):
    CHECKS.append({"name": op, "feature": "op.%s.%s" % (area, op), "driver": "./window.py:run", "tolerance": {"abs": 2e-5, "rel": 2e-5},
                   "case": {"shapes": "./shapes.json", "views": "./views.json", "mode": mode}, "cases": cases})


by_mouse("brush_stroke", [{**STROKES[0], "tool": "COMB"}, {**STROKES[4], "tool": "SMOOTH"}, {**STROKES[5], "tool": "SELECTION_PAINT", "toggle": "SMOOTH"},
                          {**STROKES[1], "tool": "PINCH", "toggle": "INVERT"}, {**STROKES[2], "tool": "COMB", "toggle": "SMOOTH"}, {**rooted(3), "tool": "PUFF"}])
FEW = {".selection": ["POINT", "BOOLEAN", points("lawn", 50, 0.06)]}
MOST = {".selection": ["POINT", "BOOLEAN", points("lawn", 51, 0.9)]}
RIGHT, LEFT = drag((0, 0), (20, 0), (45, 3)), drag((0, 0), (-15, 0), (-38, 3))
by_mouse("select_grow", [{"objects": [{**GRASS, "attributes": a}], "view": v, "stroke": s} for a in (FEW, MOST) for v in ("front", "deep") for s in (RIGHT, LEFT)] +
         [{"objects": [{**GRASS, "attributes": SOME, "data": {"selection_domain": "CURVE"}}], "view": "side", "stroke": s} for s in (RIGHT, LEFT)] +
         [{"objects": [plain("lawn", attributes=FEW, matrix=MOVED)], "view": "side", "stroke": RIGHT}])
by_mouse("min_distance_edit", [{**rooted(3, stroke=drag((0, 0), (30, 0), (x, 10))), "tool": "DENSITY", "brush": {"settings": {"minimum_distance": d}}}
                               for x, d in ((90, 0.1), (-170, 0.3), (240, 0.02))])
PICKS = [drag(p) for p in ((-60, 60), (150, 10), (10, -100), (-200, 90))]
# Where both find no curve close enough to the mouse.
MISSES = [("bezier", PICKS[0]), ("bezier", PICKS[3]), ("loops", PICKS[0])]
by_mouse("select_linked_pick", [{"objects": [o], "view": v, "stroke": p, "props": {"deselect": d}} for o, v, d in (
    (picked("lawn", 60, 0.3), "front", False), (picked("mixed", 61, 0.5), "side", True), (picked("bezier", 62, 0.3), "deep", False), (whole("mixed", 63), "side", False),
    (plain("loops"), "front", True)) for p in PICKS if (o["shape"], p) not in MISSES], area="curves", mode="EDIT")


def line(kind, count, seed, noise=0.0):
    """A drawn line, as Draw takes it."""
    r = random.Random(seed)
    out = []
    for i in range(count):
        t = i / (count - 1)
        if kind == "wave":
            p = [3 * t - 1.5, math.sin(6 * t), 0.4 * math.cos(9 * t)]
        elif kind == "ring":
            p = [math.cos(6.2 * t), 0.7 * math.sin(6.2 * t), 0.2 * math.sin(12.4 * t)]
        elif kind == "zigzag":
            p = [2 * t, abs((4 * t) % 2 - 1), 0.3 * t]
        else:
            p = [t * 2, 0, 0]
        out.append({"mouse": [round(100 * p[0]), round(100 * p[1])], "location": [round(x + r.uniform(-noise, noise), 5) for x in p],
                    "pressure": round(0.3 + 0.7 * abs(math.sin(5 * t)), 4)})
    return out


# After a line that is not closed, Blender leaves "cyclic" of the new curve as the memory was, so these curves are without it.
SHAPES["arcs"] = shape([3, 4], ["BEZIER"] * 2)
LINES = [line("wave", 40, 1), line("wave", 70, 2, 0.03), line("ring", 50, 3), line("ring", 33, 4, 0.02), line("zigzag", 61, 5), line("zigzag", 50, 6, 0.01),
         line("straight", 12, 7), line("wave", 2, 8), line("wave", 3, 9), line("wave", 5, 10)]
PRESSED = {"use_pressure_radius": True, "radius_min": 0.02, "radius_max": 0.3}
WAYS = [{}, {"use_cyclic": False}, {"use_cyclic": False, "fit_method": "SPLIT"}, {"fit_method": "SPLIT", "corner_angle": 3.1415927}, {"use_cyclic": False, "corner_angle": 0.6}, {"bezier_as_nurbs": True},
        {"bezier_as_nurbs": True, "use_cyclic": False}]
def shut(way, stroke, name):
    return name if way.get("use_cyclic", True) and len(stroke) > 2 else "arcs"


DRAWN = [{"objects": [o], "props": {"error_threshold": e, "stroke": s, **w}, "paint": q} for i, s in enumerate(LINES) for j, w in enumerate(WAYS)
         for o, q in [((plain(shut(w, s, "bezier")), whole("hair", 70, matrix=MOVED), picked(shut(w, s, "mixed"), 71))[(i + j) % 3], (PRESSED, {})[(i + j // 2) % 2])] for e in ((0.02, 0.1) if len(s) > 12 else (0.05,))
         if len(s) > 2 or "fit_method" in w]  # For a line of two points, Refit reads memory that was never set.
POLYS = [{"objects": [o], "props": {"stroke": s, **w}, "paint": {"curve_type": "POLY", **q}} for o in (plain("hair"), picked("mixed", 72, matrix=MOVED)) for s in LINES[1:4:2] for w in ({}, {"use_cyclic": False, "is_curve_2d": True}) for q in ({}, PRESSED)]
CHECKS.append({"name": "draw", "feature": "op.curves.draw", "driver": "./oracle.py:run", "tolerance": {"abs": 2e-5, "rel": 2e-5}, "case": {"shapes": "./shapes.json", "forget_unused": True}, "cases": DRAWN + POLYS})
CURL = drag(*[(round(-120 + 6 * i), round(70 * math.sin(i / 6))) for i in range(40)])
LOOP = drag(*[(round(90 * math.cos(i / 6)), round(70 * math.sin(i / 6))) for i in range(38)])
by_mouse("draw", [{"objects": [o], "view": v, "stroke": s, "cursor": [0.3, -0.2, 0.5], "paint": {"depth_mode": "CURSOR", **q}} for o, v, s, q in (
    (plain("arcs"), "front", CURL, {}), (plain("hair", matrix=MOVED), "deep", CURL, {"radius_taper_start": 0.3, "radius_taper_end": 0.2, "radius_max": 0.4}), (plain("hair"), "side", LOOP, {"error_threshold": 3}),
    (plain("hair", matrix=MOVED), "side", LOOP, {"curve_type": "POLY"}), (plain("arcs"), "deep", CURL, {"fit_method": "SPLIT", "use_corners_detect": False}))], area="curves", mode="EDIT")
CHECKS[-1]["name"] = "draw_by_mouse"
PEN = {"extrude_point": True, "move_segment": True, "select_point": True, "move_point": True, "extrude_handle": "VECTOR"}
SOFT = {**PEN, "extrude_handle": "AUTO", "size": 0.2}
ONLY = {"extrude_point": True, "extrude_handle": "VECTOR"}
KNIFE = {"insert_point": True, "delete_point": True}


def on(shape, i, view, matrix=None):
    """Where a point of a shape is in a view, from the lower left corner."""
    with open(os.path.join(HERE, "views.json")) as f:
        v = json.load(f)[view]
    p = SHAPES[shape]["positions"][i] + [1]
    for m in filter(None, (matrix, v["view"], v["window"])):
        p = [sum(m[r * 4 + k] * p[k] for k in range(4)) for r in range(4)]
    return [round(v["width"] / 2 * (1 + p[0] / p[3])), round(v["height"] / 2 * (1 + p[1] / p[3]))]


def pull(at, *steps):
    return [at] + [[at[0] + x, at[1] + y] for x, y in steps]


def between(a, b):
    return [round((x + y) / 2) for x, y in zip(a, b)]


def one(shape, i, **more):
    """A shape with one point selected, and no handles."""
    n = sum(SHAPES[shape]["sizes"])
    a = {".selection": ["POINT", "BOOLEAN", [k == i for k in range(n)]]}
    if "BEZIER" in SHAPES[shape]["types"]:
        a.update({name: ["POINT", "BOOLEAN", [False] * n] for name in (".selection_handle_left", ".selection_handle_right")})
    return {"name": "Hair", "shape": shape, "attributes": a, **more}


FAR = [[30, 30], [400, 500]]
PENS = []
for view in ("front", "side", "deep"):
    for at in FAR:
        for props in (PEN, SOFT, ONLY):
            PENS.append({"objects": [one("arcs", 2)], "view": view, "stroke": pull(at, (10, 5), (40, 25)), "props": props})
        PENS.append({"objects": [one("hair", 4, matrix=MOVED)], "view": view, "stroke": pull(at, (30, -10)), "props": PEN})
    for shape, i in (("bezier", 6), ("mixed", 8), ("arcs", 4), ("hair", 9)):
        for props, steps in ((PEN, [(8, 3), (30, 20)]), (SOFT, []), (KNIFE, []), (ONLY, [(25, -30)])):
            PENS.append({"objects": [one(shape, i)], "view": view, "stroke": pull(on(shape, i, view), *steps), "props": props})
        edge = between(on(shape, i, view), on(shape, i + 1, view))
        for props, steps in ((PEN, [(5, 5), (20, 35)]), (KNIFE, [])):
            PENS.append({"objects": [picked(shape, 80 + i, 0.2)], "view": view, "stroke": pull(edge, *steps), "props": props})
    PENS.append({"objects": [one("arcs", 0, matrix=MOVED)], "view": view, "stroke": pull(on("arcs", 2, view, MOVED), (12, 40)), "props": PEN})
    PENS.append({"objects": [one("arcs", 0), one("hair", 4, name="Other", matrix=MOVED)], "view": view, "stroke": pull(FAR[1], (12, 40)), "props": PEN})
for keys in (["LEFT_CTRL"], ["LEFT_ALT"], ["LEFT_SHIFT"]):
    PENS.append({"objects": [one("arcs", 2)], "view": "side", "stroke": pull(FAR[1], (12, 5), (40, 30)), "props": PEN, "keys": keys})
    PENS.append({"objects": [one("arcs", 4)], "view": "deep", "stroke": pull(on("arcs", 4, "deep"), (12, 5), (40, 30)), "props": PEN, "keys": keys})
by_mouse("pen", PENS, area="curves", mode="EDIT")
CHECKS[-1]["case"]["forget_unused"] = True
# From edit to sculpt mode Blender forgets the other objects in edit mode. The port takes them out.
for name, mode, others in (("EDIT_CURVES", "EDIT", ("OBJECT", "SCULPT_CURVES")), ("SCULPT_CURVES", "SCULPT_CURVES", ("OBJECT", "EDIT"))):
    CHECKS.append({"name": name, "feature": "mode." + name, "driver": "./oracle.py:run", "tolerance": {"abs": 2e-6, "rel": 2e-6}, "case": {"shapes": "./shapes.json", "run": "object.mode_set"},
                   "cases": [{"objects": o, "mode": was, "props": {"mode": mode}} for was in others for o in POINTS + CURVES[:1] + NONE + (TWO if was == "OBJECT" else [])]})
TO, FROM = "convert_to_particle_system", "convert_from_particle_system"
BUMPS, MOVED_BUMPS = ground("Ground", 0.25), ground("Ground", 0.25, matrix=MOVED)
TURNED = [-1, 0, 0, 0.1, 0, -1, 0, -0.05, 0, 0, 1, 0.02, 0, 0, 0, 1]


def particles(op, cases):
    CHECKS.append({"name": op, "feature": "op.curves." + op, "driver": "./oracle.py:particles", "tolerance": {"abs": 2e-5, "rel": 2e-5}, "case": {"shapes": "./shapes.json", "ops": [op]}, "cases": cases})


def standing(shape, name="Hair", **more):
    return {"name": name, "shape": shape, "surface": "Ground", **more}


# A root whose nearest place on the ground is an edge may go to the face on either side, so the hair stays close to it.
STANDING = [([standing(s, **q)], m) for s in ("hair", "lawn", "bezier", "mixed") for q, m in (({}, BUMPS), ({"matrix": MOVED}, MOVED_BUMPS), ({"matrix": TURNED}, BUMPS))]
STANDING.append(([standing("hair"), standing("loops", "Other")], BUMPS))
particles(TO, [{"objects": o, "meshes": [m], "ops": ops} for o, m in STANDING for ops in ([TO], [TO, TO])])
GROWN = [{"count": 30, "hair_length": 1.5}, {"count": 12, "hair_step": 8, "display_step": 4, "hair_length": 0.7, "length_random": 0.6}, {"count": 9, "use_hair_bspline": True, "display_step": 3, "brownian_factor": 0.4},
         {"count": 5, "child_type": "SIMPLE", "child_percent": 6, "hair_length": 1.1}, {"count": 5, "child_type": "SIMPLE", "child_percent": 6, "use_parent_particles": True}, {"count": 8, "child_type": "INTERPOLATED", "child_percent": 4, "clump_factor": 0.5}]
particles(FROM, [{"meshes": [m], "grow": g} for m in (BUMPS, MOVED_BUMPS) for g in GROWN] + [{"objects": o, "meshes": [m], "ops": [TO, FROM]} for o, m in STANDING])
merged = {}
for c in CHECKS:
    key = json.dumps({k: v for k, v in c.items() if k != "cases"})
    merged.setdefault(key, {**c, "cases": []})["cases"] += c["cases"]
CHECKS = list(merged.values())

with open(os.path.join(HERE, "shapes.json"), "w") as f:
    f.write("{\n" + ",\n".join('"%s": %s' % (k, json.dumps(v)) for k, v in SHAPES.items()) + "\n}\n")


def write(folder, entry, checks):
    with open(os.path.join(HERE, folder, "parity.json"), "w") as f:
        f.write('{"port": {"entry": "%s"}, "checks": [\n' % entry)
        f.write(",\n".join(json.dumps({k: v for k, v in c.items() if k != "cases"})[:-1] + ', "cases": [\n  ' + ",\n  ".join(json.dumps(x) for x in c["cases"]) + "\n]}" for c in checks))
        f.write("\n]}\n")


BENDS = [{"deform_method": "BEND", "deform_axis": "Y", "angle": 1.2}, {"deform_method": "TWIST", "deform_axis": "Z", "angle": 0.9}]
EMPTY = [{"meshes": [m]} for m in (BUMPS, MOVED_BUMPS, ground("Ground", 0.25, uv=False))] + [{"meshes": [BUMPS], "times": 2}]
EMPTY += [{"meshes": [m], "hair": h, "bend": b} for m in (BUMPS, MOVED_BUMPS) for h in ("hair", "lawn") for b in BENDS]
write("", "hair.checks.main", CHECKS)
write("../hair_check", "hair_check.main", [{"name": "curves_empty_hair_add", "feature": "op.object.curves_empty_hair_add", "driver": "./../hair/oracle.py:empty", "tolerance": {"abs": 2e-5, "rel": 2e-5},
                                            "case": {"shapes": "./../hair/shapes.json"}, "cases": EMPTY}])
