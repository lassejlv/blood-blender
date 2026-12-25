# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes lib/_bpy/keymaps.json: the keymaps that Blender makes itself, with the words of the modal ones and the names of keys.

    ~/blender/blender -b --factory-startup --python pkg/python/tools/keymaps.py
"""
import json
import os

import bpy

maps = bpy.context.window_manager.keyconfigs.default.keymaps
found = [[k.name, k.space_type, k.region_type, [[i.identifier, i.name, i.description, i.icon, i.value] for i in k.modal_event_values] if k.is_modal else None] for k in maps]
items = bpy.context.window_manager.keyconfigs.new("probe").keymaps.new("probe").keymap_items
names, kinds = {}, {}
for e in bpy.types.KeyMapItem.bl_rna.properties["type"].enum_items:
    probe = items.new("probe", e.identifier, "PRESS")
    kinds.setdefault(probe.map_type, []).append(e.identifier)
    if [probe.to_string(), probe.to_string(compact=True)] != [e.name] * 2:
        names[e.identifier] = [probe.to_string(), probe.to_string(compact=True)]
mods = {m: items.new("probe", "NONE", "PRESS", **{m: 1}).to_string() for m in ("shift", "ctrl", "alt", "oskey", "hyper")}
lists = {}
for kind, types in kinds.items():
    try:
        items.new("probe", types[-1], "PRESS").type = "NONE_SUCH"
    except TypeError as e:
        lists[kind] = str(e).split("(", 1)[1].rstrip(")").replace("'", "").split(", ")
at = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib", "_bpy", "keymaps.json")
with open(at, "w", encoding="utf-8") as f:
    json.dump({"maps": found, "names": names, "modifiers": mods, "kinds": kinds, "types": lists}, f, separators=(",", ":"), ensure_ascii=False)
    f.write("\n")
print(len(found), "keymaps", len(names), "names", mods, {k: (len(kinds[k]), len(v)) for k, v in lists.items()})
