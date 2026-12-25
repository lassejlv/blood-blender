# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes defaults.blood: the keymaps, key names and keymap tree of Blender 5.3.1.

usage: blender --background --factory-startup --python pkg/keymap/defaults.py -- pkg/keymap/defaults.blood
"""
import json
import sys

import bpy
from bl_keymap_utils import keymap_hierarchy
from bl_keymap_utils.io import repr_f32

CONFIGS = ("Blender", "Industry_Compatible", "Blender_27x")


def properties(p):
    """What an item sets, without what it leaves at the default."""
    out = {}
    for prop in p.bl_rna.properties if p else ():
        name = prop.identifier
        if name == "rna_type":
            continue
        value = getattr(p, name)
        if prop.type == "POINTER":
            value = properties(value)
            if not value:
                continue
        elif not p.is_property_set(name):
            continue
        elif isinstance(value, set):
            value = sorted(value)
        elif isinstance(value, float):
            value = float(repr_f32(value))
        elif hasattr(value, "__len__") and not isinstance(value, str):
            value = list(value)
        out[name] = value
    return out


def line(item, modal):
    """id, operator, type, value, modifiers, key modifier, direction, repeat, active and properties."""
    mods = "".join("-" if m < 0 else str(int(m)) for m in (item.shift, item.ctrl, item.alt, item.oskey, item.hyper))
    props = None if modal else properties(item.properties)
    return "|".join([str(item.id), item.propvalue if modal else item.idname, item.type, item.value, mods, item.key_modifier, item.direction,
                     str(int(item.repeat)), str(int(item.active)), json.dumps(props, separators=(",", ":"), ensure_ascii=False) if props else ""])


def quoted(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("$", "\\$") + '"'


def key_names(keymap):
    item = keymap.keymap_items.new("none", "A", "PRESS")
    out = []
    for key in bpy.types.KeyMapItem.bl_rna.properties["type"].enum_items_static:
        if key.identifier in {"", "NONE"}:
            continue
        for kind in ("KEYBOARD", "MOUSE", "NDOF", "TEXTINPUT", "TIMER"):
            item.map_type = kind
            try:
                item.type = key.identifier
                break
            except TypeError:
                continue
        else:
            continue
        out.append(f"    ({quoted(key.identifier)}, {quoted(key.name)}, {quoted(key.description)}, {quoted(item.map_type)}),")
    keymap.keymap_items.remove(item)
    return out


def tree(entries, depth, out):
    for name, _space, _region, children in entries:
        out.append(f"    ({depth}, {quoted(name)}),")
        tree(children, depth + 1, out)
    return out


def table(out, doc, name, kind, rows):
    out += ["", "/// " + doc, f"priv const {name}: [{kind}; {len(rows)}] = [", *rows, "]"]


bpy.utils.keyconfig_init()
configs = bpy.context.window_manager.keyconfigs
out = ["// SPDX-License-Identifier: GPL-3.0-or-later",
       "// Written by defaults.py from scripts/presets/keyconfig and bl_keymap_utils/keymap_hierarchy.py. Do not edit.", "namespace keymap"]
plain = {}
for config in CONFIGS:
    if config != "Blender":
        bpy.utils.keyconfig_set(bpy.utils.preset_find(config, "keyconfig"))
        configs.update()
    rows = []
    for m in configs.active.keymaps:
        text = "\n".join(line(i, m.is_modal) for i in m.keymap_items)
        if config == "Blender":
            plain[m.name] = text
        elif plain.get(m.name) == text:
            continue
        rows.append(f'    ("{m.name}", "{m.space_type}", "{m.region_type}", {str(m.is_modal).lower()}, {quoted(text)}),')
    doc = "Name, space, region, whether it is modal, and an item in each line."
    if config != "Blender":
        doc = "The keymaps in which this configuration differs from Blender's."
    table(out, doc, config.upper(), "(str, str, str, bool, str)", rows)
table(out, "Key, name, short name if it has one, and kind.", "KEYS", "(str, str, str, str)", key_names(configs.addon.keymaps.new("x")))
table(out, "How deep it is and its name, in the order of the keymap editor.", "TREE", "(u32, str)", tree(keymap_hierarchy.generate(), 0, []))
with open(sys.argv[-1], "w", encoding="utf-8") as f:
    f.write("\n".join(out) + "\n")
