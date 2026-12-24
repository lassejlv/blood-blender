# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes templates.blood: one new node of every type, as the real Blender 5.3.1 makes it, in a packed .blend.

~/blender/blender --background --factory-startup --python tools/gen_templates.py -- templates.blood
"""
import base64
import os
import sys
import tempfile

import bpy

target = sys.argv[-1]
trees, count = set(), 0
for tree_type in ("GeometryNodeTree", "ShaderNodeTree", "CompositorNodeTree", "TextureNodeTree"):
    tree = bpy.data.node_groups.new(tree_type, tree_type)
    tree.use_fake_user = False
    if hasattr(tree, "interface") and tree_type == "CompositorNodeTree":
        tree.interface.new_socket("Image", in_out="INPUT", socket_type="NodeSocketColor")
        tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    for cls in sorted(dir(bpy.types)):
        t = getattr(bpy.types, cls)
        if not (isinstance(t, type) and issubclass(t, bpy.types.Node)):
            continue
        try:
            node = tree.nodes.new(cls)
        except Exception:
            continue
        node.name = cls
        count += 1
    bpy.context.view_layer.update()
    trees.add(tree)
path = os.path.join(tempfile.mkdtemp(), "t.blend")
bpy.data.libraries.write(path, trees, compress=True)
data = open(path, "rb").read()
with open(target, "w") as f:
    f.write("// SPDX-License-Identifier: GPL-3.0-or-later\n")
    f.write("// Written by tools/gen_templates.py with Blender 5.3.1. Do not edit.\n")
    f.write("namespace blendfile\n\n")
    f.write(f"/// A .blend file with a new node of each type: {count} in four trees, as base64.\n")
    f.write(f'priv const TEMPLATES: str = "{base64.b64encode(data).decode()}"\n')
print("TEMPLATES", count, len(data))
