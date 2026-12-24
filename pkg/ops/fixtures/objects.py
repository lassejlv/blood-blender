# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs lists of object and transform operators in the real Blender and writes down what the scene
is after each list, for pkg/ops/objects_tests.blood.

    ~/blender/blender -b --factory-startup -P pkg/ops/fixtures/objects.py
"""
import contextlib
import json
import os

import bpy
from mathutils import Matrix

KINDS = {"Mesh": "meshes", "Material": "materials", "Light": "lights", "Camera": "cameras", "Collection": "collections", "Scene": "scenes", "World": "worlds"}
POINTERS = {"parent": "objects", "data": "meshes", "world": "worlds"}


def block(name):
    if "/" in name:
        kind, name = name.split("/", 1)
        return getattr(bpy.data, KINDS[kind])[name]
    return bpy.data.objects[name]


def data_set(on, values):
    x = block(on)
    for path, v in values.items():
        owner, _, last = path.rpartition(".")
        owner = x.path_resolve(owner) if owner else x
        if last in POINTERS and isinstance(v, str):
            v = getattr(bpy.data, POINTERS[last])[v]
        setattr(owner, last, v)


def data_select(names, active=None, extend=False):
    if not extend:
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
    for n in names:
        bpy.data.objects[n].select_set(True)
    bpy.context.view_layer.objects.active = bpy.data.objects[active or names[-1]]


def data_new(kind, name, values={}):
    if kind == "MATERIAL":
        bpy.data.materials.new(name)
    if kind == "COLLECTION":
        bpy.context.view_layer.active_layer_collection.collection.children.link(bpy.data.collections.new(name))
    data_set(kind.title() + "/" + name, values)


def material(on, slot, name):
    bpy.data.objects[on].material_slots[slot].material = bpy.data.materials[name]


DATA = {"data.set": data_set, "data.select": data_select, "data.new": data_new}


def rounded(xs):
    return [float("%.9g" % x) for x in xs]


def state():
    layer = bpy.context.view_layer
    out = {"active": layer.objects.active.name if layer.objects.active else "", "objects": {}, "meshes": {}, "lights": {}}
    layer.update()
    for o in bpy.data.objects:
        out["objects"][o.name] = {
            "parent": o.parent.name if o.parent else "", "parent_type": o.parent_type, "parent_vertices": list(o.parent_vertices) if o.parent_type.startswith("VERTEX") else [0, 0, 0],
            "data": o.data.name if o.data else "", "location": rounded(o.location), "rotation_euler": rounded(o.rotation_euler),
            "rotation_quaternion": rounded(o.rotation_quaternion), "rotation_axis_angle": rounded(o.rotation_axis_angle), "scale": rounded(o.scale),
            "delta_location": rounded(o.delta_location), "delta_rotation_euler": rounded(o.delta_rotation_euler), "delta_scale": rounded(o.delta_scale),
            "matrix_world": rounded(x for r in o.matrix_world for x in r), "empty_display_size": rounded([o.empty_display_size]),
            "selected": o.select_get(), "visible": o.visible_get(), "collections": sorted(c.name for c in o.users_collection),
            "slots": [s.material.name if s.material else "" for s in o.material_slots], "active_slot": o.active_material_index,
        }
    for m in bpy.data.meshes:
        flags = lambda name, n: [i for i, x in enumerate(m.attributes[name].data) if x.value] if name in m.attributes else []
        uv = m.uv_layers[0].data if len(m.uv_layers) else []
        out["meshes"][m.name] = {
            "verts": rounded(x for v in m.vertices for x in v.co), "edges": [list(e.vertices) for e in m.edges], "faces": [list(p.vertices) for p in m.polygons],
            "corner_edges": [l.edge_index for l in m.loops], "sharp_faces": flags("sharp_face", 0), "sharp_edges": flags("sharp_edge", 0),
            "material_index": [p.material_index for p in m.polygons], "uv": rounded(x for d in uv for x in d.uv), "materials": [x.name if x else "" for x in m.materials],
            "groups": [g.name for g in m.vertex_groups] if hasattr(m, "vertex_groups") else [],
        }
    for l in bpy.data.lights:
        out["lights"][l.name] = {"type": l.type, "energy": l.energy, "size": rounded([l.size, l.size_y]) if l.type == "AREA" else [], "shape": l.shape if l.type == "AREA" else "",
                                 "radius": rounded([l.shadow_soft_size]) if l.type != "AREA" else []}
    return out


CUBE, PLANE, EMPTY = "mesh.primitive_cube_add", "mesh.primitive_plane_add", "object.empty_add"
MOVE, TURN, SIZE = "transform.translate", "transform.rotate", "transform.resize"
SET, PICK, NEW = "data.set", "data.select", "data.new"


def two():
    """A turned cube, and a stretched and turned one that is active. Both are selected."""
    return [(CUBE, {"location": [1, 0, 0], "rotation": [0, 0, 0.5]}), (CUBE, {"location": [0, 2, 0.5], "rotation": [0.3, 0.2, 0]}),
            (SET, {"on": "Cube.001", "values": {"scale": [1, 2, 0.5]}}), (PICK, {"names": ["Cube", "Cube.001"]})]


def family():
    """A turned and stretched parent with a child and a grandchild. The parent is selected."""
    return [(EMPTY, {"location": [1, 2, 3], "rotation": [0.4, 0.5, 0.6]}), (SET, {"on": "Empty", "values": {"scale": [1, 2, 1.5]}}),
            (CUBE, {"location": [2, 0, 0], "rotation": [0.1, 0, 0.7]}), (PICK, {"names": ["Cube", "Empty"]}), ("object.parent_set", {}),
            (PLANE, {"location": [-1, 1, 1]}), (PICK, {"names": ["Plane", "Cube"]}), ("object.parent_set", {}), (PICK, {"names": ["Empty"]})]


CASES = {}
AXES = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
ODD = [[0, 1, 0], [-1, 0, 0], [0, 0, 1]]
for orient in (None, "GLOBAL", "LOCAL", "NORMAL", "GIMBAL", "PARENT", "CURSOR"):
    o = {"orient_type": orient} if orient else {}
    cursor = [(SET, {"on": "Scene/Scene", "values": {"cursor.rotation_euler": [0.2, 0.4, 0.8], "cursor.location": [1, 1, 1]}})]
    CASES["move %s" % orient] = cursor + two() + [(MOVE, {"value": [1, 2, 3], **o})]
    CASES["scale %s" % orient] = cursor + two() + [(SIZE, {"value": [2, 3, 0.4], **o})]
    CASES["turn %s" % orient] = cursor + two() + [(TURN, {"value": 0.4, **o})]
    CASES["turn %s along y" % orient] = cursor + two() + [(TURN, {"value": 0.4, "orient_axis": "Y", "constraint_axis": [False, True, False], **o})]
    CASES["child %s" % orient] = cursor + family() + [(PICK, {"names": ["Cube"]}), (MOVE, {"value": [1, 2, 3], **o}), (TURN, {"value": 0.4, "orient_axis": "X", **o}), (SIZE, {"value": [2, 3, 0.4], **o})]
CASES["move by a matrix"] = two() + [(MOVE, {"value": [1, 2, 3], "orient_matrix": ODD})]
CASES["turn by a matrix"] = two() + [(TURN, {"value": 0.4, "orient_axis": "X", "orient_matrix": ODD, "orient_type": "GLOBAL", "orient_matrix_type": "GLOBAL"})]
CASES["turn along two axes"] = two() + [(TURN, {"value": 0.4, "constraint_axis": [True, False, True]})]
CASES["turn far"] = two() + [(TURN, {"value": 4.0}), (TURN, {"value": -3.0, "orient_axis": "X"})]
CASES["turn about a place"] = two() + [(TURN, {"value": 0.4, "center_override": [5, 0, 1]})]
CASES["scale about a place"] = two() + [(SIZE, {"value": [2, 3, 4], "center_override": [5, 0, 1]})]
CASES["mirror"] = two() + [(SIZE, {"value": [-1, 1, 1]})]
CASES["scale to nothing"] = two() + [(SIZE, {"value": [0, 1, 1]})]
for mode in ("QUATERNION", "AXIS_ANGLE", "XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX"):
    turned = {"rotation_mode": mode, "rotation_quaternion": [0.8, 0.6, 0, 0], "rotation_axis_angle": [0.5, 0.6, 0.8, 0]}
    CASES["mode %s" % mode] = two() + [(SET, {"on": "Cube", "values": turned}), (TURN, {"value": 0.4, "orient_axis": "Y"}), (SIZE, {"value": [1, 2, 1]}), (TURN, {"value": 0.3, "orient_axis": "X", "orient_type": "GIMBAL"})]
CASES["deltas"] = two() + [(SET, {"on": "Cube", "values": {"delta_location": [1, 1, 0], "delta_rotation_euler": [0.1, 0.2, 0.3], "delta_scale": [1, 2, 1]}}), (MOVE, {"value": [1, 0, 0]}), (TURN, {"value": 0.4, "orient_axis": "X"}), (SIZE, {"value": [1, 2, 3]})]
LOCKS = {"lock_location": [True, False, False], "lock_rotation": [False, True, False], "lock_scale": [False, False, True]}
for mode in ("XYZ", "QUATERNION", "AXIS_ANGLE"):
    for whole in (False, True):
        CASES["locks %s %s" % (mode, whole)] = two() + [(SET, {"on": "Cube", "values": {"rotation_mode": mode, "lock_rotations_4d": whole, **LOCKS}}), (MOVE, {"value": [1, 2, 3]}), (TURN, {"value": 0.4, "orient_axis": "Y"}), (TURN, {"value": 0.4, "orient_axis": "X"}), (SIZE, {"value": [2, 2, 2]})]
        CASES["clear locked %s %s" % (mode, whole)] = CASES["locks %s %s" % (mode, whole)] + [("object.rotation_clear", {}), ("object.location_clear", {}), ("object.scale_clear", {})]
CASES["parent and child"] = family() + [(PICK, {"names": ["Empty", "Cube", "Plane"]}), (MOVE, {"value": [1, 2, 3]}), (TURN, {"value": 0.4}), (SIZE, {"value": [2, 1, 1]})]
for falloff in ("SMOOTH", "SPHERE", "ROOT", "INVERSE_SQUARE", "SHARP", "LINEAR", "CONSTANT"):
    p = {"use_proportional_edit": True, "proportional_size": 6, "proportional_edit_falloff": falloff}
    CASES["nearby %s" % falloff] = [(CUBE, {"location": [x * 2, x * 0.3, 0]}) for x in range(5)] + [(PICK, {"names": ["Cube"]}), (MOVE, {"value": [0, 0, 1], **p}), (TURN, {"value": 0.4, **p}), (SIZE, {"value": [2, 2, 1], **p})]
CASES["nearby family"] = family() + [(PICK, {"names": ["Cube"]}), (CUBE, {"location": [3, 1, 1]}), (PICK, {"names": ["Cube"]}), (MOVE, {"value": [0, 0, 1], "use_proportional_edit": True, "proportional_size": 9})]

for keep in (False, True):
    CASES["parent, keep %s" % keep] = family() + [(EMPTY, {"location": [5, 0, 0], "rotation": [1, 0, 0]}), (PICK, {"names": ["Plane", "Empty.001"]}), ("object.parent_set", {"keep_transform": keep})]
for how in ("CLEAR", "CLEAR_KEEP_TRANSFORM", "CLEAR_INVERSE"):
    CASES["parent_clear %s" % how] = family() + [(MOVE, {"value": [1, 2, 3]}), (PICK, {"names": ["Cube", "Plane"]}), ("object.parent_clear", {"type": how})]
for how in ("VERTEX", "VERTEX_TRI"):
    CASES["parent to %s" % how] = [(CUBE, {"rotation": [0.1, 0.2, 0.3]}), (EMPTY, {"location": [1.2, 1.3, 0.9]}), (PICK, {"names": ["Empty", "Cube"]}), ("object.parent_set", {"type": how}), (PICK, {"names": ["Cube"]}), (TURN, {"value": 0.5}), (MOVE, {"value": [1, 0, 0]})]

SHARED = two() + [("object.duplicate", {"linked": True}), (MOVE, {"value": [0, 0, 3]}), (TURN, {"value": 1.0})]
for on in ({}, {"location": False}, {"rotation": False}, {"scale": False}, {"location": False, "rotation": False}, {"location": False, "scale": False}, {"rotation": False, "scale": False}):
    CASES["apply %s" % on] = two() + [("object.transform_apply", on)]
    CASES["apply to family %s" % on] = family() + [(PICK, {"names": ["Empty", "Cube"]}), ("object.transform_apply", on)]
CASES["apply child first"] = family() + [(PICK, {"names": ["Plane", "Cube", "Empty"]}), ("object.transform_apply", {})]
for flip in (True, False):
    CASES["apply mirrored, flip %s" % flip] = two() + [(SIZE, {"value": [-1, 1, 1]}), ("object.transform_apply", {"corrective_flip_normals": flip})]
CASES["apply deltas"] = CASES["deltas"] + [("object.transform_apply", {})]
CASES["apply to shared data"] = two()[:1] + [("object.duplicate", {"linked": True}), (MOVE, {"value": [0, 0, 3]}), (TURN, {"value": 1.0}), (PICK, {"names": ["Cube", "Cube.001"]}), ("object.transform_apply", {})]
CASES["apply to some of shared data"] = two()[:1] + [("object.duplicate", {"linked": True}), (MOVE, {"value": [0, 0, 3]}), ("object.duplicate", {"linked": True}), (PICK, {"names": ["Cube", "Cube.001"]}), ("object.transform_apply", {"isolate_users": True})]
CASES["apply to light and empty"] = [("object.light_add", {"type": "AREA", "radius": 0.5}), (EMPTY, {"location": [3, 0, 0]}), (PICK, {"names": ["Area", "Empty"]}), (SIZE, {"value": [2, 3, 1]}), ("object.transform_apply", {"location": False, "rotation": False})]
for how in ("GEOMETRY_ORIGIN", "ORIGIN_GEOMETRY", "ORIGIN_CURSOR", "ORIGIN_CENTER_OF_MASS", "ORIGIN_CENTER_OF_VOLUME"):
    for center in ("MEDIAN", "BOUNDS"):
        CASES["origin_set %s %s" % (how, center)] = [(SET, {"on": "Scene/Scene", "values": {"cursor.location": [1, 2, 3]}}), ("mesh.primitive_cone_add", {"vertices": 5, "location": [1, 0, 0], "rotation": [0.3, 0, 0.2]}), (SET, {"on": "Cone", "values": {"scale": [1, 2, 1]}}), (EMPTY, {"location": [2, 2, 2]}), (PICK, {"names": ["Empty", "Cone"]}), ("object.parent_set", {}),
                                                     (PICK, {"names": ["Cone"]}), ("object.duplicate", {"linked": True}), (MOVE, {"value": [3, 0, 0]}), (PICK, {"names": ["Cone.001", "Cone"]}), ("object.origin_set", {"type": how, "center": center})]
CASES["clear all"] = two() + [("object.location_clear", {}), ("object.rotation_clear", {}), ("object.scale_clear", {})]
CASES["clear deltas"] = CASES["deltas"] + [("object.location_clear", {"clear_delta": True}), ("object.rotation_clear", {"clear_delta": True}), ("object.scale_clear", {"clear_delta": True})]

for linked in (False, True):
    CASES["duplicate family, linked %s" % linked] = family() + [("object.light_add", {}), ("object.camera_add", {"rotation": [0, 0, 0]}), (PICK, {"names": ["Empty", "Cube", "Plane", "Point", "Camera"], "active": "Cube"}), ("object.duplicate", {"linked": linked}), (MOVE, {"value": [0, 0, 5]})]
CASES["duplicate a child"] = family() + [(PICK, {"names": ["Plane"]}), ("object.duplicate", {})]
CASES["delete"] = family() + [(PICK, {"names": ["Cube"]}), ("object.delete", {})]
CASES["delete all"] = two() + [("object.delete", {})]

PAINT = [(NEW, {"kind": "MATERIAL", "name": "Red"}), (NEW, {"kind": "MATERIAL", "name": "Blue"})]
CASES["slots"] = PAINT + two()[:1] + [("object.material_slot_add", {}), ("object.material_slot_add", {}), ("object.material_slot_add", {}), (SET, {"on": "Cube", "values": {"active_material_index": 1}}), ("object.material_slot_remove", {})]
CASES["join"] = two() + [("object.shade_smooth", {}), (PLANE, {"location": [4, 0, 0]}), (PICK, {"names": ["Cube", "Cube.001", "Plane"], "active": "Cube.001"}), ("object.join", {})]
CASES["join parent"] = two() + [("object.parent_set", {}), (PICK, {"names": ["Cube", "Cube.001"], "active": "Cube"}), ("object.join", {})]
CASES["join leaves children"] = two() + [(EMPTY, {}), (PICK, {"names": ["Empty", "Cube"]}), ("object.parent_set", {}), (PICK, {"names": ["Cube", "Cube.001"]}), ("object.join", {})]
CASES["shade"] = two() + [("object.shade_smooth", {}), (PICK, {"names": ["Cube"]}), ("object.shade_flat", {})]
for angle in (0.0, 0.5, 1.2, 1.6, 3.2):
    if angle > 3.1415:
        angle = 3.1415925
    CASES["shade by angle %s" % angle] = [("mesh.primitive_cone_add", {"vertices": 6}), ("object.shade_smooth_by_angle", {"angle": angle})]

FOUR = [(CUBE, {}), (PLANE, {}), (EMPTY, {}), ("object.light_add", {"type": "SUN"})]
for action in ("TOGGLE", "SELECT", "DESELECT", "INVERT"):
    CASES["select_all %s" % action] = FOUR + [("object.select_all", {"action": action})]
for type in ("MESH", "EMPTY", "LIGHT"):
    for extend in (False, True):
        CASES["select_by_type %s %s" % (type, extend)] = FOUR + [("object.select_by_type", {"type": type, "extend": extend})]
for pattern in ("C*", "c*", "*e", "?lane", "[CP]*", "[!CP]*", "*n*"):
    CASES["select_pattern %s" % pattern] = FOUR + [("object.select_pattern", {"pattern": pattern, "extend": False})]
CASES["select_pattern, case"] = FOUR + [("object.select_pattern", {"pattern": "c*", "case_sensitive": True})]
for d in ("PARENT", "CHILD"):
    for extend in (False, True):
        CASES["select_hierarchy %s %s" % (d, extend)] = family() + [(PICK, {"names": ["Cube"]}), ("object.select_hierarchy", {"direction": d, "extend": extend})]
CASES["hide"] = FOUR + [("object.hide_view_set", {})]
CASES["hide others"] = FOUR + [("object.hide_view_set", {"unselected": True})]
CASES["hide and show"] = FOUR + [("object.hide_view_set", {}), (PICK, {"names": ["Cube"]}), ("object.hide_view_clear", {})]
CASES["new collection"] = two() + [("object.move_to_collection", {"collection_uid": 0, "is_new": True, "new_collection_name": "Boxes"})]
CASES["link to collection"] = two() + [("object.link_to_collection", {"collection_uid": 0, "is_new": True, "new_collection_name": "Boxes"}), ("object.duplicate", {})]
CASES["single user"] = SHARED + [(PICK, {"names": ["Cube", "Cube.001"]}), ("object.make_single_user", {"object": True, "obdata": True})]
for t in ("POINT", "SUN", "SPOT", "AREA"):
    CASES["light %s" % t] = [("object.light_add", {"type": t, "radius": 2, "location": [1, 2, 3]})]
for t in ("PLAIN_AXES", "SPHERE"):
    CASES["empty %s" % t] = [(EMPTY, {"type": t, "radius": 2, "rotation": [1, 2, 3]})]


def run(steps):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    status = None
    for op, args in steps:
        if op in DATA:
            DATA[op](**args)
            continue
        if "collection_uid" in args:
            args = {**args, "collection_uid": bpy.context.scene.collection.session_uid}
        if op == "object.make_single_user":
            args = {**args, "object": False}
        if "orient_matrix" in args:
            args = {**args, "orient_matrix": Matrix(args["orient_matrix"])}
        module, name = op.split(".")
        # Hiding is refused without a 3D viewport.
        windows = bpy.context.window_manager.windows
        areas = [(w, a) for w in windows for a in w.screen.areas if a.type == "VIEW_3D"] if name.startswith("hide_view") else []
        over = bpy.context.temp_override(window=areas[0][0], area=areas[0][1]) if areas else contextlib.nullcontext()
        try:
            with over:
                status = list(getattr(getattr(bpy.ops, module), name)(**args))[0]
        except RuntimeError as e:
            status = "ERROR " + str(e).strip()
    return status


out = []
for name, steps in CASES.items():
    status = run(steps)
    out.append({"name": name, "steps": [{"op": op, "args": args} for op, args in steps], "status": status, "state": state()})
    if status not in ("FINISHED",):
        print(name, status)
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "objects.json")
with open(path, "w") as f:
    f.write("[" + ",\n".join(json.dumps(c, separators=(",", ":")) for c in out) + "]\n")
print(len(out), "cases")
