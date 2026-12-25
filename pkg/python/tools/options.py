# SPDX-License-Identifier: GPL-3.0-or-later
"""Asks Blender for the options (`bl_options`) of its operators and writes them to
lib/_bpy/options.json.

blender -b --factory-startup --python pkg/python/tools/options.py"""
import json
import os

import bpy

out = {}
for module in dir(bpy.ops):
    for name in dir(getattr(bpy.ops, module)):
        op = getattr(getattr(bpy.ops, module), name)
        if not hasattr(bpy.types, op.idname()):
            out.setdefault(" ".join(sorted(op.bl_options)), []).append(op.idname())
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib", "_bpy", "options.json"), "w", encoding="utf-8") as f:
    json.dump({k: sorted(v) for k, v in out.items()}, f, indent=1, sort_keys=True)
    f.write("\n")
