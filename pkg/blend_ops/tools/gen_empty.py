# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes empty.blood: Blender's startup file without objects, which new documents are saved into.

    ~/blender/blender -b --factory-startup -P pkg/blend_ops/tools/gen_empty.py
"""
import base64
import os
import tempfile

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.read_factory_settings(use_empty=True)
path = os.path.join(tempfile.mkdtemp(), "empty.blend")
bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
data = open(path, "rb").read()
with open(os.path.join(HERE, "..", "empty.blood"), "w") as f:
    f.write("// SPDX-License-Identifier: GPL-3.0-or-later\n// Written by tools/gen_empty.py. Do not edit.\n\nnamespace blend_ops\n\n/// The startup file of Blender 5.3.1 without its objects: a scene, and the window layouts. Packed, as base64.\n")
    f.write('priv const EMPTY_BLEND: str = "%s"\n' % base64.b64encode(data).decode())
print("DONE", len(data))
