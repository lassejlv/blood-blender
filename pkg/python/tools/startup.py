# SPDX-License-Identifier: GPL-3.0-or-later
"""Asks Blender for what a new file holds that `pkg/core` has no place for: the window, screens, workspaces, the palette
and the line style. Writes lib/_bpy/startup.json.xz with every value that differs from what its type starts with.

blender -b --factory-startup --python pkg/python/tools/startup.py"""
import importlib.util
import json
import lzma
import os

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "..", "lib", "_bpy")
_spec = importlib.util.spec_from_file_location("schema", os.path.join(LIB, "schema.py"))
schema = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(schema)

KINDS = ("window_managers", "workspaces", "screens", "palettes", "linestyles")
#: What depends on the machine, or repeats what is stored elsewhere.
SKIP = {"rna_type", "users", "session_uid", "original", "id_type", "name_full", "is_evaluated", "is_library_indirect", "is_missing", "is_embedded_data",
        "is_runtime_data", "is_editable", "is_linked_packed", "keyconfigs", "operators", "addon_keyconfig", "preview", "tag", "node_tree", "bl_system_properties"}
owners = {b.as_pointer(): (p.identifier, b.name) for p in bpy.data.bl_rna.properties if p.type == "COLLECTION" and p.identifier != "all_ids"
          for b in getattr(bpy.data, p.identifier)}


def plain(v):
    if isinstance(v, (bool, int, float, str)) or v is None:
        return v
    if isinstance(v, set):
        return sorted(v)
    out = []
    for x in v:
        out += plain(x) if hasattr(x, "__len__") else [x]
    return out


def dump(s, above=()):
    out = {}
    known = schema.struct(s.bl_rna.identifier) if schema.has(s.bl_rna.identifier) else None
    for p in s.bl_rna.properties:
        if p.identifier in SKIP or known is None or known.find(p.identifier) is None:
            continue
        try:
            v = getattr(s, p.identifier)
        except Exception:
            continue
        if p.type == "COLLECTION":
            items = [x and one(x, p, above) for x in v]
            if items and all(x is not None for x in items):
                out[p.identifier] = items
        elif p.type == "POINTER":
            x = None if v is None else one(v, p, above)
            if x:
                out[p.identifier] = x
        else:
            start = known.find(p.identifier).start()
            v = plain(v)
            if v != plain(start):
                out[p.identifier] = v
    return out


def one(x, p, above):
    here = x.as_pointer(), x.bl_rna.identifier
    if isinstance(x, bpy.types.ID):
        return {"rna:block": list(owners[x.as_pointer()])} if x.as_pointer() in owners else None
    if here in above or len(above) > 5:
        return None
    d = dump(x, above + (here,))
    if x.bl_rna.identifier != p.fixed_type.identifier:
        d["rna:type"] = x.bl_rna.identifier
    return d


out = {k: [dict(dump(b), **{"rna:type": b.bl_rna.identifier, "rna:users": b.users - b.use_fake_user}) for b in getattr(bpy.data, k)] for k in KINDS}
text = json.dumps(out, sort_keys=True, separators=(",", ":"))
with lzma.open(os.path.join(LIB, "startup.json.xz"), "wt", encoding="utf-8", preset=9) as f:
    f.write(text)
print("I", len(text), {k: len(v) for k, v in out.items()})
