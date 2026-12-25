# SPDX-License-Identifier: GPL-3.0-or-later
"""Render the scene of document.py with copies: "tree" is a geometry node tree on the cube, "collections" are
collections by name that the scene itself does not have, and "stands" are empties that show one. "slide" moves the cube, for
motion blur or, with "vectors", the Vector pass.

A socket value like "@object/Instance" is a data-block. copies.blood reads the same words."""
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import document
import settings

KINDS = {"object": "objects", "collection": "collections", "material": "materials"}


def block(value):
    if isinstance(value, str) and value.startswith("@"):
        kind, name = value[1:].split("/")
        return getattr(bpy.data, KINDS[kind])[name]
    return value


def check(case, writer):
    s = document.build()
    cube = s.objects["Cube"]
    cube.data.materials[0].name = "Paint"
    next(o for o in s.objects if o.type == "LIGHT").name = "Point"
    if "paint" in case:
        settings.graph(cube.data.materials[0].node_tree, case["paint"])
    before, _ = document.x.render()
    for name, spec in case.get("collections", {}).items():
        made = bpy.data.collections.new(name)
        made.instance_offset = spec.get("offset", (0, 0, 0))
        for o in spec["objects"]:
            made.objects.link(s.objects[o])
        for child in spec.get("children", []):
            made.children.link(bpy.data.collections[child])
    for name, spec in case.get("stands", {}).items():
        o = bpy.data.objects.new(name, None)
        o.instance_type = "COLLECTION"
        o.instance_collection = bpy.data.collections[spec["collection"]]
        o.location, o.rotation_euler, o.scale = spec["location"], spec["rotation"], spec["scale"]
        s.collection.objects.link(o)
    if "tree" in case:
        tree = bpy.data.node_groups.new("Copies", "GeometryNodeTree")
        tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        spec = case["tree"]
        settings.graph(tree, {"nodes": [[a, b, c, {k: block(v) for k, v in d.items()}] for a, b, c, d in spec["nodes"]], "links": spec["links"]})
        cube.modifiers.new("Copies", "NODES").node_group = tree
    if "slide" in case:
        for frame, x in zip((1, 3), case["slide"]):
            cube.location.x = x
            cube.keyframe_insert("location", index=0, frame=frame)
        s.render.use_motion_blur = not case.get("vectors", False)
        s.view_layers[0].use_pass_vector = case.get("vectors", False)
        s.render.motion_blur_shutter = 1.5
        s.frame_set(2)
    passes, _ = document.x.render()
    return {"changed": any(n not in before or not np.array_equal(before[n], a) for n, a in passes.items()), "out": settings.images(passes, writer)}
