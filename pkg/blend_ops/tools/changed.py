# SPDX-License-Identifier: GPL-3.0-or-later
"""For check.sh: says where the modifier of the open file, whose settings app/saving_tests.blood
changed, is not what it was changed to, and evaluates it.
usage: blender -b ID.blend -P changed.py -- ID.json
"""
import json
import sys

import bpy


def plain(v):
    if isinstance(v, bpy.types.ID):
        return v.name
    if hasattr(v, "__len__") and not isinstance(v, (str, set)):
        return [plain(x) for x in v]
    return v


def alike(a, b):
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(alike(x, y) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= 1e-5 * max(1, abs(a))
    return a == b


ob = bpy.data.objects["Cube"]
for m in ob.modifiers:
    for key, want in json.load(open(sys.argv[sys.argv.index("--") + 1])).items():
        if key not in m.bl_rna.properties or m.bl_rna.properties[key].is_readonly:
            continue
        now = plain(getattr(m, key))
        if key.startswith("layers_") and now == "":
            # The value for the active layer, which Blender stores but does not offer here.
            continue
        if not alike(now, set(want) if isinstance(now, set) else want):
            print("DIFFERS %s.%s: %s in Blender, %s here" % (m.type, key, now, want))
ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
print("READ")
