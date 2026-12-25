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


# Follow from other settings, or stand for the same number.
FOLLOW = {"has_cache_baked_any", "point_caches", "edit", "active_index"}


def compare(x, settings, at):
    for key, want in settings.items():
        p = x.bl_rna.properties.get(key)
        # The length of hair is the speed along the normal under another name.
        other = "normal_factor" if getattr(x, "type", "") == "HAIR" else "hair_length"
        if p is None or key in FOLLOW or key == other:
            continue
        if isinstance(want, dict):
            compare(getattr(x, key), want, at + "." + key)
            continue
        if isinstance(want, list) and want and isinstance(want[0], dict):
            for i, item in enumerate(want):
                compare(getattr(x, key)[i], item, "%s.%s[%d]" % (at, key, i))
            continue
        if p.is_readonly:
            continue
        now = plain(getattr(x, key))
        if isinstance(getattr(x, key), bpy.types.ID) and isinstance(want, str):
            # A collection is told as Collection/Name.
            want = want.split("/", 1)[-1]
        if now == "" and p.type == "ENUM":
            # Blender stores this value, but does not offer it together with the other settings.
            continue
        if x.bl_rna.identifier == "PointCache" and "particle_system" in at and key.startswith("frame_"):
            # Follow from when the particles are emitted.
            continue
        if not alike(now, set(want) if isinstance(now, set) else want):
            print("DIFFERS %s.%s: %s in Blender, %s here" % (at, key, now, want))


ob = bpy.data.objects["Cube"]
want = json.load(open(sys.argv[sys.argv.index("--") + 1]))
if "field" in want:
    compare(bpy.context.scene, {"rigidbody_world": want.pop("rigidbody_world")}, want["field"]["type"])
    compare(ob, want, want["field"]["type"])
for m in ob.modifiers:
    compare(m, want, m.type)
print("COMPARED")
ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
print("READ")
