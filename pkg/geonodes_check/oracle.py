# SPDX-License-Identifier: GPL-3.0-or-later
"""Drivers for checks of geometry nodes that need more than one node.

`tree`: a case has "interface" {"in": [["Name", "NodeSocketFloat"], ..], "out": [..]}, "nodes" and
"links". They become a node group, and the group node is read as the driver `node` reads any other,
with the same "inputs" and "outputs".

    "nodes": [{"name": "set", "type": "GeometryNodeSetPosition", "props": {}, "inputs": {"Offset": [0, 0, 1]}}]
    "links": [["Group Input", "Geometry", "set", "Geometry"], ["set", "Geometry", "Group Output", "Geometry"]]

An input can be a data-block: {"data": "OBJECT", "name": "a"} makes it, or takes the one of that name.

A property that is a collection of items takes a list of {"name", "socket_type"}; "paired_output" names
the node that ends a zone.
"""
import os
import sys
import tempfile
import wave

import bpy

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../tools/parity/oracle"))
import drivers
import items


def add_items(collection, wanted):
    collection.clear()
    for w in wanted:
        kind = w.get("socket_type") or w.get("data_type")
        if kind:
            made = collection.new(kind, w["name"])
        elif "name" in w:
            made = collection.new(w["name"])
        else:
            made = collection.new()
        for k, v in w.items():
            if k not in {"name", "socket_type", "data_type", "identifier"}:
                setattr(made, k, v)


def data_block(kind, name):
    """The data-block of this kind and name, which is made when it is not there."""
    at = {"OBJECT": bpy.data.objects, "COLLECTION": bpy.data.collections, "MATERIAL": bpy.data.materials,
          "IMAGE": bpy.data.images, "FONT": bpy.data.fonts, "SOUND": bpy.data.sounds}[kind]
    if name in at:
        return at[name]
    if kind == "OBJECT":
        return at.new(name, None)
    if kind == "IMAGE":
        return at.new(name, 4, 4)
    if kind in {"FONT", "SOUND"}:  # Both come from files, and Blender ships some of each.
        folder = os.path.join(bpy.utils.system_resource("DATAFILES"), "fonts") if kind == "FONT" else tempfile.mkdtemp()
        if kind == "FONT":
            made = at.load(os.path.join(folder, sorted(f for f in os.listdir(folder) if f.startswith("Inter") or f.startswith("Noto"))[len(at)]))
        else:
            path = os.path.join(folder, "silence.wav")
            with wave.open(path, "wb") as f:
                f.setnchannels(1), f.setsampwidth(2), f.setframerate(8000), f.writeframes(bytes(160))
            made = at.load(path)
        made.name = name
        return made
    return at.new(name)


def make_group(case):
    group = bpy.data.node_groups.new("group", "GeometryNodeTree")
    sides = case.get("interface") or {}
    for side, in_out in (("in", "INPUT"), ("out", "OUTPUT")):
        for name, kind in sides.get(side, ()):
            group.interface.new_socket(name, in_out=in_out, socket_type=kind)
    nodes = {"Group Input": group.nodes.new("NodeGroupInput"), "Group Output": group.nodes.new("NodeGroupOutput")}
    pairs = []
    for spec in case["nodes"]:
        node = group.nodes.new(spec["type"])
        node.name = spec["name"]
        nodes[spec["name"]] = node
        node.mute = "mute" in spec
        for k, v in (spec.get("props") or {}).items():
            if k == "paired_output":
                pairs.append((node, v))
            elif node.bl_rna.properties[k].type == "COLLECTION":
                add_items(getattr(node, k), v)
            else:
                items.set_props(node, {k: v})
    for node, other in pairs:
        node.pair_with_output(nodes[other])
    for spec in case["nodes"]:
        for name, value in (spec.get("inputs") or {}).items():
            if isinstance(value, dict):
                value = data_block(value["data"], value["name"])
            drivers.find_socket(nodes[spec["name"]].inputs, name).default_value = value
    for a, out, b, into in case["links"]:
        group.links.new(drivers.find_socket(nodes[a].outputs, out), drivers.find_socket(nodes[b].inputs, into))
    return group


def tree(case, w):
    group = make_group(case)
    old = items.set_props

    def set_props(owner, props, objects=None):
        if props == {"node_tree": "@"}:
            owner.node_tree = group
        else:
            old(owner, props, objects)

    items.set_props = set_props
    try:
        return drivers.geometry_node({**case, "feature": "node.GeometryNodeGroup", "props": {"node_tree": "@"}}, w)
    finally:
        items.set_props = old
