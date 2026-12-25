# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes parity.json: the questions of the checks. Run it with Python after changing it."""
import copy
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SHOT = "./shots/floor_0001.png"
VIEW = [-0.25, 1.25, -0.2, 1.2]
ALL = dict(select_left_handle=True, select_control_point=True, select_right_handle=True)


def point(x, y, type="AUTO", weight=0.0, arm=(0.05, 0.02), right=None, **more):
    return dict(co=[x, y], handle_left=[round(x - arm[0], 5), round(y - arm[1], 5)], handle_right=[round(x + arm[0], 5), round(y + arm[1], 5)], weight=weight, handle_left_type=type, handle_right_type=right or type, **more)


def blob():
    """A closed spline with every type of handle."""
    return {"use_cyclic": True, "points": [
        point(0.7, 0.5, "AUTO", 0.05), point(0.6, 0.72, "ALIGNED_DOUBLESIDE", 0.02, (0.06, -0.01)), point(0.35, 0.75, "FREE", 0.0, (0.03, -0.04)),
        point(0.2, 0.45, "VECTOR", 0.03), point(0.45, 0.25, "ALIGNED", 0.04, (-0.07, 0.01))]}


def line():
    return {"use_cyclic": False, "points": [
        point(0.1, 0.1, "FREE", 0.02), point(0.3, 0.12, "AUTO", 0.04), point(0.55, 0.08, "VECTOR"), point(0.85, 0.2, "ALIGNED_DOUBLESIDE", 0.01, (0.04, 0.05))]}


def second():
    return {"use_cyclic": True, "points": [point(0.8, 0.8), point(0.95, 0.8), point(0.9, 0.95, "FREE")]}


def mask(on=(), active=(-1, -1), feather=(), keys=None, handles=(), **second_layer):
    """Two layers, with what is selected: (spline, point) of the first layer, or (layer, spline, point)."""
    layers = [{"splines": [blob(), line()], "active": list(active)}, {"splines": [second()], **second_layer}]
    at = lambda q: layers[0 if len(q) == 2 else q[0]]["splines"][q[-2]]["points"][q[-1]]
    for q in on:
        at(q).update(ALL)
    for *q, side in handles:
        at(q)["select_%s_handle" % side] = True
    for *q, rows in feather:
        at(q)["feather"] = rows
    out = {"layers": layers}
    if keys:
        out["keys"] = keys
    return out


KEYS = [[1, 0, 0], [5, 0.1, 0.05, 1], [9, 0.05, -0.1, 1], [14, 0, 0.02]]
FEATHER = [(0, 1, [[0.2, 0.9, False], [0.7, 0.6, True]]), (0, 3, [[0.5, 0.7, False]]), (1, 0, [[0.3, 0.5, True]])]
WHOLE_BLOB = [(0, i) for i in range(5)]
CLIP = {"file": SHOT, "tracks": {"Track": {"markers": [[1, 0.3, 0.4, 0], [6, 0.42, 0.47, 0]]}, "Other": {"markers": [[1, 0.7, 0.4, 0], [4, 0.6, 0.6, 0]]}},
        "planes": {"Plane": [[1, [[0.2, 0.2], [0.8, 0.25], [0.75, 0.8], [0.25, 0.7]]], [6, [[0.25, 0.2], [0.85, 0.3], [0.7, 0.85], [0.3, 0.75]]]]}}
# Blender works handles out several times, and each time rounds.
checks = []


def check(name, *cases, tolerance=(1e-6, 1e-6), driver="masks", **more):
    cases = [{"clip": {"file": SHOT}, **c} for c in cases]
    checks.append({"name": name.split(".", 1)[1], "driver": "./oracle.py:" + driver, "feature": "op." + name, "tolerance": {"abs": tolerance[0], "rel": tolerance[1]}, **more, "cases": list(cases)})


def each(prop, values, *cases):
    return [{**c, "props": {**c.get("props", {}), prop: v}} for v in values for c in cases]


def spline_track(m, spline, *track, layer=0):
    m = copy.deepcopy(m)
    for p in m["layers"][layer]["splines"][spline]["points"]:
        p["track"] = list(track)
    return m


check("mask.new", {}, {"props": {"name": "Shape"}}, {"mask": mask(), "props": {"name": "mask"}})
check("mask.layer_new", {"mask": mask()}, {"mask": mask(), "props": {"name": "MaskLayer"}}, {"mask": {"layers": []}, "props": {"name": "Sky"}})
check("mask.layer_remove", {"mask": mask()}, {"mask": mask(), "layer": 1})
check("mask.layer_move", {"mask": mask(), "layer": 1, "props": {"direction": "UP"}}, {"mask": mask(), "props": {"direction": "DOWN"}}, {"mask": mask(), "props": {"direction": "UP"}}, {"mask": mask(), "layer": 1, "props": {"direction": "DOWN"}})
check("mask.cyclic_toggle", {"mask": mask([(0, 1)])}, {"mask": mask([(0, 1), (1, 0), (1, 0, 0)])}, {"mask": mask(handles=[(1, 2, "left")])}, {"mask": mask([(1, 0, 0)], hide_select=True)})
check("mask.delete", {"mask": mask([(0, 1), (0, 2)], (0, 3), FEATHER, KEYS), "frame": 5}, {"mask": mask(WHOLE_BLOB + [(1, 1)], (1, 2), FEATHER, KEYS)},
      {"mask": mask(WHOLE_BLOB, (0, 0), [], KEYS)}, {"mask": mask(WHOLE_BLOB + [(1, i) for i in range(4)] + [(1, 0, i) for i in range(3)], (0, 2), [], KEYS)}, {"mask": mask(handles=[(1, 3, "right")], active=(1, 3))}, {"mask": mask([(1, 0, 1)], hide=True)})
check("mask.switch_direction", {"mask": mask([(0, 1)], (0, 1), FEATHER, KEYS)}, {"mask": mask([(1, 1)], (1, 1), FEATHER)}, {"mask": mask([(0, 1), (1, 0, 0)], (0, 1), FEATHER, KEYS), "auto_key": True, "frame": 7}, {"mask": mask(handles=[(0, 1, "left")])}, {"mask": mask()})
check("mask.normals_make_consistent", {"mask": mask([(0, 1), (0, 2), (0, 4)])}, {"mask": mask([(1, 0), (1, 3), (1, 0, 2)])}, {"mask": mask([(0, 2)], keys=KEYS), "auto_key": True, "frame": 3}, {"mask": mask()})
check("mask.handle_type_set", *each("type", ("AUTO", "VECTOR", "ALIGNED", "ALIGNED_DOUBLESIDE", "FREE"), {"mask": mask([(0, i) for i in range(4)] + [(1, 0), (1, 3)])}, {"mask": mask(handles=[(0, 2, "left"), (0, 1, "right"), (1, 0, "left"), (1, 0, 2, "right")])}))
check("mask.hide_view_clear", {"mask": mask(hide=True)}, {"mask": mask([(0, 1)], hide=True), "props": {"select": False}}, {"mask": mask([(0, 1)])}, {"mask": mask([(1, 0, 1)], hide=True), "props": {"select": False}})
check("mask.hide_view_set", {"mask": mask([(0, 1)])}, {"mask": mask([(0, 1)]), "props": {"unselected": True}}, {"mask": mask([(1, 0, 1)]), "layer": 1}, {"mask": mask([(1, 0, 1)], hide_select=True)}, {"mask": mask()})
check("mask.feather_weight_clear", {"mask": mask([(0, 0), (0, 3), (1, 1)], feather=FEATHER)}, {"mask": mask([(1, 0, 0)], hide=True)})
check("mask.duplicate", {"mask": mask([(0, 0), (0, 1), (0, 3)], (0, 1), FEATHER, KEYS), "frame": 5}, {"mask": mask(WHOLE_BLOB, (0, 2), FEATHER)}, {"mask": mask([(0, 1), (0, 2), (1, 2), (1, 3), (1, 0, 0)], (0, 4), FEATHER, KEYS)}, {"mask": mask(active=(0, 1))})
check("mask.copy_splines", {"mask": mask([(0, 1)])}, {"mask": mask()})
check("mask.paste_splines", {"mask": mask([(0, 1), (1, 1)], feather=FEATHER), "steps": [["mask.copy_splines", {}]]}, {"mask": mask([(0, 1)]), "steps": [["mask.copy_splines", {}], ["mask.layer_new", {}]]},
      {"mask": spline_track(mask([(0, 1)], keys=KEYS), 0, "POINT_TRACK", "Camera", "Track"), "clip": CLIP, "steps": [["mask.copy_splines", {}]]})
check("mask.move_to_layer", {"mask": mask([(0, 1)], (0, 1), FEATHER), "props": {"target_layer_name": "MaskLayer.001"}}, {"mask": mask([(1, 1), (1, 0, 1)], (0, 1)), "props": {"target_layer_name": "Front", "add_new_layer": True}},
      {"mask": mask([(0, 1), (1, 1)], (1, 1), [], KEYS), "props": {"target_layer_name": "MaskLayer.001"}, "frame": 5}, {"mask": mask([(1, 0, 1)]), "props": {"target_layer_name": "MaskLayer"}})
check("mask.parent_set", *[{"clip": CLIP, "mask": mask([(0, 1), (0, 2), (1, 0)]), "frame": f, "steps": [["track", t]]} for f in (1, 4) for t in ("Track", "Plane")], {"clip": CLIP, "mask": mask([(0, 1)])})
check("mask.parent_clear", {"clip": CLIP, "mask": spline_track(mask([(0, 1), (0, 2)]), 0, "POINT_TRACK", "Camera", "Track")}, {"clip": CLIP, "mask": spline_track(mask([(1, 1)]), 1, "PLANE_TRACK", "Camera", "Plane")})
check("mask.shape_key_insert", {"mask": mask([(0, 1)])}, {"mask": mask([(0, 1), (1, 0, 0)], keys=KEYS), "frame": 7}, {"mask": mask([(0, 1)], keys=KEYS), "frame": 5}, {"mask": mask([(0, 1)], keys=KEYS), "frame": 20}, {"mask": mask()})
check("mask.shape_key_clear", {"mask": mask([(0, 1)], keys=KEYS), "frame": 5}, {"mask": mask([(0, 1), (1, 0, 0)], keys=KEYS), "frame": 1}, {"mask": mask([(0, 1)], keys=KEYS), "frame": 6})
KEYED = {"mask": mask([(0, 1), (0, 3), (1, 1)], feather=FEATHER, keys=KEYS), "frame": 5, "steps": [["mask.feather_weight_clear", {}]]}
check("mask.shape_key_feather_reset", KEYED, {**KEYED, "frame": 7}, {"mask": mask([(0, 1)])})
check("mask.shape_key_rekey", {**KEYED, "steps": []}, {**KEYED, "steps": [], "props": {"location": False}}, {**KEYED, "steps": [["mask.shape_key_feather_reset", {}]], "props": {"feather": False}})
check("mask.select_all", *each("action", ("TOGGLE", "SELECT", "DESELECT", "INVERT"), {"mask": mask([(0, 1)], feather=FEATHER)}, {"mask": mask()}, {"mask": mask([(1, 0, 1)], hide_select=True)}))
check("mask.select_linked", {"mask": mask([(0, 1), (1, 0, 0)], feather=FEATHER)}, {"mask": mask(handles=[(1, 1, "left")])}, {"mask": mask()})
check("mask.select_more", {"mask": mask([(0, 0), (1, 1)], feather=FEATHER)}, {"mask": mask([(0, 4), (1, 0)])}, {"mask": mask(handles=[(0, 2, "left"), (1, 3, "right")])})
check("mask.select_less", {"mask": mask([(0, 0), (0, 1), (0, 2), (1, 1), (1, 2), (1, 3)], feather=FEATHER)}, {"mask": mask([(0, i) for i in (0, 1, 3, 4)] + [(1, i) for i in range(4)])}, {"mask": mask(WHOLE_BLOB)})
SELECTED = mask([(0, 1), (1, 1)], (0, 1), FEATHER)
places = [[0.705, 0.503], [0.45, 0.25], [0.45, 0.318], [0.38, 0.71], [0.32, 0.79], [0.6, 0.72], [0.5, 0.5], [0.95, 0.805], [0.547, 0.083], [0.2, 0.458], [0.7, 0.45], [0.7, 0.62]]
check("mask.select", *[{"mask": SELECTED, "view": VIEW, "props": {"location": q, **how}} for q in places for how in ({}, {"extend": True}, {"deselect": True}, {"toggle": True})],
      {"mask": SELECTED, "view": VIEW, "props": {"location": [0.5, 0.5], "extend": True, "deselect_all": True}}, {"mask": SELECTED, "clip": CLIP, "view": [0.1, 0.5, 0.1, 0.5], "props": {"location": [0.45, 0.25]}},
      {"mask": spline_track(SELECTED, 0, "POINT_TRACK", "Camera", "Track"), "clip": CLIP, "frame": 5, "view": VIEW, "props": {"location": [0.7, 0.5]}})
boxes = [[300, 900, 200, 700], [0, 1577, 0, 955], [1000, 1010, 400, 410], [250, 700, 150, 300]]
modes = ("SET", "ADD", "SUB")
MOVED = {"mask": spline_track(SELECTED, 0, "PLANE_TRACK", "Camera", "Plane"), "clip": CLIP, "frame": 5}
check("mask.select_box", *[{**m, "view": VIEW, "props": {"xmin": a, "xmax": b, "ymin": c, "ymax": d, "mode": mode}} for m in ({"mask": SELECTED}, MOVED) for a, b, c, d in boxes for mode in modes])
check("mask.select_circle", *[{**m, "view": VIEW, "props": {"x": x, "y": y, "radius": r, "mode": mode, "wait_for_input": False}} for m in ({"mask": SELECTED}, MOVED) for x, y, r in ((700, 480, 300), (480, 600, 120), (300, 260, 90), (1000, 480, 5)) for mode in modes])
LASSOS = [[[200, 150], [900, 180], [1100, 500], [700, 420], [300, 900]], [[650, 600], [1000, 600], [1000, 800], [650, 800]], [[5, 5], [9, 5], [9, 9]]]
check("mask.select_lasso", *[{**m, "view": VIEW, "props": {"path": p, "mode": mode}} for m in ({"mask": SELECTED}, MOVED) for p in LASSOS for mode in modes])
adds = [([], (-1, -1), [0.5, 0.5]), ([(0, 1)], (0, 1), [0.5, 0.9]), ([(0, 1)], (0, 1), [0.9, 0.7]), ([(0, 3)], (0, 3), [0.1, 0.5]), ([(1, 0)], (1, 0), [0.05, 0.2]), ([(1, 3)], (1, 3), [0.95, 0.3]), ([(1, 1)], (1, 1), [0.4, 0.3]), ([(1, 2)], (1, 2), [0.4, 0.3]),
        ([(1, 3)], (1, 3), [0.101, 0.101]), ([(1, 0)], (1, 0), [0.851, 0.2]), ([], (-1, -1), [0.2, 0.115]), ([(0, 1)], (0, 1), [0.4, 0.1]), ([], (-1, -1), [0.325, 0.6]), ([], (0, 1), [0.7, 0.55])]
FINE = (2e-6, 2e-6)
check("mask.add_vertex", *[{"mask": mask(on, a), "view": VIEW, "props": {"location": q}} for on, a, q in adds], *[{"mask": mask(on, a, FEATHER, KEYS), "frame": 7, "view": VIEW, "props": {"location": q}} for on, a, q in adds[:6]],
      {"view": VIEW, "props": {"location": [0.3, 0.4]}}, {"view": VIEW, "steps": [["mask.add_vertex", {"location": [0.3, 0.4]}], ["mask.add_vertex", {"location": [0.5, 0.5]}], ["mask.add_vertex", {"location": [0.2, 0.7]}]], "props": {"location": [0.3, 0.4]}},
      {"mask": mask(hide=True), "layer": 1, "view": VIEW, "props": {"location": [0.5, 0.5]}}, *[{**MOVED, "view": VIEW, "props": {"location": q}} for q in ([0.5, 0.5], [0.64, 0.8])], tolerance=FINE)
check("mask.add_feather_vertex", *[{"mask": mask([(0, 1)], (0, 1), f), "view": VIEW, "props": {"location": q}} for f in ([], FEATHER) for q in ([0.5, 0.758], [0.7, 0.5], [0.2, 0.15], [0.57, 0.31], [0.5, 0.5], [0.4, 0.1])], tolerance=FINE)
for shape in ("circle", "square"):
    check("mask.primitive_%s_add" % shape, {}, {"props": {"size": 60.7, "location": [120, 90]}}, {"clip": CLIP, "props": {"size": 40, "location": [80, 60]}}, {"mask": mask([(0, 1)], (0, 1), [], KEYS), "frame": 5, "props": {"size": 30, "location": [20, 200]}}, {"mask": {"layers": []}, "props": {"location": [50, 60]}})

with open(os.path.join(HERE, "parity.json"), "w") as f:
    f.write('{\n "port": {"entry": "tracking_check.main"},\n "checks": [\n  ' + ",\n  ".join(json.dumps(c) for c in checks) + "\n ]\n}\n")
print(len(checks), "checks", sum(len(c["cases"]) for c in checks), "cases")
