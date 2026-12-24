#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes ../parity.json and scenes/: which operator runs on which scene.

    python3 pkg/objects/parity/checks.py

There are no expected results here: Blender gives them when the checks run. See oracle.py.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SCENES, CHECKS = {}, []
MESHES = {n: "fixture:" + n for n in ("cube", "cube_uv", "plane", "cylinder", "suzanne", "loose_parts", "torus", "three_fins", "grid", "concave")}
# Positions and matrices are f32. A few products of numbers below 10 lose a few units in the last place.
TOLERANCE = {"abs": 2e-6, "rel": 2e-6}


def check(name, feature, cases, scene="yard", tolerance=TOLERANCE, sweep=(), **shared):
    """shared goes into the case all cases have in common."""
    c = {"name": name, "driver": "./parity/oracle.py:scene", "feature": feature, "tolerance": tolerance}
    if sweep:
        c["sweep"] = list(sweep)
    used = SCENES[scene]
    c["case"] = {"scene": "./parity/scenes/%s.json" % scene, "fields": "./parity/fields.json",
                 "meshes": {d["mesh"]: MESHES[d["mesh"]] for d in used.get("data", ()) if "mesh" in d}, **shared}
    c["cases"] = cases
    CHECKS.append(c)


def op(id, *cases, name=None, **shared):
    """An operator: each case is its properties, or a whole case when it has a key of one."""
    whole = ("clipboard", "miscounted", "props", "set", "layer", "before", "refused", "call", "context")
    full = [c if any(k in c for k in whole) else {"props": c} for c in cases or [{}]]
    check(name or id.replace(".", " "), "op." + id, full, **shared)


def at(x, y, z, turn=(0, 0, 0), size=(1, 1, 1), **more):
    return {"location": [x, y, z], "rotation_euler": list(turn), "scale": list(size), **more}


# --- scenes -----------------------------------------------------------------------------------

# A bit of everything: nested collections, a family, shared data, shared materials, names with sides.
SCENES["yard"] = {
    "data": [
        {"kind": "Material", "name": "Red"}, {"kind": "Material", "name": "Blue"},
        {"kind": "Mesh", "name": "Box", "mesh": "cube", "materials": ["Red"]},
        {"kind": "Mesh", "name": "Sheet", "mesh": "plane", "materials": ["Blue", "Red"]},
        {"kind": "Mesh", "name": "Tin", "mesh": "cylinder"},
        {"kind": "Curve", "name": "Wire", "splines": [{"points": [{"co": [0, 0, 0], "handle_left": [-1, 0, 0], "handle_right": [1, 0, 0], "weight_softbody": 1},
                                                                  {"co": [3, 1, 0], "handle_left": [2, 1, 0.5], "handle_right": [4, 1, -0.5], "weight_softbody": 0.5}]}]},
        {"kind": "Curve", "name": "Words", "type": "FONT"},
        {"kind": "Curve", "name": "Skin", "type": "SURFACE"},
        {"kind": "Light", "name": "Bulb", "type": "POINT"}, {"kind": "Light", "name": "Day", "type": "SUN"},
        {"kind": "Light", "name": "Bulb 2", "type": "POINT"},
        {"kind": "Camera", "name": "Lens"},
    ],
    "objects": [
        {"name": "House", "data": "Mesh/Box", "props": at(1, 2, 0, (0.1, 0.2, 0.3), (2, 1, 1.5), pass_index=3)},
        {"name": "Door.L", "data": "Mesh/Sheet", "props": at(1, 0, 1, (0, 0.4, 0), parent="@House", pass_index=3)},
        {"name": "Door.R", "data": "Mesh/Sheet", "props": at(-1, 0, 1, (0, -0.4, 0), parent="@House", color=[0.2, 0.4, 0.6, 1])},
        {"name": "Knob", "data": "Mesh/Tin", "props": at(0, 0.5, 0, (0, 0, 1), (0.1, 0.1, 0.2), parent="@Door.L")},
        {"name": "Shed", "data": "Mesh/Box", "props": at(6, -2, 0.5, (0, 0, 0.7), color=[0.2, 0.4, 0.602, 1])},
        {"name": "Fence", "data": "Curve/Wire", "props": at(-4, 0, 0)},
        {"name": "Sign", "data": "Curve/Words", "props": at(-4, 0, 2, (1.5, 0, 0))},
        {"name": "Roof", "data": "Curve/Skin", "props": at(0, 0, 4)},
        {"name": "Lamp.L", "data": "Light/Bulb", "props": at(2, -3, 4)},
        {"name": "Lamp.R", "data": "Light/Bulb 2", "props": at(-2, -3, 4)},
        {"name": "Sun", "data": "Light/Day", "props": at(0, 0, 9, (0.5, 0.2, 0))},
        {"name": "Camera", "data": "Camera/Lens", "props": at(7, -7, 5, (1.1, 0, 0.8))},
        {"name": "Handle", "props": at(0, 0, 0, empty_display_type="CUBE", empty_display_size=2)},
        {"name": "Copies", "props": at(9, 9, 0, instance_type="COLLECTION")},
        {"name": "Copies 2", "props": at(9, 5, 0, instance_type="COLLECTION")},
        {"name": "Gone", "data": "Mesh/Tin", "props": at(0, 0, -3, hide_viewport=True)},
        {"name": "Fixed", "data": "Mesh/Tin", "props": at(0, 0, -6, hide_select=True)},
    ],
    "collections": [
        {"name": "Garden", "objects": ["House", "Door.L", "Door.R", "Knob"]},
        {"name": "Lights", "in": "Collection/Garden", "objects": ["Lamp.L", "Lamp.R", "Sun"]},
        {"name": "Far", "objects": ["Shed", "Fence", "House"]},
        {"name": "Locked", "objects": ["Roof"], "props": {"hide_select": True}},
        {"name": "Loose", "in": "", "objects": ["Knob"]},
    ],
    "scenes": [{"name": "Scene", "objects": ["Handle", "Camera", "Copies", "Copies 2", "Sign", "Gone", "Fixed"], "props": {"camera": "@Camera", "cursor.location": [1, 2, 3]}}],
    "layer": {"select": ["House", "Lamp.L"], "active": "House"},
}
for o in SCENES["yard"]["objects"]:
    if o["name"].startswith("Copies"):
        o["props"]["instance_collection"] = "@Collection/Lights"

SCENES["two scenes"] = {**SCENES["yard"], "scenes": SCENES["yard"]["scenes"] + [{"name": "Other", "objects": ["House", "Shed", "Camera"]}]}
# Shapes that are not alike on both sides, with materials, UVs and weights.
SCENES["odd shapes"] = {
    "data": [
        {"kind": "Material", "name": "Red"}, {"kind": "Material", "name": "Blue"}, {"kind": "Material", "name": "Green"},
        {"kind": "Mesh", "name": "Box", "mesh": "cube_uv", "materials": ["Red"]}, {"kind": "Mesh", "name": "Face", "mesh": "suzanne", "materials": ["Blue", "Red"]},
        {"kind": "Mesh", "name": "Bits", "mesh": "loose_parts"},
        SCENES["yard"]["data"][5], {"kind": "Curve", "name": "Twig", "materials": ["Green"], "splines": [
            {"points": [{"co": [0, 0, 0], "handle_left_type": "AUTO", "handle_right_type": "AUTO", "handle_left": [-1, 0, 0], "handle_right": [1, 0, 0], "weight_softbody": 1},
                        {"co": [1, 2, 0], "handle_left_type": "VECTOR", "handle_right_type": "ALIGNED", "handle_left": [1, 1, 0], "handle_right": [2, 2, 1], "weight_softbody": 1},
                        {"co": [3, 1, 1], "handle_left_type": "AUTO", "handle_right_type": "FREE", "handle_left": [2, 1, 0], "handle_right": [4, 1, 0], "weight_softbody": 1}]},
            {"type": "NURBS", "points": [{"co": [0, 0, i, 1], "weight_softbody": 1, "radius": 1} for i in range(4)]}]},
    ],
    "objects": [
        {"name": "House", "data": "Mesh/Box", "props": at(1, 2, 0, (0.1, 0.2, 0.3), (2, 1, 1.5)), "groups": {"Up": [0, 0, 0, 1, 1, 0.5, 0, 0], "Left": [1, 0, 0, 0, 0.25, 0, 0, 0]}},
        {"name": "Head", "data": "Mesh/Face", "props": at(-3, 0, 1, (0.5, 0, 0.2), (1, 1, 1)), "groups": {"Left": [0, 0.5, 1]}},
        {"name": "Shed", "data": "Mesh/Bits", "props": at(5, 0, 0, (0, 0, 1), (1, -1, 1))},
        {"name": "Door.L", "data": "Mesh/Face", "props": at(1, 0, 1, (0, 0.4, 0), parent="@House")},
        {"name": "Fence", "data": "Curve/Wire", "props": at(-4, 1, 0, (0, 0, 0.5))}, {"name": "Hedge", "data": "Curve/Twig", "props": at(2, 1, 0, (0.3, 0, 0), (2, 2, 2))},
        {"name": "Handle", "props": at(0, 0, 0)},
    ],
    "collections": [{"name": "Garden", "objects": ["House", "Door.L"]}],
    "scenes": [{"name": "Scene", "objects": ["Head", "Shed", "Fence", "Hedge", "Handle"], "props": {"cursor.location": [1, 2, 3]}}],
    "layer": {"select": ["House"], "active": "House"},
}

SCENES["uv maps"] = {**SCENES["odd shapes"], "data": SCENES["odd shapes"]["data"] + [{"kind": "Mesh", "name": "Plain", "mesh": "cube"}],
                     "objects": SCENES["odd shapes"]["objects"] + [{"name": "Twin", "data": "Mesh/Plain", "props": at(0, 9, 0)}],
                     "collections": [{"name": "Garden", "objects": ["House", "Door.L", "Twin"]}]}

# Objects that have more to pass on: modifiers, constraints and collections for light linking.
MORE = {
    "House": {"modifiers": [{"name": "Mirror", "type": "MIRROR", "props": {"use_axis": [False, True, False], "mirror_object": "@Handle", "merge_threshold": 0.25}}, {"name": "Rows", "type": "ARRAY", "props": {"count": 3, "show_render": False}}],
              "constraints": [{"name": "Look", "type": "TRACK_TO", "props": {"target": "@Handle", "enabled": False, "track_axis": "TRACK_X"}}],
              "props": {"light_linking.receiver_collection": "@Collection/Far", "light_linking.blocker_collection": "@Collection/Locked"}},
    "Fence": {"modifiers": [{"name": "Old", "type": "ARRAY"}]},
    "Sun": {"constraints": [{"name": "Turn", "type": "LOCKED_TRACK", "props": {"target": "@House", "enabled": False, "influence": 0.5}}, {"name": "Face", "type": "DAMPED_TRACK", "props": {"target": "@Knob", "enabled": False}}]},
}
SCENES["linked"] = {**SCENES["two scenes"], "objects": [{**o, **MORE.get(o["name"], {}), "props": {**o["props"], **MORE.get(o["name"], {}).get("props", {})}} for o in SCENES["yard"]["objects"]]}

# One of every other kind of data, as Blender makes it.
SCENES["all kinds"] = {**SCENES["yard"], "data": SCENES["yard"]["data"] + [
    {"kind": "Armature", "name": "Bones"}, {"kind": "Lattice", "name": "Cage"}, {"kind": "MetaBall", "name": "Drop"}, {"kind": "Speaker", "name": "Horn"}, {"kind": "LightProbe", "name": "Probe", "type": "SPHERE"},
    {"kind": "Curves", "name": "Hair"}, {"kind": "PointCloud", "name": "Dust"}, {"kind": "Volume", "name": "Fog"}, {"kind": "GreasePencil", "name": "Ink"}]}

# Instancers of every kind, one inside another.
SCENES["instancers"] = {**SCENES["yard"], "objects": [{**o, "props": {**o["props"], **({"instance_collection": "@Collection/Garden"} if o["name"] == "Copies 2" else {}), **({"instance_type": "FACES"} if o["name"] == "House" else {})}} for o in SCENES["yard"]["objects"]] + [
    {"name": "Nest", "props": at(1, 1, 1, (0.2, 0, 0.4), (2, 2, 2), instance_type="COLLECTION", instance_collection="@Collection/Crates")}],
    "collections": SCENES["yard"]["collections"] + [{"name": "Crates", "in": "", "objects": ["Shed", "Copies"], "props": {"instance_offset": [1, 0, 2]}}],
    "scenes": [{**SCENES["yard"]["scenes"][0], "objects": SCENES["yard"]["scenes"][0]["objects"] + ["Nest"]}]}
# Curves of every thickness, beside meshes with loose edges and with modifiers.
SCENES["to convert"] = {**SCENES["linked"], "data": SCENES["yard"]["data"] + [{"kind": "Mesh", "name": "Pieces", "mesh": "loose_parts", "materials": ["Red"]}] + [
    {"kind": "Curve", "name": n, "materials": ["Blue", "Red"], "splines": SCENES["odd shapes"]["data"][7]["splines"], "props": p} for n, p in (
        ("Line", {}), ("Tube", {"bevel_depth": 0.2, "bevel_resolution": 2, "use_fill_caps": True}), ("Strip", {"extrude": 0.3, "offset": 0.1}), ("Cone", {"bevel_depth": 0.1}), ("Rail", {"bevel_mode": "OBJECT"}))],
    "objects": SCENES["linked"]["objects"] + [{"name": n, "data": "Curve/" + n, "props": at(i, 15, 1, (0, 0, i))} for i, n in enumerate(("Line", "Tube", "Strip", "Cone", "Rail"))] + [
        {"name": "Tube 2", "data": "Curve/Tube", "props": at(9, 15, 1)}, {"name": "Pieces", "data": "Mesh/Pieces", "props": at(4, 4, 4)}],
    "scenes": [{**SCENES["yard"]["scenes"][0], "objects": SCENES["yard"]["scenes"][0]["objects"] + ["Line", "Tube", "Strip", "Cone", "Rail", "Tube 2", "Pieces"]}]}
SCENES["pictures"] = {**SCENES["yard"], "data": SCENES["yard"]["data"] + [{"kind": "Image", "name": "Photo", "props": {"source": "GENERATED", "generated_type": "BLANK"}}, {"kind": "Speaker", "name": "Horn"}], "objects": SCENES["yard"]["objects"] + [{"name": "Horn", "data": "Speaker/Horn"}],
                      "scenes": [{**SCENES["yard"]["scenes"][0], "objects": SCENES["yard"]["scenes"][0]["objects"] + ["Horn"]}]}

# An object of every kind that has modes, two of those that go into them together.
OF_KIND = {"Bones": "Armature", "Bones 2": "Armature", "Cage": "Lattice", "Drop": "MetaBall", "Hair": "Curves", "Dust": "PointCloud", "Ink": "GreasePencil", "Ink 2": "GreasePencil", "Fog": "Volume"}
SCENES["every mode"] = {**SCENES["all kinds"], "data": SCENES["all kinds"]["data"] + [{"kind": "Armature", "name": "Bones 2"}, {"kind": "GreasePencil", "name": "Ink 2"}], "objects": SCENES["yard"]["objects"] + [{"name": n, "data": k + "/" + n, "props": at(i, 12, 0)} for i, (n, k) in enumerate(OF_KIND.items())],
                        "scenes": [{**SCENES["yard"]["scenes"][0], "objects": SCENES["yard"]["scenes"][0]["objects"] + list(OF_KIND)}]}

SOME = {"select": ["Door.L", "Shed"], "active": "Door.L"}
HIDDEN = {"select": ["Knob"], "active": "Knob", "hide": ["Sun", "Shed", "House"]}
AWAY = {"exclude": ["Garden"], "select": ["Shed"], "active": "Shed"}

# --- selecting --------------------------------------------------------------------------------

PEOPLE = (SOME, HIDDEN, AWAY)
op("object.select_all", *[{"props": {"action": a}, "layer": s} for a in ("TOGGLE", "SELECT", "DESELECT", "INVERT") for s in PEOPLE],
   {"props": {"action": "TOGGLE"}, "layer": {"select": []}}, {"props": {"action": "INVERT"}, "layer": {"select": ["Sign"], "hide_collections": ["Garden"]}})
TYPES = ("MESH", "CURVE", "SURFACE", "META", "FONT", "CURVES", "POINTCLOUD", "VOLUME", "GREASEPENCIL", "ARMATURE", "LATTICE", "EMPTY", "LIGHT", "LIGHT_PROBE", "CAMERA", "SPEAKER")
op("object.select_by_type", *[{"props": {"type": t, "extend": e}, "layer": SOME} for t in TYPES for e in (False, True)])
op("object.select_pattern", *[{"props": {"pattern": p, "extend": e, "case_sensitive": s}} for p in ("*", "D*", "d*", "*.L", "?h*", "[A-F]*", "[!A-F]*", "*[ns]", "Nothing", "*o*r*") for e, s in ((False, False), (True, True))])
op("object.select_hierarchy", *[{"props": {"direction": d, "extend": e}, "layer": {"select": n, "active": n[0]}} for d in ("PARENT", "CHILD") for e in (False, True) for n in (["Door.L"], ["Door.L", "Knob"], ["House", "Door.L"], ["Knob", "Shed", "House"])])
op("object.select_grouped", *[{"props": {"type": t, "extend": e}, "layer": {"select": n, "active": n[0]}, **({"refused": True} if e and n == ["Fence"] else {})}
                              for t, n in (("CHILDREN_RECURSIVE", ["House"]), ("CHILDREN", ["House"]), ("PARENT", ["Knob", "Shed"]), ("SIBLINGS", ["Door.L", "Sun"]), ("SIBLINGS", ["Shed"]), ("TYPE", ["Shed"]),
                                           ("TYPE", ["Fence"]), ("COLLECTION", ["Shed", "Sun"]), ("COLLECTION", ["Lamp.L"]), ("PASS", ["House", "Shed"]), ("PASS", ["Shed"]), ("COLOR", ["Door.R"]), ("LIGHT_TYPE", ["Lamp.L", "Shed"]))
                              for e in (False, True)])
op("object.select_linked", *[{"props": {"type": t, "extend": e}, "layer": {"select": n, "active": n[0]}, **({"refused": True} if e and n == ["Knob"] else {})}
                             for t, n in (("OBDATA", ["House", "Sun"]), ("OBDATA", ["Knob"]), ("MATERIAL", ["Shed"]), ("DUPGROUP", ["Copies"]), ("LIBRARY", ["Shed"]), ("LIBRARY_OBDATA", ["Shed"])) for e in (False, True)])
op("object.select_more", *[{"layer": {"select": n, "active": n[0]}} for n in (["House"], ["Knob"], ["Door.R", "Shed"])])
op("object.select_less", *[{"layer": {"select": n, "active": n[0]}, **({"refused": True} if len(n) == 5 else {})} for n in (["House"], ["House", "Door.L"], ["House", "Door.L", "Door.R", "Knob", "Shed"])])
op("object.select_mirror", *[{"props": {"extend": e}, "layer": {"select": n, "active": n[0]}} for e in (False, True) for n in (["Door.L"], ["Lamp.L", "Door.R", "Shed"])])
op("object.select_random", *[{"props": {"ratio": r, "seed": s, "action": a}, "layer": SOME} for a in ("SELECT", "DESELECT") for r, s in ((0.5, 0), (0.3, 1), (0.8, 12345), (1.0, 7))])
op("object.select_same_collection", *[{"props": {"collection": n}, "layer": SOME} for n in ("Garden", "Lights", "Loose", "Locked")])
op("object.select_camera", {"extend": False}, {"extend": True}, {"props": {}, "set": {"Camera": {"hide_viewport": True}}}, {"props": {}, "set": {"Scene/Scene": {"camera": None}}, "refused": True})
op("object.hide_view_set", {}, {"unselected": True}, {"props": {}, "layer": HIDDEN}, {"props": {}, "layer": AWAY})
op("object.hide_view_clear", *[{"props": {"select": s}, "layer": l} for s in (True, False) for l in (HIDDEN, {"hide": ["Fixed", "Lamp.L", "Roof"], "select": ["Shed"], "active": "Fixed"})])


# --- adding, copying, deleting ----------------------------------------------------------------

PLACES = ({}, {"location": [1, 2, 3], "rotation": [0.1, 0.2, 0.3]}, {"align": "CURSOR"}, {"align": "WORLD", "location": [0, 0, 1]})
TURNED = {"Scene/Scene": {"cursor.rotation_euler": [0.4, 0.5, 0.6], "cursor.location": [3, 2, 1]}}
op("object.empty_add", *[{"props": {"type": t, "radius": r, **p}, "set": TURNED} for t, r, p in zip(
    ("PLAIN_AXES", "ARROWS", "SINGLE_ARROW", "CIRCLE", "CUBE", "SPHERE", "CONE", "IMAGE"), (1, 2, 0.5, 1, 1, 3, 1, 1), PLACES * 2)],
   {"props": {}, "layer": {"collection": "Lights"}})
op("object.light_add", *[{"props": {"type": t, "radius": r, **p}, "set": TURNED} for t in ("POINT", "SUN", "SPOT", "AREA") for r, p in ((1, PLACES[1]), (2.5, PLACES[2]))])
op("object.delete", {}, {"use_global": True}, {"props": {}, "layer": {"select": ["Knob", "Shed", "Camera"], "active": "Knob"}},
   {"props": {"use_global": True}, "layer": {"select": ["Knob", "Shed", "House"], "active": "Camera"}},
   {"props": {}, "set": {"House": {"use_fake_user": True}}}, {"props": {}, "layer": {"select": []}, "refused": True}, scene="two scenes")
op("object.duplicate", *[{"props": {"linked": k}, "layer": l} for k in (False, True)
                         for l in ({}, {"select": ["House", "Door.L", "Door.R", "Knob"], "active": "Door.L"}, {"select": ["Lamp.L", "Camera", "Handle", "Copies", "Fence", "Sign"], "active": "Shed"})])

# --- moving between object and data -----------------------------------------------------------

TURNS = ("XYZ", "QUATERNION", "AXIS_ANGLE", "ZYX")
SWING = [{"House": {"rotation_mode": m, "rotation_quaternion": [0.8, 0.6, 0, 0], "rotation_axis_angle": [0.5, 0.6, 0.8, 0], "delta_location": [1, 2, 3],
                    "delta_rotation_euler": [0.2, 0, 0.1], "delta_rotation_quaternion": [0.6, 0, 0.8, 0], "delta_scale": [2, 1, 1]}} for m in TURNS]
LOCKED = [{"House": {**s["House"], "lock_location": [True, False, False], "lock_rotation": [False, True, False], "lock_scale": [False, False, True], "lock_rotation_w": w, "lock_rotations_4d": f}}
          for s in SWING for w, f in ((False, False), (True, True))]
for part in ("location", "rotation", "scale"):
    op("object.%s_clear" % part, *[{"props": {"clear_delta": d}, "set": s} for d in (False, True) for s in SWING + LOCKED], {"props": {}, "layer": {"select": ["Door.L", "Knob", "Camera"]}},
       {"props": {}, "layer": {"select": []}, "refused": True})
FAMILY = {"select": ["House", "Door.L", "Knob"], "active": "Door.L"}
ALONE = {"House": {"data": "@Mesh/Tin"}, "Knob": {"data": "@Mesh/Sheet"}, "Door.L": {"data": "@Mesh/Box"}}
op("object.transform_apply",
   *[{"props": {"location": l, "rotation": r, "scale": s}, "layer": {"select": ["Shed"], "active": "Shed"}, "before": [["object.make_single_user", {"obdata": True}]]}
     for l in (False, True) for r in (False, True) for s in (False, True) if l or r or s],
   *[{"props": {"location": l, "rotation": r, "scale": s}, "layer": FAMILY, "before": [["object.make_single_user", {"obdata": True}]]} for l, r, s in ((True, True, True), (False, True, True), (False, False, True), (True, False, False))],
   *[{"props": {"isolate_users": True}, "layer": {"select": ["House"], "active": "House"}, "set": s} for s in SWING],
   *[{"props": {"isolate_users": True, "corrective_flip_normals": f}, "layer": {"select": ["Shed"], "active": "Shed"}, "set": {"Shed": {"scale": [-1, 2, 1]}}} for f in (True, False)],
   {"props": {}, "layer": {"select": ["Shed"], "active": "Shed"}, "refused": True},
   *[{"props": {"properties": k}, "layer": {"select": ["Fence", "Handle"], "active": "Fence"}, "set": {"Fence": {"scale": [2, 2, 2]}, "Handle": {"scale": [1, 3, 2]}}} for k in (True, False)],
   {"props": {}, "layer": {"select": ["Fence"], "active": "Fence"}, "set": {"Fence": {"scale": [2, 1, 0.5], "rotation_euler": [0.4, 0.5, 0.6]}}},
   {"props": {"location": False, "rotation": False}, "layer": {"select": ["Sign"], "active": "Sign"}, "set": {"Sign": {"scale": [2, 2, 2]}}},
   {"props": {}, "layer": {"select": ["Sign"], "active": "Sign"}, "refused": True}, {"props": {}, "layer": {"select": ["Sun"], "active": "Sun"}, "refused": True})
op("object.origin_set",
   *[{"props": {"type": t, "center": m}, "layer": l} for t in ("GEOMETRY_ORIGIN", "ORIGIN_GEOMETRY", "ORIGIN_CURSOR", "ORIGIN_CENTER_OF_MASS", "ORIGIN_CENTER_OF_VOLUME") for m in ("MEDIAN", "BOUNDS")
     for l in ({"select": ["House", "Fence"], "active": "House"}, {"select": ["Head"], "active": "Head"})],
   {"props": {"type": "ORIGIN_GEOMETRY"}, "layer": {"select": ["Handle", "Shed"], "active": "Shed"}}, {"props": {}, "layer": {"select": ["Handle"], "active": "Handle"}}, scene="odd shapes")
op("object.make_single_user", *[{"props": {"type": t, **p}, "layer": {"select": ["House", "Door.L", "Fence"], "active": "House"}} for t in ("SELECTED_OBJECTS", "ALL")
                                for p in ({"object": True}, {"object": True, "obdata": True}, {"obdata": True, "material": True}, {"obdata": True})], scene="two scenes")
op("object.shade_smooth", {}, {"keep_sharp_edges": False}, {"props": {}, "layer": {"select": ["Handle"]}, "refused": True}, scene="odd shapes", layer={"select": ["Head", "Fence"], "active": "Head"})
op("object.shade_flat", {}, {"keep_sharp_edges": False}, scene="odd shapes", layer={"select": ["Head", "Fence"], "active": "Head"}, before=[["object.shade_smooth_by_angle", {"angle": 0.4}]])
op("object.shade_smooth_by_angle", *[{"angle": a, "keep_sharp_edges": k} for a in (0, 0.3, 0.8, 1.6, 3.1415) for k in (True, False)], {"props": {"angle": 0.2, "keep_sharp_edges": False}, "before": [["object.shade_smooth_by_angle", {"angle": 0.1}]]},
   scene="odd shapes", layer={"select": ["Head", "House"], "active": "Head"})
op("object.join", {"props": {}, "layer": {"select": ["House", "Head", "Shed"], "active": "House"}}, {"props": {}, "layer": {"select": ["House", "Head"], "active": "Head"}},
   {"props": {}, "layer": {"select": ["Door.L", "House"], "active": "Door.L"}}, {"props": {}, "layer": {"select": ["Shed", "Head", "Handle"], "active": "Shed"}},
   {"props": {}, "layer": {"select": ["Shed"], "active": "Shed"}, "refused": True}, {"props": {}, "layer": {"select": ["Fence", "Hedge"], "active": "Fence"}},
   {"props": {}, "layer": {"select": ["Fence", "Hedge", "Head"], "active": "Hedge"}, "set": {"Curve/Wire": {"bevel_depth": 0.2}, "Curve/Twig": {"bevel_depth": 0.1}}},
   {"props": {}, "layer": {"select": ["Fence", "Hedge"], "active": "Fence"}, "set": {"Curve/Wire": {"dimensions": "2D", "fill_mode": "NONE"}}},
   scene="odd shapes")

# --- collections ------------------------------------------------------------------------------

for verb in ("move", "link"):
    op("object.%s_to_collection" % verb, {"collection_uid": "#Collection/Far"}, {"collection_uid": "#Collection/Lights", "is_new": True, "new_collection_name": "Far"},
       {"props": {"collection_uid": "#Collection/Far", "is_new": True}, "layer": {"select": ["Door.R", "Knob", "Sun"], "active": "Knob"}},
       {"props": {"collection_uid": "#Collection/Locked"}, "layer": {"select": ["Handle", "Camera"], "active": "Camera"}}, {"props": {"collection_uid": "#Collection/Far"}, "layer": {"select": []}})


ALL = "All Collections"
ONES = ({"select": ["Shed", "Lamp.L"], "active": "House"}, {"select": ["House", "Camera", "Knob"], "active": "Knob"}, {"select": ["Handle", "Sun"], "active": "Handle"})
op("collection.create", {}, {"name": "Garden"}, {"props": {"name": "New"}, "layer": {"select": []}})
op("collection.objects_add_active", *[{"props": n, "layer": l} for l in ONES for n in ({}, {"collection": ALL}) if not n or l != ONES[2]], {"props": {"collection": "Garden"}, "layer": ONES[0]},
   {"props": {"collection": "Lights"}, "layer": {"select": ["Copies", "Sign"], "active": "Sun"}})
op("collection.objects_remove", *[{"props": n, "layer": l} for l in ONES for n in ({}, {"collection": ALL}) if not n or l != ONES[2]], {"props": {"collection": "Garden"}, "layer": ONES[0]}, {"props": {}, "layer": {"select": [], "active": "House"}, "refused": True})
op("collection.objects_remove_active", *[{"props": n, "layer": l} for l in ONES for n in ({}, {"collection": ALL}) if not n or l != ONES[2]], {"props": {"collection": "Garden"}, "layer": ONES[0]})
op("collection.objects_remove_all", *[{"layer": l} for l in ONES])
op("object.collection_add", *[{"layer": l} for l in ONES])
op("object.collection_link", *[{"props": {"collection": n}, "layer": l} for l in ONES for n in ("Far", "Loose")], {"props": {"collection": "Lights"}, "layer": {"active": "Copies"}, "refused": True})
op("object.collection_remove", *[{"context": {"collection": "@Collection/" + n}, "layer": l} for l in ONES for n in ("Far", "Loose", "Garden")])
op("object.collection_unlink", *[{"context": {"collection": "@Collection/" + n}} for n in ("Far", "Loose", "Garden", "Lights")])
op("object.collection_objects_select", *[{"context": {"collection": "@Collection/" + n}} for n in ("Far", "Loose", "Garden", "Lights")])
op("object.hide_collection", *[{"props": {"collection_index": i, "extend": e}, "layer": l} for i in range(5) for e in (False, True) for l in ({}, {"hide_collections": ["Garden", "Far"]})], {"props": {"collection_index": 9}, "refused": True})
op("object.collection_instance_add", *[{"props": {"collection": "Far", **p}, "set": TURNED} for p in PLACES[:3]], {"collection": "Loose", "scale": [2, 3, 1]}, {"session_uid": "#Collection/Lights"}, {"name": "Lights"},
   {"props": {"collection": "Garden"}, "layer": {"collection": "Lights"}})
op("object.collection_external_asset_drop", {"session_uid": "#Collection/Far"}, {"session_uid": "#Collection/Loose", "location": [1, 2, 3], "rotation": [1, 0, 0]},
   *[{"props": {"session_uid": "#Collection/Far", "use_instance": False, "location": [1, 2, 3], "rotation": r}, "layer": {"select": ["House", "Door.L", "Shed"]}, "set": {"Collection/Far": {"instance_offset": [0, 1, 0]}}} for r in ([0, 0, 0], [0.5, 0.2, 0.1])])
for what in ("from_cursor", "from_object", "to_cursor"):
    op("object.instance_offset_" + what, *[{"context": {"collection": "@Collection/" + n}, "layer": {"active": "Door.L"}, "set": {"Collection/Far": {"instance_offset": [4, 5, 6]}}} for n in ("Garden", "Far")])

# --- scenes and view layers -------------------------------------------------------------------

SCENES["two layers"] = {**SCENES["two scenes"], "scenes": [
    {**SCENES["yard"]["scenes"][0], "markers": [{"name": "A", "frame": 1, "select": True}, {"name": "B", "frame": 30, "camera": "Camera"}],
     "layers": [{"name": "ViewLayer", "aovs": ["Dirt", "Paint", "Rust"], "lightgroups": ["Key", "Rim", "Unused"], "props": {"active_aov_index": 1, "active_lightgroup_index": 2, "samples": 5}}, {"name": "Second"}]},
    {"name": "Other", "objects": ["House", "Shed", "Camera"], "props": {"frame_end": 99}}],
    "data": SCENES["yard"]["data"] + [{"kind": "World", "name": "Sky", "props": {"color": [0.1, 0.2, 0.3], "lightgroup": "Key"}}]}
OF_SCENE = {"Scene/Scene": {"world": "@World/Sky", "render.resolution_x": 640, "unit_settings.scale_length": 0.5, "frame_end": 50, "gravity": [0, 0, -5]}}
two = {"scene": "two layers"}
op("scene.new", *[{"props": {"type": t}, "set": s, "layer": l} for t in ("NEW", "EMPTY", "LINK_COPY", "FULL_COPY") for s, l in ((OF_SCENE, {}), ({}, {"exclude": ["Far"], "hide": ["Lamp.R"], "collection": "Lights"}))], **two)
op("scene.delete", {}, {"props": {}, "before": [["scene.new", {"type": "NEW"}]]}, {"props": {}, "before": [["scene.new", {"type": "LINK_COPY"}]]}, **two)
op("scene.view_layer_add", *[{"props": {"type": t}, "layer": l} for t in ("NEW", "COPY", "EMPTY") for l in ({}, {"exclude": ["Lights"], "hide": ["Shed"], "hide_collections": ["Garden"]})], **two)
op("scene.view_layer_remove", {}, {"props": {}, "before": [["scene.view_layer_add", {"type": "COPY"}]]}, **two)
op("scene.view_layer_add_aov", {}, {"props": {}, "before": [["scene.view_layer_add_aov", {}], ["scene.view_layer_add_aov", {}]]}, **two)
op("scene.view_layer_remove_aov", *[{"props": {}, "before": [["scene.view_layer_remove_aov", {}]] * n} for n in range(4)], **two)
op("scene.view_layer_add_lightgroup", {}, {"name": "Fill.1"}, {"props": {"name": "Key"}, "refused": True}, {"props": {}, "before": [["scene.view_layer_add_lightgroup", {}]]}, **two)
op("scene.view_layer_remove_lightgroup", *[{"props": {}, "before": [["scene.view_layer_remove_lightgroup", {}]] * n} for n in range(4)], **two)
GROUPS = {"Lamp.L": {"lightgroup": "Key"}, "Lamp.R": {"lightgroup": "Bounce"}, "Sun": {"lightgroup": "Sunlight"}, "House": {"lightgroup": "Window"}, "Shed": {"lightgroup": "Porch"}, "Scene/Scene": {"world": "@World/Sky"}}
op("scene.view_layer_add_used_lightgroups", {"set": {"Lamp.L": GROUPS["Lamp.L"], "Sun": GROUPS["Sun"]}}, {"set": GROUPS}, **two)
op("scene.view_layer_remove_unused_lightgroups", {"set": GROUPS}, {"set": {"Lamp.L": {"lightgroup": "Rim"}}}, {}, **two)
op("scene.render_view_add", {}, {"props": {}, "before": [["scene.render_view_add", {}]]})
op("scene.render_view_remove", {"props": {}, "refused": True}, {"props": {}, "before": [["scene.render_view_add", {}]]}, {"props": {}, "before": [["scene.render_view_add", {}]] * 2})

# --- markers ----------------------------------------------------------------------------------

SCENES["timeline"] = {**SCENES["two scenes"], "scenes": [
    {"name": "Scene", "objects": SCENES["yard"]["scenes"][0]["objects"], "props": {"camera": "@Lamp.L"},
     "markers": [{"name": "A", "frame": 1, "select": True}, {"name": "B", "frame": 30, "camera": "Camera"}, {"name": "C", "frame": -12, "select": True, "camera": "Lamp.L"},
                                               {"name": "D", "frame": 30, "select": True}, {"name": "E", "frame": 90, "camera": "Sun"}]}, SCENES["two scenes"]["scenes"][1]]}
AT = [{"Scene/Scene": {"frame_current": f}} for f in (1, 7, 30, 120)]
time = {"scene": "timeline", "editor": "TIMELINE"}
op("marker.add", *[{"set": s} for s in (AT[1], AT[3])], {"set": AT[0], "refused": True}, **time)
op("marker.camera_bind", *[{"set": s, "layer": {"active": "Shed"}} for s in AT], {"set": AT[0], "layer": {"active": ""}, "refused": True}, **time)
op("marker.move", *[{"props": {"frames": n}, "set": s} for n in (5, -40, 100) for s in (AT[0], AT[2])], **time)
op("marker.duplicate", *[{"props": {"frames": n}, "set": s} for n in (0, 25) for s in (AT[0], AT[2])], **time)
op("marker.select_all", *[{"props": {"action": a}, "before": b} for a in ("TOGGLE", "SELECT", "DESELECT", "INVERT") for b in ([], [["marker.select_all", {"action": "DESELECT"}]])], **time)
op("marker.select_leftright", *[{"props": {"mode": m, "extend": e}, "set": AT[2]} for m in ("LEFT", "RIGHT", "CLICK_SIDE") for e in (False, True)], **time)
op("marker.delete", {}, {"props": {}, "before": [["marker.select_all", {"action": "INVERT"}]]}, **time)
op("marker.rename", {"name": "Start"}, {}, {"props": {}, "before": [["marker.select_all", {"action": "DESELECT"}]], "refused": True}, **time)
op("marker.make_links_scene", {"scene": "Other"}, {"props": {"scene": "Scene"}, "refused": True}, **time)


# --- the operators written in Python ----------------------------------------------------------

MIXED = {"select": ["House", "Knob", "Handle", "Camera"], "active": "Knob"}
op("object.hide_render_clear_all", {"set": {n: {"hide_render": True} for n in ("House", "Camera", "Gone")}}, scene="two scenes")
op("object.isolate_type_render", {"layer": SOME, "set": {"Door.L": {"hide_render": True}}}, {"layer": {"select": ["Sun"], "active": "Sun", "hide": ["Lamp.L"]}})
op("object.transforms_to_deltas", *[{"props": {"mode": m, "reset_values": r}, "set": s} for m in ("ALL", "LOC", "ROT", "SCALE") for s, r in zip(SWING, (True, False, True, True))],
   {"props": {"mode": "ALL"}, "layer": {"select": []}, "refused": True}, {"props": {"mode": "ROT"}, "set": SWING[1]})
op("object.randomize_transform", *[{"props": {"random_seed": n, "use_delta": d, "loc": [1, 2, 3], "rot": [0.5, 1, 0.2], "scale": [2, 1.5, 3], "scale_even": e}, "layer": MIXED, "set": s}
                                   for n, d, e, s in ((0, False, False, {}), (7, True, True, {}), (10000, False, True, SWING[1]), (3, True, False, SWING[2]), (4, False, False, SWING[2]))],
   {"props": {"use_loc": False, "loc": [1, 1, 1], "rot": [1, 1, 1], "use_scale": False}, "layer": MIXED}, {"props": {"use_rot": False, "scale": [1, 1, 2]}, "layer": MIXED})
op("object.align", *[{"props": {"align_mode": "OPT_%d" % m, "relative_to": "OPT_%d" % r, "align_axis": a, "bb_quality": q}, "layer": MIXED}
                     for m in (1, 2, 3) for r in (1, 2, 3, 4) for a, q in ((["X", "Y", "Z"], True), (["Y"], False))], {"props": {"align_axis": ["X"]}, "layer": {"select": []}, "refused": True})
op("object.join_uvs", {"layer": {"select": ["Head", "House", "Twin", "Shed"], "active": "House"}}, {"layer": {"select": ["Head", "House"], "active": "Head"}}, {"layer": {"select": ["Twin", "House"], "active": "House"}},
   {"layer": {"select": ["Fence"], "active": "Fence"}, "refused": True}, scene="uv maps")
op("object.make_dupli_face", {}, {"layer": {"select": ["House", "Shed", "Door.L", "Copies", "Copies 2", "Sign"], "active": "House", "collection": "Far"}}, {"layer": {"select": ["Fixed", "Knob", "Shed"]}})


# --- linking and adding what is there ---------------------------------------------------------

EVERYTHING = ["House", "Door.L", "Door.R", "Knob", "Shed", "Fence", "Sign", "Roof", "Lamp.L", "Lamp.R", "Sun", "Camera", "Handle", "Copies", "Copies 2"]
TURNED = {"Door.L": {"matrix_parent_inverse": [[1, 0.2, 0, 3], [0, 0.5, 0, 1], [0.3, 0, 2, -1], [0, 0, 0, 1]]}}
PLACE = [[0, -2, 0, 4], [1, 0, 0, 5], [0, 0, 3, -6], [0, 0, 0, 1]]
op("object.origin_clear", {"layer": {"select": ["Door.L", "Knob", "House"]}, "set": TURNED}, {"layer": {"select": ["Door.R"]}, "set": {"Door.R": {"location": [0, 0, 0]}}})
op("object.parent_inverse_apply", *[{"layer": {"select": s}, "set": x} for s in (["Door.L", "Door.R", "Shed"], ["Knob", "House"]) for x in ({}, TURNED, SWING[0])])
op("object.parent_no_inverse_set", *[{"props": {"keep_transform": k}, "layer": {"select": s, "active": a}} for k in (False, True)
                                     for s, a in ((["Shed", "Camera", "House"], "House"), (["Knob", "Lamp.L"], "House"), (["House", "Door.L"], "Fence"))],
   {"layer": {"select": ["Knob", "House"], "active": "Knob"}, "refused": True})
op("object.track_clear", *[{"props": {"type": t}, "layer": {"select": ["House", "Sun", "Shed"], "active": "Shed"}} for t in ("CLEAR", "CLEAR_KEEP_TRANSFORM")], scene="linked")
op("object.make_links_data", *[{"props": {"type": t}, "layer": {"select": EVERYTHING, "active": a}}
                               for t in ("OBDATA", "MATERIAL", "GROUPS", "MODIFIERS", "CONSTRAINTS", "LIGHT_LINKING", "SHADOW_LINKING") for a in ("House", "Copies", "Door.L", "Sun", "Sign")],
   # Blender forgets to count one user less for the collection that is replaced.
   *[{"props": {"type": "DUPLICOLLECTION"}, "miscounted": ["Lights"], "layer": {"select": EVERYTHING, "active": a}} for a in ("House", "Copies", "Sun")], scene="linked")
op("object.make_links_scene", {"props": {"scene": "Other"}, "layer": {"select": ["House", "Lamp.L", "Handle"]}}, {"props": {"scene": "Other"}, "layer": {"select": []}}, {"props": {"scene": "Scene"}, "refused": True}, scene="two scenes")
op("object.data_instance_add", *[{"props": {"type": t, "name": n, **more}} for t, n, more in (
    ("MESH", "Sheet", {}), ("MESH", "Tin", {"location": [1, 2, 3], "rotation": [0.1, 0.2, 0.3]}), ("CURVE", "Wire", {"align": "CURSOR"}), ("CURVE", "Words", {}), ("CURVE", "Skin", {}), ("LIGHT", "Day", {"scale": [2, 2, 2]}), ("CAMERA", "Lens", {}))],
   *[{"props": {"type": t, "name": n}} for t, n in (("ARMATURE", "Bones"), ("LATTICE", "Cage"), ("META", "Drop"), ("SPEAKER", "Horn"), ("LIGHT_PROBE", "Probe"), ("CURVES", "Hair"), ("POINTCLOUD", "Dust"), ("VOLUME", "Fog"), ("GREASEPENCIL_V3", "Ink"))],
   *[{"props": {"type": t, "name": "Nothing"}, "refused": True} for t in (
       "ACTION", "BRUSH", "CACHEFILE", "COLLECTION", "FONT", "GREASEPENCIL", "IMAGE", "KEY", "LIBRARY", "LINESTYLE", "MASK", "MATERIAL", "MESH", "MOVIECLIP", "NODETREE", "OBJECT", "PAINTCURVE", "PALETTE", "PARTICLE", "SCENE", "SCREEN", "SOUND",
       "TEXT", "TEXTURE", "WINDOWMANAGER", "WORKSPACE", "WORLD")], scene="all kinds")
op("object.add_named", *[{"props": {"name": n, "linked": l, **more}} for n, l, more in (("House", False, {}), ("Door.L", True, {"matrix": PLACE}), ("Knob", False, {"matrix": PLACE}), ("Gone", False, {}), ("Lamp.L", True, {}))],
   {"props": {"name": "Nothing"}, "refused": True})
op("object.transform_to_mouse", *[{"props": {"name": n, "matrix": PLACE}, "layer": {"select": s, "active": "Door.L"}} for n, s in (("", ["Door.L"]), ("House", ["House", "Shed", "Knob"]), ("Camera", ["Door.L", "Lamp.L"]))], {"props": {}})


# --- adding data with something in it ---------------------------------------------------------

op("object.add", *[{"type": t, "radius": r, **PLACES[i % len(PLACES)]} for i, t in enumerate((
    "MESH", "CURVE", "SURFACE", "META", "FONT", "CURVES", "POINTCLOUD", "VOLUME", "GREASEPENCIL", "ARMATURE", "LATTICE", "EMPTY", "LIGHT", "LIGHT_PROBE", "CAMERA", "SPEAKER")) for r in (1, 2.5)])
op("object.armature_add", *[{"radius": r, **p} for r, p in zip((1, 0.3, 2.5, 4), PLACES)])
op("object.metaball_add", *[{"type": t, "radius": r, **PLACES[i % len(PLACES)]} for i, t in enumerate(("BALL", "CAPSULE", "PLANE", "ELLIPSOID", "CUBE")) for r in (2, 0.7)])
op("object.text_add", *[{"size": z, **p} for z, p in zip((1, 0.3, 2.5, 4), PLACES)])
op("object.speaker_add", *PLACES)


# --- modes ------------------------------------------------------------------------------------

MODES = {"House": ("EDIT", "SCULPT", "VERTEX_PAINT", "WEIGHT_PAINT", "TEXTURE_PAINT"), "Bones": ("EDIT", "POSE"), "Hair": ("EDIT", "SCULPT_CURVES"),
         "Ink": ("EDIT", "PAINT_GREASE_PENCIL", "SCULPT_GREASE_PENCIL", "WEIGHT_GREASE_PENCIL", "VERTEX_GREASE_PENCIL"),
         "Fence": ("EDIT",), "Roof": ("EDIT",), "Sign": ("EDIT",), "Drop": ("EDIT",), "Cage": ("EDIT",), "Dust": ("EDIT",)}


def go(*modes):
    return [["object.mode_set", {"mode": m, "toggle": t}] for m, t in modes]


with_others = lambda n: {"select": [n, "House", "Shed", "Door.L", "Bones 2", "Ink 2", "Fence", "Lamp.L"], "active": n}
op("object.mode_set", *[{"props": {"mode": m, "toggle": t}, "layer": with_others(n)} for n, all in MODES.items() for m in all for t in (False, True)],
   # From each mode to the next, and back out.
   *[{"props": {"mode": b, "toggle": t}, "layer": with_others(n), "before": go((a, False))} for n, all in MODES.items() for a, b in zip(all, all[1:] + ("OBJECT",)) for t in (False, True)],
   # Toggling twice goes back to the mode before.
   *[{"props": {"mode": m, "toggle": True}, "layer": with_others(n), "before": go(*steps)} for n, m, steps in (
       ("House", "EDIT", (("SCULPT", False), ("EDIT", True))), ("House", "OBJECT", (("SCULPT", False), ("OBJECT", True))), ("Bones", "POSE", (("EDIT", False), ("POSE", True))), ("Bones", "OBJECT", (("POSE", False), ("OBJECT", False))),
       ("Bones", "EDIT", (("POSE", True), ("EDIT", True))), ("Ink", "EDIT", (("PAINT_GREASE_PENCIL", False), ("EDIT", True))), ("Ink", "PAINT_GREASE_PENCIL", (("PAINT_GREASE_PENCIL", False),)))],
   *[{"props": {"mode": m}, "layer": {"select": [n], "active": n}, "refused": True} for n, m in (("Fog", "EDIT"), ("Lamp.L", "EDIT"), ("Handle", "EDIT"), ("House", "POSE"), ("House", "PARTICLE_EDIT"), ("Bones", "SCULPT"), ("Ink", "EDIT_GPENCIL"))], scene="every mode")
op("object.editmode_toggle", *[{"layer": with_others(n)} for n in MODES], *[{"layer": with_others(n), "before": go(("EDIT", False))} for n in MODES], {"layer": with_others("House"), "before": go(("SCULPT", False))},
   {"layer": {"select": ["Lamp.L"], "active": "Lamp.L"}, "refused": True}, scene="every mode")


# --- parents ----------------------------------------------------------------------------------

GRAFTS = ((["Shed", "Camera", "House"], "House", {}), (["Door.L", "Lamp.R", "Door.R"], "Door.R", {}), (["Shed", "House"], "House", SWING[0]), (["House", "Knob"], "Shed", TURNED))
op("object.parent_set", *[{"props": {"type": t, "keep_transform": k}, "layer": {"select": s, "active": a}, "set": x} for t in ("OBJECT", "VERTEX", "VERTEX_TRI") for k in (False, True) for s, a, x in GRAFTS],
   {"props": {}, "layer": {"select": ["House", "Knob"], "active": "Knob"}, "refused": True}, {"props": {"type": "VERTEX"}, "layer": {"select": ["House", "Camera"], "active": "Camera"}, "refused": True})
op("object.parent_clear", *[{"props": {"type": t}, "layer": {"select": s}, "set": x} for t in ("CLEAR", "CLEAR_KEEP_TRANSFORM", "CLEAR_INVERSE") for s, x in ((["Door.L", "Shed", "Knob"], {}), (["Door.L", "Knob"], TURNED), (["Knob"], SWING[1]), (["Shed"], {}))])
op("object.visual_transform_apply", *[{"layer": {"select": ["House", "Door.L", "Camera"], "active": "House"}, "set": {**s, **t}} for s in SWING for t in ({}, TURNED)], {"layer": {"select": []}, "refused": True}, scene="linked")


# --- kinds of objects -------------------------------------------------------------------------

def kind(name, block, *settings):
    """A kind of object: each of its settings in a copy that Blender makes of the object and its data."""
    check("object " + name, "object." + name, [{"set": {block: s}, "layer": {"select": [block.split("/")[-1] if name == "SPEAKER" else OWNERS[name]]}} for s in ({}, *settings)], scene="pictures", call="object.duplicate")


OWNERS = {"CAMERA": "Camera", "LIGHT": "Lamp.L", "MESH": "House", "EMPTY": "Handle"}
kind("SPEAKER", "Speaker/Horn", {"muted": True, "volume": 0.5, "pitch": 2, "volume_min": 0.1, "volume_max": 0.9}, {"distance_max": 50, "distance_reference": 3, "attenuation": 0.7}, {"cone_angle_outer": 300, "cone_angle_inner": 100, "cone_volume_outer": 0.25})
kind("CAMERA", "Camera/Lens", *[{"type": t, "ortho_scale": 3, "lens": 35} for t in ("PERSP", "ORTHO", "PANO")], *[{"sensor_fit": f, "sensor_width": 24, "sensor_height": 18} for f in ("AUTO", "HORIZONTAL", "VERTICAL")],
     *[{"type": "PANO", "panorama_type": p, "fisheye_fov": 2, "fisheye_lens": 8} for p in ("EQUIRECTANGULAR", "EQUIANGULAR_CUBEMAP_FACE", "MIRRORBALL", "FISHEYE_EQUIDISTANT", "FISHEYE_EQUISOLID", "FISHEYE_LENS_POLYNOMIAL", "CENTRAL_CYLINDRICAL")],
     {"lens_unit": "FOV", "clip_start": 0.5, "clip_end": 20, "shift_x": 0.1, "shift_y": -0.2, "display_size": 2, "passepartout_alpha": 0.9}, {"show_limits": True, "show_mist": True, "show_passepartout": False, "show_name": True, "show_sensor": True},
     {"dof.use_dof": True, "dof.focus_object": "@House", "dof.focus_distance": 3, "dof.aperture_fstop": 1.4, "dof.aperture_blades": 5, "dof.aperture_rotation": 0.3, "dof.aperture_ratio": 1.5})
kind("LIGHT", "Light/Bulb", {"color": [0.1, 0.5, 1], "energy": 250, "specular_factor": 0.5, "diffuse_factor": 0.4, "transmission_factor": 0.3, "volume_factor": 0.2}, {"use_temperature": True, "temperature": 3200, "exposure": 1.5, "normalize": False, "use_shadow": False},
     {"shadow_soft_size": 0.7, "use_soft_falloff": True, "use_custom_distance": True, "cutoff_distance": 12})
kind("MESH", "Mesh/Box", {"remesh_mode": "QUAD", "remesh_voxel_size": 0.3, "remesh_voxel_adaptivity": 0.2}, {"use_mirror_x": True, "use_mirror_y": True, "use_mirror_z": True, "use_auto_texspace": False})
kind("EMPTY", "Object/Handle", *[{"empty_display_type": t, "empty_display_size": 3} for t in ("PLAIN_AXES", "ARROWS", "SINGLE_ARROW", "CIRCLE", "CUBE", "SPHERE", "CONE", "IMAGE")],
     *[{"empty_display_type": "IMAGE", "data": "@Image/Photo", "empty_image_offset": [0.1, -0.3], "empty_image_depth": d, "empty_image_side": s, "show_empty_image_perspective": d == "BACK", "show_empty_image_orthographic": d != "BACK", "show_empty_image_only_axis_aligned": d == "FRONT", "use_empty_image_alpha": True}
       for d, s in (("DEFAULT", "DOUBLE_SIDED"), ("FRONT", "FRONT"), ("BACK", "BACK"))],
     {"instance_type": "COLLECTION", "instance_collection": "@Collection/Far"})
op("object.empty_image_add", *[{"name": "Photo", **p} for p in PLACES], {"props": {"name": "Nothing"}, "refused": True}, {"props": {}, "refused": True}, scene="pictures")
op("object.duplicate", *[{"props": {"linked": l}, "layer": {"select": EVERYTHING + list(OF_KIND)}} for l in (False, True)], name="object duplicate every kind", scene="every mode")
HOUSE = lambda **k: {"House": {"instance_type": "FACES", **k}}
op("object.duplicates_make_real", *[{"props": {"use_base_parent": b, "use_hierarchy": h}, "miscounted": ["Lights", "Garden", "Crates"], "layer": {"select": s}, "set": x} for b in (False, True) for h in (False, True) for s, x in (
    (["Copies", "Shed"], {}), (["Copies 2"], HOUSE(instance_type="NONE")), (["Nest"], {}), (["House"], HOUSE()), (["House"], HOUSE(use_instance_faces_scale=True, instance_faces_scale=0.5)),
    (["House", "Copies"], HOUSE(instance_type="VERTS", use_instance_vertices_rotation=True)))], {"layer": {"select": ["Shed"]}}, scene="instancers")

BALLS = [["object.metaball_add", {"location": [0, 0, 20]}], ["object.metaball_add", {"type": "CUBE", "radius": 1.5, "location": [1.5, 0, 20], "rotation": [0.3, 0.2, 0]}], ["object.select_by_type", {"type": "META"}]]
SHAPED = {"Curve/Cone": {"taper_object": "@Fence"}, "Curve/Rail": {"bevel_object": "@Fence"}}
op("object.convert", *[{"props": {"target": t, "keep_original": k}, "layer": {"select": s, "active": s[0]}, "set": SHAPED} for t in ("MESH", "CURVE", "POINTCLOUD") for k in (False, True) for s in (
       ["House", "Shed", "Camera"], ["Pieces", "Knob"], ["Line", "Tube", "Strip"], ["Tube", "Tube 2", "House"], ["Cone", "Rail"], ["Fence", "Roof", "Handle"], ["Sign"])],
   *[{"props": {"target": "MESH", "keep_original": k}, "before": BALLS, "set": SHAPED} for k in (False, True)], {"props": {}, "layer": {"select": []}, "refused": True}, scene="to convert")


# --- the last of the unit ---------------------------------------------------------------------

op("object.visual_geometry_to_objects", *[{"layer": {"select": s, "active": s[0]}, "set": SHAPED} for s in (
    ["House", "Shed", "Camera"], ["Door.L", "Door.R", "Knob"], ["Line", "Fence", "Roof"], ["Tube", "Tube 2", "Strip"], ["Pieces", "Handle"], ["Shed", "Rail", "Cone"], ["Sign", "House"])], scene="to convert")
op("object.visual_geometry_to_objects", *[{"layer": {"select": s, "active": s[0]}} for s in (["Dust", "Hair", "House"], ["Fog", "Lamp.L"])], name="object visual_geometry_to_objects of new kinds", scene="every mode")
op("object.lattice_add_to_selected", *[{"props": p, "layer": {"select": s, "active": s[0]}} for s in (["House", "Door.L", "Camera"], ["Shed", "Tube"], ["Fence", "Roof"], ["Camera"]) for p in (
    {}, {"margin": 0.5, "resolution_u": 3, "resolution_v": 1, "resolution_w": 4}, {"fit_to_selected": False, "radius": 2, "location": [1, 2, 3], "rotation": [0.1, 0.2, 0.3]}, {"add_modifiers": False})], scene="to convert")
op("object.make_local", *[{"props": {"type": t}, "layer": MIXED} for t in ("SELECT_OBJECT", "SELECT_OBDATA", "SELECT_OBDATA_MATERIAL", "ALL")])
AUTO = [["object.shade_auto_smooth", {"angle": 0.3}]]
op("object.shade_auto_smooth", *[{"props": p, "layer": {"select": ["House", "Fence", "Camera", "Door.L"], "active": "House"}, "before": b} for p in ({}, {"angle": 1.0}, {"use_auto_smooth": False}) for b in ([], AUTO)], scene="linked")
OWN = {"House": {'["weight"]': 2.5, '["count"]': 3, '["title"]': "Home"}, "Mesh/Box": {'["size"]': 0.25}, "Shed": {'["weight"]': 1.5}, "Handle": {'["count"]': 7}}
op("object.assign_property_defaults", *[{"props": {"process_data": d}, "set": OWN, "layer": {"select": [], "active": a}} for d in (True, False) for a in ("House", "Handle")],
   {"props": {}, "set": OWN, "before": go(("POSE", False)), "layer": {"active": "Bones"}}, {"props": {}, "before": go(("EDIT", False)), "layer": {"active": "House"}, "refused": True}, scene="every mode")
op("scene.drop_scene_asset", {"session_uid": "#Scene/Other"}, {"props": {}, "refused": True}, scene="two scenes")

FROM = {"Scene/Scene": {"tool_settings.anim_relative_object": "@Shed", "tool_settings.anim_mirror_object": "@Door.L"}}
PYTHON = "Matrix((\n    (0.0, -2.0, 0.0, 4.0),\n    (1.0, 0.0, 0.5, 5.0),\n    (0.0, 0.0, 3.0, -6.0),\n    (0.0, 0.0, 0.0, 1.0),\n))"
LINES = "0.0 -2.0 0.0 4.0\n1.0 0.0 0.5 5.0\n0.0 0.0 3.0 -6.0\n0.0 0.0 0.0 1.0"
SHOWN = "<Matrix 4x4 (0.6000, -0.8000,  0.0000, 1.0000)\n            (0.8000,  0.6000,  0.0000, 2.0000)\n            (0.0000,  0.0000,  1.0000, 3.0000)\n            (0.0000,  0.0000,  0.0000, 1.0000)>"
op("object.copy_global_transform", *[{"props": {}, "layer": {"active": a}, "set": x} for a in ("House", "Knob", "Camera") for x in ({}, SWING[1])], {"props": {}, "layer": {"active": None}, "refused": True})
op("object.copy_relative_transform", *[{"props": {}, "layer": {"active": a}, "set": x} for a in ("House", "Knob") for x in ({}, FROM)], {"props": {}, "set": {"Scene/Scene": {"camera": None}}, "refused": True})
op("object.paste_transform", *[{"props": {}, "clipboard": t, "layer": {"active": a}, "set": x} for t in (PYTHON, LINES, SHOWN) for a, x in (("Shed", {}), ("Knob", {}), ("House", SWING[1]))],
   *[{"props": {"use_relative": True}, "clipboard": PYTHON, "layer": {"active": "Knob"}, "set": x} for x in ({}, FROM)],
   *[{"props": {"use_mirror": True, "mirror_axis_loc": l, "mirror_axis_rot": r}, "clipboard": SHOWN, "layer": {"active": a}, "set": FROM} for l in "xyz" for r in "xyz" for a in ("Shed", "Knob")],
   {"props": {}, "before": [["object.copy_global_transform", {}]], "layer": {"active": "Knob"}}, {"props": {"use_mirror": True}, "clipboard": PYTHON, "refused": True},
   *[{"props": {}, "clipboard": t, "refused": True} for t in ("", "a matrix", "Matrix((1.0, 2.0))", "1.0 2.0")], *[{"props": {"method": m, "bake_step": 2}, "clipboard": PYTHON, "refused": True} for m in ("EXISTING_KEYS", "BAKE")])


def main():
    folder = os.path.join(HERE, "scenes")
    os.makedirs(folder, exist_ok=True)
    for name, s in SCENES.items():
        parts = []
        for key, v in s.items():
            text = "[\n    " + ",\n    ".join(json.dumps(x) for x in v) + "\n  ]" if isinstance(v, list) else json.dumps(v)
            parts.append('  "%s": %s' % (key, text))
        with open(os.path.join(folder, name + ".json"), "w") as f:
            f.write("{\n" + ",\n".join(parts) + "\n}\n")
    lines = []
    for c in CHECKS:
        head = {k: v for k, v in c.items() if k != "cases"}
        lines.append("    " + json.dumps(head)[:-1] + ', "cases": [\n      ' + ",\n      ".join(json.dumps(x) for x in c["cases"]) + "\n    ]}")
    with open(os.path.join(HERE, "..", "parity.json"), "w") as f:
        f.write('{\n  "port": {"entry": "objects.parity.main"},\n  "checks": [\n' + ",\n".join(lines) + "\n  ]\n}\n")
    print(len(CHECKS), "checks,", sum(len(c["cases"]) for c in CHECKS), "cases")


main()
