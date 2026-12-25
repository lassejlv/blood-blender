# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes parity.json: the questions of the checks. Run it with Python after changing it."""
import copy
import json
import math
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
SHOT = "./shots/floor_0001.png"
# The same frames as a movie: see movies.py.
FILM = "./movies/floor.mkv"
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


# Tracks. A marker is a frame, a place, whether it is disabled and whether it is keyframed.
def path(frames, x, y, dx=0.01, dy=0.005, off=(), keyed=(), bend=0.0):
    return [[f, round(x + dx * k + bend * k * k, 5), round(y + dy * k - bend * k * k, 5), int(f in off), int(f in keyed or k == 0)] for k, f in enumerate(frames)]


def on(*parts):
    return {"select_" + p: True for p in parts}


WHOLE = on("anchor", "pattern", "search")
RED = {"use_custom_color": True, "color": [0.75, 0.25, 0.125]}


def clip(**props):
    """Seven tracks. `props` adds properties, by name."""
    t = {"A": {"markers": path(range(1, 11), 0.2, 0.2), "location": True},
         "B": {"markers": path(range(3, 9), 0.8, 0.25, -0.01, 0.01, keyed=(5,)), "offset": [0.02, 0.01], "weight_stab": 0.5, "rotation": True},
         "C": {"markers": path([1, 2, 3, 6, 7, 8, 9], 0.75, 0.75, -0.005, -0.01, off=(7,), bend=0.001), "location": True, "rotation": True},
         "D": {"markers": path(range(1, 11), 0.25, 0.7, 0.012, -0.004, keyed=(6,), bend=-0.001), "pattern": [0.05, 0.06], "search": [0.1, 0.12]},
         "E": {"markers": path(range(5, 15), 0.5, 0.5, 0.004, 0.012, off=(5, 9)), "props": {"weight": 0.25}},
         "F": {"markers": path([4], 0.4, 0.9)}, "G": {"markers": path(range(2, 7), 0.6, 0.1, off=(2, 3, 4, 5, 6))}}
    for name, more in props.items():
        t[name].setdefault("props", {}).update(more)
    return {"file": SHOT, "tracks": t, "stabilization": {}}


def tracks(name, *cases, **more):
    check("clip." + name, *cases, driver="tracks", **more)


# The corners of a plane go through one homography for each frame, and are rounded each time.
PLANES = {"tolerance": (5e-6, 5e-6)}


def picked(*names, **more):
    """A clip with whole tracks selected."""
    return clip(**{n: {**WHOLE, **more.get(n, {})} for n in names}, **{n: v for n, v in more.items() if n not in names})


PARTS = clip(A=on("anchor"), B=on("pattern"), C=on("search"), D={**WHOLE, "lock": True}, E={**WHOLE, "hide": True}, F=WHOLE)
SEARCH = {"show_marker_search": True}
PLANE = [["select", ["A", "B", "C", "D", "E"]], ["clip.create_plane_track", {}]]
AUTO = [["plane", {"use_auto_keying": True}]]
tracks("add_marker", {"clip": PARTS, "props": {"location": [0.3, 0.4]}}, {"clip": {**PARTS, "settings": {"default_pattern_size": 31, "default_search_size": 90, "default_motion_model": "Affine", "default_weight": 0.5, "use_default_brute": False, "default_margin": 5, "default_correlation_min": 0.5, "use_default_red_channel": False}}, "frame": 7, "props": {"location": [0.9, 0.1]}}, {"clip": {"file": SHOT}, "steps": [["clip.add_marker", {}]]})
tracks("delete_track", {"clip": PARTS}, {"clip": PARTS, "space": SEARCH, "active": "C"}, {"clip": picked("B"), "steps": PLANE + [["select", ["B"]]]}, {"clip": picked("A"), "steps": [["select", ["A", "B", "C", "D"]], ["clip.create_plane_track", {}], ["select", ["A"]]]})
tracks("delete_marker", {"clip": PARTS, "frame": 4}, {"clip": picked("A", "F", "B"), "frame": 4, "active": "B"}, {"clip": clip(), "frame": 3, "steps": PLANE[:0] + [["select", ["A", "B", "C", "D"]], ["clip.create_plane_track", {}]]}, {"clip": clip(), "frame": 3})
tracks("clear_track_path", *each("action", ("UPTO", "REMAINED", "ALL"), {"clip": picked("A", "B", "C", "F"), "frame": 5}, {"clip": picked("A"), "active": "E", "frame": 11, "props": {"clear_active": True}}, {"clip": picked("B", "E"), "frame": 2}))
tracks("disable_markers", *each("action", ("DISABLE", "ENABLE", "TOGGLE"), {"clip": picked("A", "C", "D", D={"lock": True}), "frame": 4}, {"clip": picked("C", "E", "G"), "frame": 7}))
tracks("hide_tracks", {"clip": PARTS, "active": "A"}, {"clip": PARTS, "active": "C", "props": {"unselected": True}}, {"clip": clip(), "steps": PLANE}, {"clip": clip(), "steps": PLANE, "props": {"unselected": True}})
tracks("hide_tracks_clear", {"clip": PARTS}, {"clip": clip(), "steps": PLANE + [["clip.hide_tracks", {}]]})
tracks("frame_jump", *each("position", ("PATHSTART", "PATHEND", "FAILEDPREV", "FAILNEXT"), {"clip": clip(), "active": "A", "frame": 5}, {"clip": clip(), "active": "C", "frame": 2}, {"clip": clip(), "active": "A", "range": [4, 7], "frame": 5}, {"clip": clip(), "frame": 5}))
tracks("join_tracks", {"clip": picked("A", "C"), "active": "A"}, {"clip": picked("A", "C"), "active": "C"}, {"clip": picked("B", "D", "F"), "active": "B"}, {"clip": picked("D", "E", "G"), "active": "E"}, {"clip": picked("A", "B", "C", "D", "E", "F"), "active": "F"}, {"clip": picked("A")},
       {"clip": clip(), "frame": 5, "steps": [["select", ["A", "B", "C", "D"]], ["clip.create_plane_track", {}], ["select", ["D", "E"]]], "active": "E"})
tracks("average_tracks", *each("keep_original", (True, False), {"clip": picked("A", "B", "C")}, {"clip": picked("C", "E", "F"), "active": "A"}, {"clip": clip(D=on("pattern"), G=on("search"))}, {"clip": clip()}))
tracks("lock_tracks", *each("action", ("LOCK", "UNLOCK", "TOGGLE"), {"clip": PARTS}, {"clip": PARTS, "space": SEARCH}))
tracks("set_solver_keyframe", *each("keyframe", ("KEYFRAME_A", "KEYFRAME_B"), {"clip": clip(), "frame": 7}))
tracks("track_copy_color", {"clip": picked("A", "B", C=RED), "active": "C"}, {"clip": picked("A", "B", B=RED), "active": "A"}, {"clip": picked("A", "B")})
tracks("clean_tracks", *each("action", ("SELECT", "DELETE_TRACK", "DELETE_SEGMENTS"), *({"clip": clip(A={"lock": True}), "active": "F", "props": {"frames": n}} for n in (0, 3, 5, 8))), {"clip": clip(D={"hide": True}), "props": {"frames": 5, "action": "DELETE_SEGMENTS", "error": 0.5}})
tracks("tracking_object_new", {"clip": clip()}, {"clip": clip(), "steps": [["clip.tracking_object_new", {}]]})
tracks("tracking_object_remove", {"clip": clip(), "steps": [["clip.tracking_object_new", {}], ["clip.tracking_object_new", {}]]}, {"clip": clip()})
tracks("copy_tracks", {"clip": PARTS}, {"clip": PARTS, "space": SEARCH})
tracks("paste_tracks", {"clip": PARTS, "steps": [["clip.copy_tracks", {}]]}, {"clip": picked("A", "B", B={**RED, "motion_model": "Perspective"}), "steps": [["clip.copy_tracks", {}], ["clip.tracking_object_new", {}]]}, {"clip": picked("A", "C"), "steps": [["clip.copy_tracks", {}], ["clip.delete_track", {}]]})
tracks("keyframe_insert", {"clip": PARTS, "frame": 4}, {"clip": picked("A", "B", "E"), "frame": 12}, {"clip": clip(), "frame": 5, "steps": PLANE + [["frame", 7]]}, {"clip": clip(), "frame": 5, "steps": PLANE + AUTO + [["frame", 7], ["move", ["A", 7, [0.3, 0.2]]]]}, **PLANES)
KEYED_PLANE = PLANE + AUTO + [["clip.keyframe_insert", {}], ["frame", 7], ["clip.keyframe_insert", {}], ["move", ["A", 6, [0.3, 0.2]]]]
tracks("keyframe_delete", {"clip": picked("A", "B", "D"), "frame": 6}, {"clip": picked("B"), "frame": 5}, {"clip": clip(), "frame": 5, "steps": KEYED_PLANE}, {"clip": clip(), "frame": 5, "steps": KEYED_PLANE + [["frame", 5]]}, **PLANES)
tracks("create_plane_track", {"clip": picked("A", "B", "C", "D"), "frame": 3}, {"clip": picked("A", "B", "C", "D", "E"), "frame": 6}, {"clip": clip(A=on("anchor"), B=on("pattern"), C=on("search"), D=WHOLE, E=WHOLE), "frame": 8}, {"clip": picked("A", "B", "C")}, **PLANES)
tracks("select_all", *each("action", ("TOGGLE", "SELECT", "DESELECT", "INVERT"), {"clip": PARTS}, {"clip": clip(G=WHOLE), "space": {"show_disabled": False}, "frame": 4}, {"clip": clip(), "steps": PLANE}))
tracks("select_grouped", *each("group", ("KEYFRAMED", "ESTIMATED", "TRACKED", "LOCKED", "DISABLED", "COLOR", "FAILED"), {"clip": clip(A=RED, B=RED, C={"lock": True}), "active": "A", "frame": 5}, {"clip": clip(A=RED), "active": "C", "frame": 7, "space": SEARCH}))
PLANE4 = {"clip": clip(A=WHOLE), "frame": 5, "steps": [["select", ["A", "B", "C", "D"]], ["clip.create_plane_track", {}], ["select", ["A"]]]}
tracks("select_box", *[{**m, "view": VIEW, "props": {"xmin": a, "xmax": b, "ymin": c, "ymax": d, "mode": mode}} for m in ({"clip": PARTS}, PLANE4) for a, b, c, d in boxes for mode in modes])
tracks("select_circle", *[{**m, "view": VIEW, "props": {"x": x, "y": y, "radius": r, "mode": mode, "wait_for_input": False}} for m in ({"clip": PARTS}, PLANE4) for x, y, r in ((700, 480, 300), (480, 600, 120), (1000, 480, 5)) for mode in modes])
tracks("select_lasso", *[{**m, "view": VIEW, "props": {"path": p, "mode": mode}} for m in ({"clip": PARTS}, PLANE4) for p in LASSOS for mode in modes])
clicks = [[0.24, 0.22], [0.2, 0.27], [0.8, 0.3], [0.31, 0.68], [0.36, 0.76], [0.2, 0.55], [0.45, 0.45], [0.02, 0.98], [0.73, 0.72], [0.505, 0.52]]
tracks("select", *[{**m, "props": {"location": q, **how}} for m in ({"clip": PARTS, "active": "A", "frame": 5, "space": SEARCH}, {**PLANE4, "space": {"zoom_percentage": 200}}) for q in clicks for how in ({}, {"extend": True}, {"deselect_all": True})], {"clip": PARTS, "active": "D", "frame": 5, "props": {"location": [0.31, 0.68], "extend": True}})
FLOOR = {"clip": {"file": SHOT}}
DRAWN = [[[0.1, 0.1], [0.9, 0.15], [0.6, 0.5], [0.8, 0.9], [0.2, 0.7]]], [[[0.55, 0.05], [0.95, 0.05], [0.95, 0.6]], [[0.0, 0.5], [0.4, 0.5], [0.2, 1.0]]]
SKETCHED = [{"file": SHOT, "annotation": {"layers": [[DRAWN[0]], [DRAWN[1], DRAWN[0]], [DRAWN[1]]], "active": k}} for k in (0, 1, 2, -1)] + [{"file": SHOT}, {"file": SHOT, "annotation": {"layers": [[]], "active": 0}}]
tracks("detect_features", FLOOR, *[{"clip": {"file": f}, "frame": k} for f, k in ((FILM, 1), (FILM, 7), (FILM, 11), ("./movies/floor_deep.mkv", 4), ("./movies/floor_alpha.mov", 10))], *[{"clip": picked("A"), "frame": f, "props": p} for f, p in ((1, {"min_distance": 20}), (4, {"min_distance": 0, "threshold": 20, "margin": 3}), (10, {"min_distance": 12, "threshold": 0.0001, "margin": 0}), (3, {"margin": 70}))], *each("placement", ("INSIDE_GPENCIL", "OUTSIDE_GPENCIL"), *[{"clip": c, "props": {"min_distance": 15, "threshold": 0.01}} for c in SKETCHED]))
MODELS = ("Perspective", "Affine", "LocRotScale", "LocScale", "LocRot", "Loc")


def floor(first=1, spots=((0.3, 0.35), (0.62, 0.6), (0.7, 0.3), (0.35, 0.72)), size=None, **props):
    """Markers on the floor of shots/, all at one frame."""
    more = size or {"pattern": [0.07, 0.09], "search": [0.2, 0.26]}
    return {"file": SHOT, "tracks": {"T%d" % i: {"markers": [[first, x, y, 0, 1]], **more, "props": {**WHOLE, **props}} for i, (x, y) in enumerate(spots)}}


ONCE, ALONG = {}, {"sequence": True}
# Pictures are compared pixel by pixel, in steps that stop at a shift of 0.005 pixels.
tracks("track_markers", *[{"clip": floor(motion_model=m), "props": how} for m in MODELS for how in (ONCE, ALONG)], *[{"clip": floor(10, motion_model=m), "frame": 10, "props": {**ALONG, "backwards": True}} for m in ("Loc", "Affine")],
       *[{"clip": floor(**p), "props": ALONG} for p in ({"use_normalization": True}, {"use_brute": False}, {"use_normalization": True, "motion_model": "Affine", "use_brute": False}, {"pattern_match": "PREV_FRAME"}, {"correlation_min": 0.999}, {"use_red_channel": False, "use_blue_channel": False}, {"frames_limit": 3}, {"margin": 45})],
       {"clip": floor(4), "frame": 4, "range": [1, 8], "props": ALONG}, {"clip": floor(), "props": ONCE, "steps": [["select", ["T1"]]]}, {"clip": floor(), "steps": [["clip.create_plane_track", {}], ["select", ["T0", "T1", "T2", "T3"]]], "props": ALONG},
       {"clip": floor(lock=True), "props": ONCE}, {"clip": floor(spots=((0.05, 0.05), (0.97, 0.5))), "props": ALONG}, {"clip": floor(1), "props": {"backwards": True, "sequence": True}},
       *[{"clip": {**floor(at), "file": f}, "frame": at, "props": {**ALONG, "backwards": back}} for f, at, back in ((FILM, 1, False), (FILM, 10, True), (FILM, 4, False), ("./movies/floor_deep.mkv", 1, False))], tolerance=(1e-5, 1e-5))
MOVED = [[1, 0.3, 0.35, 0, 1], [2, 0.29, 0.35, 0, 0], [3, 0.27, 0.34, 0, 0], [4, 0.24, 0.35, 0, 0], [5, 0.24, 0.33, 0, 1]]
tracks("refine_markers", *[{"clip": {"file": SHOT, "tracks": {"T": {"markers": MOVED, "pattern": [0.07, 0.09], "search": [0.2, 0.26], "props": {**WHOLE, **p}}}}, "frame": 4, "props": {"backwards": b}}
                           for b in (False, True) for p in ({}, {"motion_model": "Affine"}, {"pattern_match": "PREV_FRAME"}, {"use_red_channel": False}, {"use_normalization": True, "use_brute": False})], tolerance=(1e-5, 1e-5))


def shot(noise=0.0, count=14, frames=12, tripod=False, gaps=False, focal=180.0, bend=None, aspect=1.0, ob=None, keys=(1, 12), flat=False, turn=1.0, **settings):
    """Tracks of points in space, seen by a camera that moves past them."""
    rng = random.Random(5)
    points = [(rng.uniform(-2.2, 2.2), rng.uniform(-1.6, 1.6), 6.0 if flat else rng.uniform(5, 9)) for _ in range(count)]
    tracks = {}
    for i, (x, y, z) in enumerate(points):
        rows = []
        for k in range(frames):
            if gaps and (i % 4 == 1 and k > 8 or i % 5 == 2 and k < 3):
                continue
            a, b, r = 0.012 * k * turn, 0.004 * k * turn, 0.01 * k * turn
            px, py, pz = (x, y, z) if tripod else (x - 0.09 * k, y + 0.03 * k, z - 0.05 * k)
            px, pz = px * math.cos(a) - pz * math.sin(a), px * math.sin(a) + pz * math.cos(a)
            py, pz = py * math.cos(b) - pz * math.sin(b), py * math.sin(b) + pz * math.cos(b)
            px, py = px * math.cos(r) - py * math.sin(r), px * math.sin(r) + py * math.cos(r)
            u, v = px / pz, py / pz
            if bend:
                f = 1 + bend[0] * (u * u + v * v) + bend[1] * (u * u + v * v) ** 2
                u, v = u * f, v * f
            rows.append([k + 1, round(0.5 + (focal * u + rng.gauss(0, noise)) / 160, 7), round(0.5 + (focal * v + rng.gauss(0, noise)) / 120 * aspect, 7), 0, 0])
        tracks["P%d" % i] = {"markers": rows}
    return {"file": SHOT, "tracks": tracks, "camera": {"focal_length_pixels": focal, "pixel_aspect": aspect}, "settings": settings, "object": {"keyframe_a": keys[0], "keyframe_b": keys[1]}}


# With a camera that hardly turns, the middle of the lens and the way the camera moves make up for each other, and the
# answer has no stable value: for shot(0.001) Blender's own points move by up to 3.3e-3 when the markers move by 1e-7 of
# the picture, more than the 2.4e-3 that the port is from it. So these cameras turn four times as much. They were picked
# by Blender alone, of 32 shots: there its answer moves by less than 6e-4.
# libmv stops when a step makes the error better by less than a millionth, so what it finds is as far from the best
# solution as that allows: hardly with exact tracks, and more the worse the tracks fit.
REFINE = {"refine_intrinsics_focal_length": True}
tracks("solve_camera", {"clip": shot()}, {"clip": shot(gaps=True)}, {"clip": shot(aspect=1.5)}, {"clip": shot(count=7)}, {"clip": shot(tripod=True, use_tripod_solver=True)}, {"clip": shot(keys=(2, 9))}, tolerance=(1e-5, 1e-5))
SOLVES = [{"clip": shot(0.05)}, {"clip": shot(0.05, gaps=True, count=24)}, {"clip": shot(0.05, tripod=True, use_tripod_solver=True)}, {"clip": shot(0.02, bend=(-0.05, 0.0), focal=180, **REFINE)}, {"clip": shot(0.05, use_keyframe_selection=True)},
          {"clip": shot(use_keyframe_selection=True)}, {"clip": shot(0.05, **REFINE, refine_intrinsics_radial_distortion=True)}, {"clip": shot(**REFINE, refine_intrinsics_principal_point=True)}, *[{"clip": shot(n, count=k, focal=100.0, turn=4, **REFINE, refine_intrinsics_principal_point=True)} for n in (0.001, 0.02) for k in (14, 24)], {"clip": shot(0.05, **REFINE, refine_intrinsics_radial_distortion=True, refine_intrinsics_tangential_distortion=True)}]
for model in ("DIVISION", "NUKE", "BROWN"):
    for more in ({}, {**REFINE, "refine_intrinsics_radial_distortion": True}):
        c = shot(0.03, bend=(0.06, 0.01), **more)
        c["camera"].update({"distortion_model": model, model.lower() + "_k1": -0.05, model.lower() + "_k2": 0.01})
        SOLVES.append({"clip": c})
checks.append({**checks[-1], "name": "solve_camera noisy", "tolerance": {"abs": 1e-3, "rel": 1e-3}, "cases": SOLVES})
tracks("clear_solution", {"clip": shot(), "steps": [["clip.solve_camera", {}]]}, tolerance=(2e-4, 2e-4))
# A solved clip and the objects around it. The solution is given, and not solved.
def turned(a, b, c, at):
    """A matrix by columns: turned about z, y and x, and moved."""
    (ca, sa), (cb, sb), (cc, sc) = [(math.cos(q), math.sin(q)) for q in (a, b, c)]
    rows = [[cc * cb, cc * sb * sa - sc * ca, cc * sb * ca + sc * sa], [sc * cb, sc * sb * sa + cc * ca, sc * sb * ca - cc * sa], [-sb, cb * sa, cb * ca]]
    return [round(x, 7) for k in range(3) for x in [rows[0][k], rows[1][k], rows[2][k], 0]] + [*at, 1]


BUNDLES = [[0.4, 5.2, -0.7], [-1.3, 6.1, -0.9], [1.6, 7.4, 0.35], [-0.2, 8.0, 1.4], None, [0.9, 5.0, 0.6]]
SOLVED = [["solution", {"bundles": BUNDLES}]]
FILMED = [["clip.solve_camera", {}], ["solution", {"bundles": BUNDLES, "cameras": [[2, turned(0, 0, 0, [0, 0, 0])], [4, turned(0.1, -0.05, 0.2, [0.3, 0.1, -0.2])], [5, turned(0.2, -0.1, 0.3, [0.5, 0.2, -0.1])]]}]]
CAMERA = {"name": "Camera", "kind": "CAMERA", "props": {"location": [1.5, -4.0, 2.0], "rotation_euler": [1.2, 0.1, 0.4]}}
RIG = {"name": "Rig", "props": {"location": [0.5, 0.2, -0.3], "rotation_euler": [0.1, 0.2, -0.3], "scale": [1.5, 1.5, 1.5]}}
SOLVER = [{"type": "CAMERA_SOLVER"}]


def world(*objects, camera="Camera", clip=True, **more):
    return {"objects": list(objects), "camera": camera, "clip": clip, **more}


PLAIN = world(CAMERA)
RIGGED = world(RIG, {**CAMERA, "parent": "Rig", "constraints": SOLVER})
SECOND = world({**CAMERA, "name": "Wrong"}, {**CAMERA, "constraints": SOLVER, "props": {"location": [0.2, 0.1, -3.0], "scale": [2, 2, 2]}}, camera="Wrong")
QUATERNION = world({**CAMERA, "props": {"location": [0.3, -2.0, 1.0], "rotation_mode": "QUATERNION", "rotation_quaternion": [0.8, 0.6, 0, 0], "delta_location": [0.1, 0.2, 0.3], "delta_scale": [2, 1, 1]}})
THING = {"name": "Thing", "props": {"location": [0.3, 0.4, 0.5], "rotation_euler": [0.2, -0.3, 0.6], "scale": [1.2, 0.8, 1]}}
INVERSE = turned(0.3, 0.1, -0.2, [0.4, -0.5, 0.6])
FOLLOWS = world({**CAMERA, "props": {**CAMERA["props"], "scale": [2, 2, 2]}}, {**THING, "constraints": [{"type": "OBJECT_SOLVER", "inverse": INVERSE, "camera": "Camera"}]}, active="Thing")
LOOSE = world(CAMERA, THING, active="Thing")
CARRIED = world(CAMERA, RIG, {**THING, "parent": "Rig"}, active="Thing")
FEW = shot(count=6)
SOLVABLE = shot()
# The error of the solution is solved, and not given.
SOLVED_TOO = {"tolerance": (1e-5, 1e-5)}
ob_steps = [["select", ["P0", "P1", "P2", "P3", "P4", "P5"]], ["clip.copy_tracks", {}], ["clip.tracking_object_new", {}], ["clip.paste_tracks", {}], ["solution", {"bundles": BUNDLES}]]


def placed(names, active=None, other=False):
    """Selects tracks of the camera, or of an object with the same bundles."""
    c = copy.deepcopy(FEW)
    if not other:
        return {"clip": c, "steps": SOLVED + [["select", names]], **({"active": active} if active else {})}
    return {"clip": c, "steps": ob_steps + [["select active", names]]}


SCENES = (PLAIN, RIGGED, SECOND, QUATERNION)
OTHERS = (FOLLOWS, LOOSE, CARRIED)
NEAR = {"tolerance": (3e-6, 3e-6)}
tracks("set_origin", *[{**placed(n), "world": w} for w in SCENES for n in (["P1"], ["P0", "P2", "P4"])], *[{**placed(["P1", "P3"], other=True), "world": w} for w in OTHERS], {**placed(["P4"]), "world": PLAIN}, {**placed(["P1"]), "world": world(THING, camera=None)}, **NEAR)
# The third track must not stand almost above the first: how the axis then turns is all rounding.
tracks("set_plane", *each("plane", ("FLOOR", "WALL"), *[{**placed(["P0", "P1", "P3"], a), "world": w} for w in SCENES for a in (None, "P1", "P3")], *[{**placed(["P0", "P2", "P3"], other=True), "world": w} for w in OTHERS]), {**placed(["P0", "P1"]), "world": PLAIN}, {**placed(["P2", "P1", "P0"]), "world": world({**CAMERA, "props": {"location": [0, 0, -5], "rotation_euler": [3, 0, 0]}})}, **NEAR)
tracks("set_axis", *each("axis", ("X", "Y"), *[{**placed(["P2"]), "world": w} for w in SCENES], *[{**placed(["P3"], other=True), "world": w} for w in OTHERS], {**placed(["P0"]), "world": world({"name": "Camera", "kind": "CAMERA", "props": {"location": [-0.4, -5.2, 0]}})}, {**placed(["P0"]), "world": world({"name": "Camera", "kind": "CAMERA", "props": {"location": [-0.4, -3.2, 0]}})}, {**placed(["P0"]), "world": world({"name": "Camera", "kind": "CAMERA", "props": {"location": [1.4, -5.2, 0]}})}), {**placed(["P0", "P1"]), "world": PLAIN}, **NEAR)
tracks("set_scale", *[{**placed(["P0", "P2"]), "world": w, "props": {"distance": d}} for w in SCENES for d in (1, 7.5)], *[{**placed(["P0", "P3"], other=True), "world": w, "props": {"distance": 2.5}} for w in OTHERS], {**placed(["P0"]), "world": PLAIN, "props": {"distance": 2}}, **NEAR)
tracks("set_solution_scale", *[{**placed(["P0", "P3"], other=True), "world": w, "props": {"distance": 2.5}} for w in OTHERS], {**placed(["P0"], other=True), "world": LOOSE, "props": {"distance": 2.5}}, **NEAR)
tracks("apply_solution_scale", *[{"clip": SOLVABLE, "steps": FILMED + [["select", ["P1", "P3"]]], "world": w, "props": {"distance": d}} for w in SCENES for d in (0.5, 3)], {"clip": SOLVABLE, "steps": FILMED, "world": PLAIN, "props": {"distance": 2}}, **SOLVED_TOO)
tracks("bundles_to_mesh", *[{"clip": SOLVABLE, "steps": FILMED + [["select", ["P1", "P3", "P4", "P5"]]], "world": w, "frame": f} for w in (*SCENES, world(THING, camera=None)) for f in (1, 3, 9)], {"clip": SOLVABLE, "steps": FILMED + [["select", []]], "world": PLAIN}, **SOLVED_TOO)
SET = {"world": PLAIN}
tracks("set_active_clip", {"clip": clip(), "world": world(CAMERA, clip=False)}, {"clip": clip()})
tracks("set_viewport_background", {"clip": clip(), **SET}, {"clip": clip(), "steps": [["clip.set_viewport_background", {}]], "world": world(CAMERA, clip=False)}, *[{"clip": {**clip(), "camera": q}, **SET} for q in ({"k2": 0.1}, {"k1": 0.1, "distortion_model": "DIVISION"}, {"division_k1": 0.1, "distortion_model": "DIVISION"}, {"nuke_k1": 0.1, "distortion_model": "NUKE"})], {"clip": clip(), "world": world(THING, camera="Thing")})
tracks("track_to_empty", {"clip": PARTS, **SET}, {"clip": PARTS, "space": SEARCH, "world": world({**CAMERA, "select": True}, active="Camera")}, {"clip": picked("A", "F"), "world": SECOND}, {"clip": picked("A"), "world": world(THING, camera="Thing", active="Thing")}, {"clip": picked("A", "B"), "steps": [["clip.copy_tracks", {}], ["clip.tracking_object_new", {}], ["clip.paste_tracks", {}]], **SET}, {"clip": clip(), **SET})
tracks("filter_tracks", *[{"clip": shot(n), "range": [1, 12], "props": {"track_threshold": q}} for n, q in ((0.3, 5), (0.3, 1), (1, 1.2), (0, 0.5))], {"clip": {**shot(0.5, gaps=True)}, "range": [3, 9], "props": {"track_threshold": 1}})
follow = lambda **k: world(CAMERA, {**THING, "select": True, "constraints": [{"type": "FOLLOW_TRACK", "track": "P2", "camera": "Camera", **k}]}, active="Thing")
MOVING = [["clip.solve_camera", {}], ["solution", {"bundles": BUNDLES, "cameras": [[k + 1, turned(0.02 * k, -0.01 * k, 0.03 * k, [0.1 * k, 0.02 * k, -0.05 * k])] for k in range(12)]}]]
tracks("constraint_to_fcurve", *[{"clip": SOLVABLE, "steps": MOVING, "world": w, "frame": 4} for w in (
    world({**CAMERA, "select": True, "constraints": SOLVER}), world(RIG, {**CAMERA, "parent": "Rig", "select": True, "constraints": SOLVER}), world({**CAMERA, "props": {"location": [1.5, -4.0, 2.0], "rotation_mode": "QUATERNION", "rotation_quaternion": [0.8, 0.6, 0, 0]}, "select": True, "constraints": SOLVER}),
    follow(), follow(use_3d_position=True), follow(use_active_clip=False, clip=1), follow(use_active_clip=False), follow(object="Nothing"), world({**CAMERA, "constraints": SOLVER}), world({**CAMERA, "select": True}, {**THING, "select": True}))], **SOLVED_TOO)
SOLVE = [["clip.solve_camera", {}]]
SUN, BOX = {"name": "Sun", "kind": "LIGHT"}, {"name": "Box", "kind": "MESH"}
tracks("setup_tracking_scene", *[{"clip": SOLVABLE, "steps": SOLVE, "world": w} for w in (
    world(camera=None, clip=False), PLAIN, world({**CAMERA, "constraints": SOLVER * 2}, SUN, BOX, layers=["Second"], tree="Old", sky="Day"),
    world(CAMERA, {**BOX, "collection": "Stuff"}), world({**CAMERA, "collection": "One"}, {**BOX, "collection": "background"}, {**THING, "collection": "background"}),
    world(CAMERA, {**BOX, "name": "Floor", "custom": {"is_ground": True}}, layers=["Foreground"]))],
    {"clip": SOLVABLE, "steps": SOLVE + [["clip.setup_tracking_scene", {}]], "world": PLAIN}, {"clip": {**SOLVABLE, "camera": {**SOLVABLE["camera"], "principal_point": [0.1, -0.05], "k1": 0.01}}, "steps": FILMED, "world": PLAIN, "space": {}}, **SOLVED_TOO)
OWN = {"correlation_min": 0.5, "frames_limit": 7, "pattern_match": "PREV_FRAME", "margin": 12, "motion_model": "Affine", "use_brute": False, "use_normalization": True, "use_mask": True, "use_red_channel": False, "weight": 0.25}
tracks("track_settings_as_default", {"clip": clip(D=OWN), "active": "D"}, {"clip": clip(A=OWN), "active": "A", "frame": 5}, {"clip": clip(), "active": "C", "frame": 30, "steps": [["area", ["C", 9, [[-0.2, -0.1], [0.2, -0.05], [0.25, 0.1], [-0.1, 0.2]], [-0.3, -0.3], [0.3, 0.4]]]]})
tracks("track_settings_to_track", {"clip": picked("A", "B", "C", D=OWN), "active": "D", "frame": 5}, {"clip": clip(A=on("anchor"), B=on("search"), C={**OWN, **WHOLE}, E={"hide": True, **WHOLE}), "active": "C", "frame": 7, "steps": [["area", ["C", 7, [[-0.2, -0.1], [0.2, -0.05], [0.25, 0.1], [-0.1, 0.2]], [-0.3, -0.3], [0.3, 0.4]]]]},
       {"clip": picked("A", "B", "D", D=OWN), "steps": [["clip.copy_tracks", {}], ["clip.tracking_object_new", {}], ["clip.paste_tracks", {}]], "active": "D"})
FILES = "./../image_check/files/"
tracks("open", *[{"clip": clip(), "open": q} for q in (SHOT, "./shots/floor_0004.png", "./shots/floor_0010.png", FILES + "png_rgb_8.png", FILES + "jpeg_bw_8.jpg", FILES + "open_exr_rgb_32.exr", FILES + "layers_parts.exr", FILM, "./movies/floor_deep.mkv", "./movies/floor.mp4", "./movies/floor_alpha.mov")])
tracks("reload", {"clip": clip()}, {"clip": {**clip(), "frame_start": 21}}, {"clip": {**clip(), "file": FILM}})

# What a plane shows. Nothing of it when a corner is outside the picture.
LIGHT = {**clip(), "file": FILES + "open_exr_rgba_16.exr"}
IMAGED = [{"clip": c, "frame": f, "steps": PLANE + more} for c, more in ((clip(), []), (LIGHT, [])) for f in (1,)] + [{"clip": clip(), "frame": 5, "steps": [["frame", 1]] + PLANE + [["frame", 5]]}, {"clip": clip(A={"offset": [-0.5, 0]}), "steps": PLANE}]
tracks("new_image_from_plane_marker", *IMAGED)
tracks("update_image_from_plane_marker", *[{**m, "frame": 1, "steps": m["steps"][:3] + [["clip.new_image_from_plane_marker", {}], ["frame", 6]]} for m in IMAGED[:2:2]], {**IMAGED[1], "steps": IMAGED[1]["steps"] + [["clip.new_image_from_plane_marker", {}], ["move", ["A", 1, [0.3, 0.3]]]]})

# Proxies, in a folder of their own.
BENT = {**clip(), "camera": {"focal_length_pixels": 120, "k1": -0.2, "k2": 0.05}}
EVERY = {"use_proxy": True, "build_25": True, "build_50": True, "build_undistorted_25": True, "build_undistorted_100": True}
OTHER_DIR = {**EVERY, "use_proxy_custom_directory": True, "directory": "made/here"}
BUILT = [{"clip": BENT, "disk": [], "range": [2, 3], "proxy": p} for p in (EVERY, OTHER_DIR, {"use_proxy": True, "build_75": True, "build_100": True, "quality": 90})]
tracks("rebuild_proxy", *BUILT, {"clip": clip(), "disk": [], "range": [9, 14], "proxy": {"use_proxy": True}}, {"clip": {**clip(), "frame_start": 3}, "disk": [], "range": [4, 5], "proxy": {"use_proxy": True}}, {"clip": clip(), "disk": [], "proxy": {}})
tracks("delete_proxy", *[{**m, "disk": d, "steps": [["clip.rebuild_proxy", {}]]} for m in BUILT[:2] for d in ([], ["BL_proxy/floor_0001.png/notes.txt", "made/here/floor_0001.png/notes.txt"], ["BL_proxy/other.txt", "made/here/other.txt"])], {"clip": clip(), "disk": ["BL_proxy/other.txt"]}, {"clip": clip(), "disk": []})

# The view, which a real Blender keeps without a window too.
SOME = picked("A", "B", "D")
MOVED_VIEW = {"zoom_percentage": 130, "offset": [12.5, -7.25]}
LOCKED = {**MOVED_VIEW, "lock_selection": True, "lock_offset": [3, 4]}
WIDE = {**clip(), "camera": {"pixel_aspect": 1.5}}
LOOKED = [{"clip": SOME, "space": MOVED_VIEW}, {"clip": SOME, "space": LOCKED, "frame": 4}, {"clip": clip(), "space": LOCKED}, {"clip": WIDE, "space": MOVED_VIEW}]
ONLY_TRACKS = {k: v for k, v in CLIP.items() if k != "planes"}
MASKED = [{"clip": ONLY_TRACKS, "mask": mask(q, handles=h), "space": {**LOCKED, "lock_selection": k}} for q, h in (([(0, 1), (0, 2)], ()), ((), [(0, 0, "left"), (0, 3, "right"), (0, 4, "right"), (0, 2, "left")]), ((), [(0, 4, "left")]), ((), ())) for k in (False, True)]
tracks("view_all", *[{**m, "props": {"fit_view": f}} for m in LOOKED for f in (False, True)], {"clip": SOME, "space": {"zoom_percentage": 300}})
tracks("view_selected", *LOOKED, {"clip": picked("A"), "space": MOVED_VIEW}, *MASKED)
tracks("view_center_cursor", *[{"clip": q, "mask": mask(), "space": {**MOVED_VIEW, "cursor_location": [0.2, 0.7]}} for q in (clip(), WIDE)])
tracks("view_pan", *[{**m, "props": {"offset": [20.5, -3.25]}} for m in LOOKED + MASKED[:4]])
tracks("view_zoom", *[{**m, "props": {"factor": f}} for m in LOOKED for f in (0.5, 1.7)], *[{"clip": SOME, "props": {"factor": f}} for f in (0.0001, 0.05, 30, 2000)])
for way in ("in", "out"):
    tracks("view_zoom_" + way, *[{**m, "space": {**m["space"], "use_zoom_to_mouse": on}, "props": {"location": [0.3, 0.8]}} for m in LOOKED + MASKED[:4] for on in (False, True)], {"clip": SOME, "space": {"zoom_percentage": 10}}, {"clip": SOME, "space": {"zoom_percentage": 400}, "props": {"location": [1.5, -0.5]}})
tracks("view_zoom_ratio", *[{**m, "props": {"ratio": f}} for m in LOOKED for f in (0.25, 2)], {"clip": SOME, "space": MOVED_VIEW, "props": {"ratio": 5000}}, {"clip": SOME, "space": MOVED_VIEW, "props": {"ratio": 0.001}})
tracks("lock_selection_toggle", *LOOKED, *MASKED)
tracks("mode_set", *each("mode", ("TRACKING", "MASK"), {"clip": clip()}, {"clip": clip(), "space": {"view": "GRAPH"}, "view": [0, 16, -5, 5]}, {"clip": ONLY_TRACKS, "mask": mask()}))
tracks("cursor_set", *[{**m, "props": {"location": [0.25, 1.5]}} for m in ({"clip": clip()}, {"clip": clip(), "space": {"pivot_point": "CURSOR"}}, {"clip": ONLY_TRACKS, "mask": mask()})])
tracks("change_frame", *[{"clip": clip(), "props": {"frame": f}} for f in (17, 0, -5)])
tracks("set_scene_frames", {"clip": clip()}, {"clip": {**clip(), "frame_start": 21}})

# The graph. Its view shows some frames sideways and some pixels in a frame upwards.
GRAPH = {"view": "GRAPH"}
BOTH = {**GRAPH, "show_graph_tracks_error": True}
CHART = [0, 16, -5, 5]
KNOTS = [["knots", ["C", [0, 1, 2, 0, 0, 3, 0]]], ["knots", ["D", [0, 3, 1]]]]
charted = lambda **k: {"clip": clip(D={"hide": True}, E=WHOLE), "view": CHART, "active": "C", "steps": KNOTS, "space": GRAPH, **k}
MISSED = [["clip.solve_camera", {}], ["move", ["P3", 5, [0.3, 0.6]]], ["move", ["P7", 9, [0.5, 0.45]]]]
solved = {"clip": shot(), "view": [0, 14, -20, 20], "active": "P3", "steps": MISSED, "space": BOTH, "range": [1, 12]}
bent = shot(bend=(-0.05, 0.0))
bent["camera"]["k1"] = -0.05
SHOWN = [charted(), charted(active="B"), charted(space={**GRAPH, "show_graph_only_selected": True}), charted(space={**GRAPH, "show_graph_hidden": True}), charted(clip={**clip(), "frame_start": 5})]
tracks("graph_select", *[{**m, "props": {"location": q, "extend": e}} for m in SHOWN for q in ([2, -0.6], [2.02, -1.1], [8, -0.5], [6.5, 1.4], [3, 1.4], [12, 0.1]) for e in (False, True)])
tracks("graph_select_box", *[{**m, "props": {"xmin": a, "xmax": b, "ymin": 200, "ymax": 800, "extend": e, "deselect": d, "wait_for_input": False}} for m in SHOWN[:2] + SHOWN[4:] for a, b in ((100, 900), (700, 720)) for e, d in ((True, False), (False, False), (True, True))], {**charted(), "active": None, "props": {"xmax": 900, "ymax": 900, "wait_for_input": False}})
tracks("graph_select_all_markers", *each("action", ("TOGGLE", "SELECT", "DESELECT", "INVERT"), charted(), charted(active="B")))
tracks("graph_delete_curve", charted(), charted(active="A"))
tracks("graph_delete_knot", charted(), charted(active="D"), charted(active="A"))
tracks("graph_disable_markers", *each("action", ("DISABLE", "ENABLE", "TOGGLE"), charted(), charted(clip=clip(C={"lock": True}))))
tracks("graph_center_current_frame", charted(frame=7), charted(frame=40))
tracks("graph_view_all", *[{**m, "range": [3, 40]} for m in SHOWN], charted(clip={"file": SHOT}, active=None, steps=[]))
# The dopesheet, whose lines are 18 high from 31 below the top.
LIST = {"view": "DOPESHEET"}
SHEET = clip(B={"lock": True}, D={"hide": True}, E=WHOLE)
SHEET["tracks"]["b"] = {"markers": path([2, 3, 4, 8, 9, 10], 0.1, 0.1)}
listed = lambda **k: {"clip": {**SHEET, "dopesheet": {"sort_method": "NAME", "use_invert_sort": False, **k}}, "view": [0, 20, -100, 0], "space": LIST}
SORTS = [listed(sort_method=m, use_invert_sort=i) for m in ("NAME", "LONGEST", "TOTAL", "AVERAGE_ERROR", "START", "END") for i in (False, True)]
line = lambda i: [5, -23 - 2 - 18 * i - 4]
tracks("dopesheet_select_channel", *[{**m, "props": {"location": line(i)}} for m in SORTS for i in (0, 2, 5)], *[{**listed(**k), "steps": [["clip.dopesheet_select_channel", {"location": line(1)}]], "props": {"location": line(i), "extend": e}} for k in ({}, {"show_only_selected": True}, {"show_hidden": True}) for i in (1, 3) for e in (False, True)],
       {"clip": {**shot(0.05), "dopesheet": {"use_invert_sort": True}}, "view": [0, 20, -100, 0], "space": LIST, "steps": [["clip.solve_camera", {}]], "props": {"location": line(3)}}, tolerance=(1e-3, 1e-3))
tracks("dopesheet_view_all", listed(), listed(show_only_selected=True), {**listed(), "clip": {"file": SHOT}}, {**listed(), "clip": {**SHEET, "tracks": {"b": SHEET["tracks"]["b"]}}})
# How far a solution misses the tracks is as exact as the solution.
tracks("graph_view_all", solved, {**solved, "clip": bent}, {**solved, "clip": shot(aspect=1.5)}, tolerance=(1e-4, 1e-4))
checks[-1]["name"] = "graph_view_all solved"
for by_angle, name in ((False, "stabilize_2d"), (True, "stabilize_2d_rotation")):
    index = "active_rotation_track_index" if by_angle else "active_track_index"
    tracks(name + "_add", {"clip": PARTS}, {"clip": picked("D", "E", "F")})
    tracks(name + "_remove", {"clip": clip()}, {"clip": clip(), "stabilization": {index: 1}}, {"clip": clip(), "stabilization": {index: 5}})
    tracks(name + "_select", {"clip": clip()}, {"clip": clip(C={"hide": True})})

with open(os.path.join(HERE, "parity.json"), "w") as f:
    f.write('{\n "port": {"entry": "tracking_check.main"},\n "checks": [\n  ' + ",\n  ".join(json.dumps(c) for c in checks) + "\n ]\n}\n")
print(len(checks), "checks", sum(len(c["cases"]) for c in checks), "cases")
