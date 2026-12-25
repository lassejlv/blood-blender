# SPDX-License-Identifier: GPL-3.0-or-later
"""What Blender's modifiers for Grease Pencils make of some drawings. A case has "objects" and "shapes" as the checks of pkg/grease_pencil
do, "props" of the modifier, which goes on the first object, and a "frame". In props "@Name" is an object and "#Name" a material.
"""
import importlib.util
import json
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

import drivers

spec = importlib.util.spec_from_file_location("pencil", Path(__file__).resolve().parent.parent / "grease_pencil" / "oracle.py")
pencil = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pencil)


def modifier(case, w):
    with open(case["shapes"]) as f:
        shapes = json.load(f)
    obs = [make(o, shapes) for o in case["objects"]]
    ob = obs[0]
    bpy.context.view_layer.objects.active = ob
    bpy.context.scene.frame_set(case.get("frame", 1))
    was = result(ob, pencil.Plain())
    m = ob.modifiers.new("Test", case["feature"].split(".", 1)[1])
    for key, value in case.get("props", {}).items():
        if key.endswith("curve") and isinstance(value, list):
            pencil.put_curve(getattr(m, key), value)
            continue
        if key == "segments":
            add = getattr(bpy.ops.object, case["feature"].split(".", 1)[1].lower() + "_modifier_segment_add")
            for _ in value[1:]:
                add(modifier="Test")
            for to, one in zip(m.segments, value, strict=True):
                for name, x in one.items():
                    setattr(to, name, x)
            continue
        if isinstance(value, str) and value[:1] == "@":
            value = bpy.data.objects[value[1:]]
        elif isinstance(value, str) and value[:1] == "#":
            value = bpy.data.materials[value[1:]]
        setattr(m, key, Matrix(value) if key.startswith("matrix") else value)
    out = result(ob, w)
    changed = result(ob, pencil.Plain()) != was
    if case.get("weights"):
        out.update({k: v for k, v in pencil.weights(ob, w).items() if any(k.startswith("weights %s " % x[6:]) for x in out)})
        now = pencil.weights(ob, pencil.Plain())
        ob.modifiers.remove(m)
        changed = changed or pencil.weights(ob, pencil.Plain()) != now
    return {"out": out, "changed": changed}


def make(spec, shapes):
    if "u" in spec:
        cage = bpy.data.lattices.new(spec["name"])
        cage.points_u, cage.points_v, cage.points_w = spec["u"], spec["v"], spec["w"]
        for i, p in enumerate(cage.points):
            p.co_deform = p.co + Vector(((i * 7 % 5 - 2) / 10, (i * 3 % 4 - 1) / 10, (i % 3 - 1) / 8))
        ob = drivers.add_object(spec["name"], cage)
    elif "camera" in spec:
        ob = drivers.add_object(spec["name"], bpy.data.cameras.new(spec["name"]))
        bpy.context.scene.camera = ob
    elif "faces" in spec:
        me = bpy.data.meshes.new(spec["name"])
        me.from_pydata(spec["vertices"], [], spec["faces"])
        ob = drivers.add_object(spec["name"], me)
    elif "bones" in spec:
        ob = drivers.add_object(spec["name"], bpy.data.armatures.new(spec["name"]))
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        for b in spec["bones"]:
            bone = ob.data.edit_bones.new(b["name"])
            bone.head, bone.tail = b["head"], b["tail"]
            if "parent" in b:
                bone.parent = ob.data.edit_bones[spec["bones"][b["parent"]]["name"]]
        bpy.ops.object.mode_set(mode="OBJECT")
        for b in spec["bones"]:
            p = ob.pose.bones[b["name"]]
            p.rotation_mode = "XYZ"
            for key in ("location", "rotation_euler", "scale"):
                if key in b:
                    setattr(p, key, b[key])
    else:
        ob = pencil.add(spec, shapes, {})
    if "matrix" in spec:
        ob.matrix_world = drivers.matrix(spec["matrix"])
    return ob


def result(ob, w):
    """The strokes of each layer. Modifiers that build new strokes turn vertex groups into plain attributes: "weights" in a case compares those."""
    out = {}
    groups = {g.name for g in ob.vertex_groups}
    for layer in drivers.evaluated(ob).data.layers:
        frame = layer.current_frame()
        if frame and frame.drawing and len(frame.drawing.curve_offsets) > 1:
            strokes = pencil.drawing(frame.drawing, w)
            strokes["attributes"] = {k: v for k, v in strokes["attributes"].items() if k not in groups}
            out["layer " + layer.name] = strokes
    return out
