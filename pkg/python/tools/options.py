# SPDX-License-Identifier: GPL-3.0-or-later
"""Asks Blender for the options (`bl_options`) of its operators and which of their properties are
not saved with a preset, and writes them to lib/_bpy/options.json.

blender -b --factory-startup --python pkg/python/tools/options.py"""
import json
import os

import bpy

out, skipped = {}, {}
for module in dir(bpy.ops):
    for name in dir(getattr(bpy.ops, module)):
        op = getattr(getattr(bpy.ops, module), name)
        if not hasattr(bpy.types, op.idname()):
            out.setdefault(" ".join(sorted(op.bl_options)), []).append(op.idname())
            skip = [p.identifier for p in op.get_rna_type().properties if p.is_skip_save and p.identifier != "rna_type"]
            if skip:
                skipped[op.idname()] = skip
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib", "_bpy", "options.json"), "w", encoding="utf-8") as f:
    json.dump({"options": {k: sorted(v) for k, v in out.items()}, "not saved": skipped}, f, indent=1, sort_keys=True)
    f.write("\n")
