# SPDX-License-Identifier: GPL-3.0-or-later
"""Appends from scene.blend to the default scene in the real Blender, and writes what came of it:
blender -b --factory-startup -P pkg/blend_ops/fixtures/append.py
"""
import json
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import facts

CASES = [
    [{"directory": "Object", "filename": "Cube"}],
    [{"directory": "Object", "filename": "Cube"}, {"directory": "Object", "filename": "Cube"}],
    [{"directory": "Object", "filename": "Follower"}],
    [{"directory": "Object", "files": [{"name": "Spot"}, {"name": "NurbsCircle"}, {"name": "Cube"}], "autoselect": False}],
    [{"directory": "Collection", "filename": "Kids"}],
    [{"directory": "Collection", "files": [{"name": "Kids"}, {"name": "Deep"}]}],
    [{"directory": "Collection", "filename": "Kids", "instance_collections": True}],
    [{"directory": "Collection", "filename": "Deep", "active_collection": False}],
    [{"directory": "Mesh", "filename": "Cube"}],
    [{"directory": "Mesh", "filename": "Cube", "instance_object_data": False}],
    [{"directory": "Light", "filename": "Spot", "autoselect": False}],
    [{"directory": "Material", "filename": "Red", "set_fake": True}],
    [{"directory": "Object", "filename": "Cube", "set_fake": True, "active_collection": False}],
    [{"directory": "World", "filename": "World"}],
    [{"directory": "Scene", "filename": "Second"}],
    [{"directory": "Scene", "filename": "Scene"}],
]

out = []
for steps in CASES:
    bpy.ops.wm.read_factory_settings()
    # Blender leaves this one out of a saved file, and this program never makes it.
    bpy.data.materials.remove(bpy.data.materials["Dots Stroke"])
    bpy.context.scene.cursor.location = (1, 2, 3)
    for args in steps:
        bpy.ops.wm.append(**{**args, "directory": os.path.join(HERE, "scene.blend", args["directory"]) + "/"})
    bpy.context.view_layer.update()
    got = facts.facts()
    for name, f in got.items():
        # Copied as they are, and in scene.json already.
        for k in ("attributes", "faces", "modifiers", "splines"):
            f.pop(k, None)
        # Blender works this out only for the objects of the open scene.
        if name.startswith("Object/") and name[7:] not in bpy.context.view_layer.objects:
            f.pop("matrix_world")
    out.append({"steps": steps, "facts": got})
with open(os.path.join(HERE, "append.json"), "w") as f:
    f.write("[" + ",\n".join(json.dumps(c, separators=(",", ":")) for c in out) + "]\n")
print("CASES", len(out))
