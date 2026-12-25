# SPDX-License-Identifier: GPL-3.0-or-later
"""What Blender's modifiers for Grease Pencils make of some drawings. A case has "objects" and "shapes" as the checks of pkg/grease_pencil
do, "props" of the modifier, which goes on the first object, and a "frame". In props "@Name" is an object and "#Name" a material.
"""
import importlib.util
import json
from pathlib import Path

import bpy

import drivers

spec = importlib.util.spec_from_file_location("pencil", Path(__file__).resolve().parent.parent / "grease_pencil" / "oracle.py")
pencil = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pencil)


def modifier(case, w):
    with open(case["shapes"]) as f:
        shapes = json.load(f)
    obs = [pencil.add(o, shapes, {}) if "mesh" not in o else drivers.add_object(o["name"], drivers.items.make_mesh(o["mesh"])) for o in case["objects"]]
    ob = obs[0]
    bpy.context.view_layer.objects.active = ob
    bpy.context.scene.frame_set(case.get("frame", 1))
    was = result(ob, pencil.Plain())
    m = ob.modifiers.new("Test", case["feature"].split(".", 1)[1])
    for key, value in case.get("props", {}).items():
        if key.endswith("curve") and isinstance(value, list):
            pencil.put_curve(getattr(m, key), value)
            continue
        if isinstance(value, str) and value[:1] == "@":
            value = bpy.data.objects[value[1:]]
        elif isinstance(value, str) and value[:1] == "#":
            value = bpy.data.materials[value[1:]]
        setattr(m, key, value)
    out = result(ob, w)
    return {"out": out, "changed": result(ob, pencil.Plain()) != was}


def result(ob, w):
    out = {}
    for layer in drivers.evaluated(ob).data.layers:
        frame = layer.current_frame()
        if frame and frame.drawing and len(frame.drawing.curve_offsets) > 1:
            out["layer " + layer.name] = pencil.drawing(frame.drawing, w)
    return out
