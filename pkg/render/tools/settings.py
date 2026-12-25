# SPDX-License-Identifier: GPL-3.0-or-later
"""Render the scene of document.py twice, without and with one setting, or one graph for a node.

A case can replace the shader graph of "paint" (the cubes), "ground" or "sky", and set what the setting
needs in "cycles", "cycles_object" (the cube), "cycles_ground" (the plane), "cycles_material", "cycles_light", "cycles_world", "render", "layer" and "cycles_layer".
"groups" are node groups by name, inner ones first.
"properties" are custom ones by owner. "shape" is another mesh for the cubes, "lamp" changes the light.
"modifiers" go on the cube, with values that may have keys by frame; "frame" is the current one.
"slide" moves the cube along X from frame 1 to 3 and "pan" the camera; the picture is frame 2, without motion blur.
"picture" makes an image called Picture of that size, which image nodes name in "image".
"camera" changes the camera and "catcher" makes the ground a shadow catcher.
"on" says which of these words the setting goes with, when that is not the one in its key.
"raise" lifts the cube off the ground: where the two touch, the last bit of a hit decides what is seen. settings.blood reads the same words."""
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import document


def pick(sockets, name):
    """By identifier, or by name for the sockets of a group, whose identifiers Blender makes up."""
    return next((s for s in sockets if s.identifier == name), None) or next(s for s in sockets if s.name == name)


def groups(specs):
    for name, spec in specs.items():
        tree = bpy.data.node_groups.new(name, "ShaderNodeTree")
        for side, rows in (("INPUT", spec["inputs"]), ("OUTPUT", spec["outputs"])):
            for socket, kind, value in rows:
                made = tree.interface.new_socket(socket, in_out=side, socket_type=kind)
                if value is not None:
                    made.default_value = value
        graph(tree, spec)


def ramp(band, spec):
    for name in ("color_mode", "hue_interpolation", "interpolation"):
        if name in spec:
            setattr(band, name, spec[name])
    for i, e in enumerate(spec["elements"]):
        stop = band.elements[i] if i < 2 else band.elements.new(e["position"])
        stop.position, stop.color = e["position"], e["color"]


def curves(mapping, spec):
    for curve, points in zip(mapping.curves, spec["curves"]):
        while len(curve.points) > 2:
            curve.points.remove(curve.points[1])
        while len(curve.points) < len(points["points"]):
            curve.points.new(0.5, 0.5)
        for p, new in zip(curve.points, points["points"]):
            p.location, p.handle_type = new["location"], new.get("handle_type", "AUTO")
    mapping.extend = spec.get("extend", "EXTRAPOLATED")
    mapping.update()


def graph(tree, spec):
    tree.nodes.clear()
    for name, kind, props, inputs in spec["nodes"]:
        n = tree.nodes.new(kind)
        n.name = name
        for key, value in props.items():
            if key == "mapping":
                curves(n.mapping, value)
                continue
            if key == "color_ramp":
                ramp(n.color_ramp, value)
                continue
            setattr(n, key, bpy.data.node_groups[value] if key == "node_tree" else bpy.data.images[value] if key == "image" else value)
        for key, value in inputs.items():
            pick(n.inputs, key).default_value = value
    for a, out, b, into in spec["links"]:
        tree.links.new(pick(tree.nodes[a].outputs, out), pick(tree.nodes[b].inputs, into))


def targets(s):
    cube = s.objects["Cube"]
    lamp = next(o for o in s.objects if o.type == "LIGHT")
    return {"cycles": s.cycles, "cycles_object": cube.cycles, "cycles_ground": s.objects["Plane"].cycles, "cycles_material": cube.data.materials[0].cycles,
            "cycles_light": lamp.data.cycles, "cycles_world": s.world.cycles, "render": s.render, "layer": s.view_layers[0], "cycles_layer": s.view_layers[0].cycles}


def images(passes, writer):
    import items
    return {n: items.image(a.ravel().tolist(), a.shape[1], a.shape[0], a.shape[2], writer) for n, a in passes.items()}


def check(case, writer):
    s = document.build()
    cube = s.objects["Cube"]
    node = case["feature"].startswith("node.")
    if node:
        before, _ = document.x.render()
    if "picture" in case:
        w, h = case["picture"]
        at = np.arange(w * h)
        made = bpy.data.images.new("Picture", w, h, alpha=True)
        made.pixels[:] = (np.stack([at * 7 % 251, at // w * 11 % 256, (at % w) * (at // w) % 241, 255 - at % 90], axis=1).ravel() / 255.0).tolist()
    groups(case.get("groups", {}))
    for word, tree in (("paint", cube.data.materials[0].node_tree), ("ground", s.objects["Plane"].data.materials[0].node_tree),
                       ("sky", s.world.node_tree)):
        if word in case:
            graph(tree, case[word])
    if "shape" in case:
        shape = case["shape"]
        cube.data.clear_geometry()
        cube.data.from_pydata(shape["verts"], [], shape["faces"])
        cube.data.polygons.foreach_set("use_smooth", [shape["smooth"]] * len(shape["faces"]))
        cube.data.update()
    lamp = next(o for o in s.objects if o.type == "LIGHT")
    for key, value in case.get("lamp", {}).items():
        setattr(lamp.data, key, value)
    for key, value in case.get("camera", {}).items():
        setattr(s.camera.data, key, value)
    s.objects["Plane"].is_shadow_catcher = case.get("catcher", False)
    for kind, values in case.get("modifiers", []):
        m = cube.modifiers.new(kind, kind)
        for key, value in values.items():
            if isinstance(value, dict):
                for frame, x in value["keys"]:
                    setattr(m, key, x)
                    m.keyframe_insert(key, frame=frame)
            else:
                setattr(m, key, value)
    if "frame" in case:
        s.frame_set(case["frame"])
    if case.get("smooth"):
        for f in cube.data.polygons:
            f.use_smooth = True
    cube.location.z += case.get("raise", 0.0)
    for name, values in case.get("properties", {}).items():
        owner = {"Scene": s, "World": s.world, "Box": cube.data}.get(name) or s.objects[name]
        for key, value in values.items():
            owner[key] = value
    for word, moves in (("slide", cube), ("pan", s.camera)):
        if word in case:
            for frame, x in zip((1, 3), case[word]):
                moves.location.x = x
                moves.keyframe_insert("location", index=0, frame=frame)
            s.frame_set(2)
    own = targets(s)
    for word, target in own.items():
        for key, value in case.get(word, {}).items():
            setattr(target, key, value)
    if "gi" in case:
        s.world.light_settings.ao_factor, s.world.light_settings.distance = case["gi"]
    if not node:
        before, _ = document.x.render()
    if case["feature"].startswith("setting."):
        for key, value in case.get("props", {}).items():
            setattr(own[case.get("on", case["feature"].split(".")[1])], key, value)
    passes, _ = document.x.render()
    if case["feature"].startswith("engine."):
        before = {n: np.zeros_like(a) for n, a in passes.items()}
    changed = any(n not in before or not np.array_equal(before[n], a) for n, a in passes.items())
    return {"changed": changed, "out": images(passes, writer)}
