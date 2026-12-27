# SPDX-License-Identifier: GPL-3.0-or-later
"""Asks Blender for the types of the sockets of every node, which differ from what `pkg/core` keeps for them by their
subtype (`NodeSocketFloatFactor`), and writes lib/_bpy/sockets.json.

blender -b --factory-startup --python pkg/python/tools/sockets.py"""
import json
import os

import bpy

out = {}
for kind in ("ShaderNodeTree", "GeometryNodeTree", "CompositorNodeTree", "TextureNodeTree"):
    tree = bpy.data.node_groups.new("T", kind)
    for name in sorted(dir(bpy.types)):
        cls = getattr(bpy.types, name)
        if name in out or not isinstance(cls, type) or not issubclass(cls, bpy.types.Node):
            continue
        try:
            n = tree.nodes.new(name)
        except RuntimeError:
            continue
        found = {}
        for side in ("inputs", "outputs"):
            found.update({"%s.%s" % (side[:-1], s.identifier): s.bl_idname for s in getattr(n, side)})
        out[name] = found
        tree.nodes.remove(n)
plain = {"VALUE": "NodeSocketFloat", "INT": "NodeSocketInt", "BOOLEAN": "NodeSocketBool", "VECTOR": "NodeSocketVector", "ROTATION": "NodeSocketRotation", "RGBA": "NodeSocketColor", "STRING": "NodeSocketString"}.values()
out = {n: {k: v for k, v in f.items() if v.startswith(("NodeSocketFloat", "NodeSocketInt", "NodeSocketVector", "NodeSocketString")) and v not in plain} for n, f in out.items()}
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib", "_bpy", "sockets.json")
with open(path, "w", encoding="utf-8") as f:
    json.dump({n: f for n, f in out.items() if f}, f, indent=1, sort_keys=True)
    f.write("\n")
