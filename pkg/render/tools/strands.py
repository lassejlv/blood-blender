# SPDX-License-Identifier: GPL-3.0-or-later
"""Real Cycles checks for point clouds and hair, including Info outputs and strand BSDFs.
"shown" names the node to render when the feature is a setting of the view layer."""
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "trace/tools"))
import export as x


def build(case):
    scene = x.reset(24, 16, 8)
    scene.cycles.sampling_pattern = "BLUE_NOISE"
    scene.cycles.blur_glossy = 1
    scene.world = x.world((0.12, 0.25, 0.4))
    x.add_camera((0, 0, 6), (0, 0, 0)).rotation_euler = (0, 0, 0)
    x.add_light("POINT", 70, at=(-1.3, -0.6, 2.2), shadow_soft_size=0.25)
    positions = case["positions"]
    radii = case["radii"]
    if case["feature"] == "node.ShaderNodePointInfo":
        data = bpy.data.pointclouds.new("Cloud")
        data.resize(len(positions))
        if "radius" not in data.attributes:
            data.attributes.new("radius", "FLOAT", "POINT")
        for i, p in enumerate(positions):
            data.attributes["position"].data[i].vector = p
            data.attributes["radius"].data[i].value = radii[i]
    else:
        data = bpy.data.hair_curves.new("Strands")
        data.add_curves(case["counts"])
        for i, p in enumerate(positions):
            data.points[i].position = p
            data.points[i].radius = radii[i]
    m = x.diffuse((0.7, 0.2, 0.1))
    data.materials.append(m)
    ob = bpy.data.objects.new("Subject", data)
    scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    return scene, m


def check(case, writer):
    import items
    s, m = build(case)
    key = case.get("shown", case["feature"])
    props = case.get("props", {})
    if key.startswith("setting."):
        m.node_tree.nodes.clear()
        emit = x.node(m.node_tree, "ShaderNodeEmission", Color=(0.6, 0.1, 0.32, 1))
        out = m.node_tree.nodes.new("ShaderNodeOutputMaterial")
        m.node_tree.links.new(emit.outputs[0], out.inputs["Surface"])
    before, _ = x.render()
    if key == "setting.layer.use_strand":
        s.view_layers[0].use_strand = props["use_strand"]
    elif key == "setting.cycles_curves.shape":
        s.cycles_curves.shape = props["shape"]
    elif key == "setting.cycles_curves.subdivisions":
        s.cycles_curves.subdivisions = props["subdivisions"]
    else:
        t = m.node_tree
        t.nodes.clear()
        n = t.nodes.new(key.split(".")[1])
        for field, v in props.items():
            setattr(s.view_layers[0].cycles if field.startswith("denoising_") else n, field, v)
        out = t.nodes.new("ShaderNodeOutputMaterial")
        if "socket" in case:
            emit = t.nodes.new("ShaderNodeEmission")
            t.links.new(n.outputs[case["socket"]], emit.inputs["Color"])
            t.links.new(emit.outputs[0], out.inputs["Surface"])
        else:
            t.links.new(n.outputs[0], out.inputs["Surface"])
    after, _ = x.render()
    return {"changed": any(n not in before or not np.array_equal(before[n], a) for n, a in after.items()), "out": {
        name: items.image(a.ravel().tolist(), a.shape[1], a.shape[0], a.shape[2], writer)
        for name, a in after.items()
    }}
