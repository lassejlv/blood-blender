# SPDX-License-Identifier: GPL-3.0-or-later
"""Opens two files in the real Blender and compares everything its Python can see in them.

~/blender/blender --background --factory-startup --python tools/compare.py -- a.blend b.blend [c.blend d.blend ..]

Prints one line for each pair, and the first differences.
"""
import math
import sys

import bpy

SKIP = {"rna_type", "bl_rna", "session_uid", "is_updated", "is_updated_data", "original", "is_evaluated", "filepath",
        "preview", "icon_id", "bindcode", "depsgraph", "statistics"}


def plain(v):
    """A value that does not refer to the open file: that would crash once the next file is open."""
    if isinstance(v, float) and math.isnan(v):
        return "nan"
    if isinstance(v, (int, float, str, bool, bytes, type(None))):
        return v
    return [plain(x) for x in v]


def walk(item, path, out, seen):
    key = (item.as_pointer(), item.bl_rna.identifier)
    if key in seen:
        out[path] = "seen " + item.bl_rna.identifier
        return
    seen.add(key)
    for p in item.bl_rna.properties:
        name = p.identifier
        if name in SKIP:
            continue
        here = f"{path}.{name}"
        try:
            value = getattr(item, name)
        except Exception as e:
            out[here] = "error"
            continue
        if p.type == "POINTER":
            if value is None:
                out[here] = None
            elif isinstance(value, bpy.types.ID) and not value.is_embedded_data:
                out[here] = value.name_full
            else:
                walk(value, here, out, seen)
        elif p.type == "COLLECTION":
            out[here + ".len"] = len(value)
            for i, x in enumerate(value):
                if isinstance(x, bpy.types.ID):
                    out[f"{here}[{i}]"] = x.name_full
                elif x is not None:
                    walk(x, f"{here}[{i}]", out, seen)
        elif getattr(p, "is_array", False):
            out[here] = plain(value)
        elif isinstance(value, set):
            out[here] = sorted(value)
        else:
            out[here] = plain(value)
    if hasattr(item, "keys"):
        try:
            for k in item.keys():
                v = item[k]
                if isinstance(v, (list, tuple)):
                    v = [x.to_dict() if hasattr(x, "to_dict") else x for x in v]
                out[f"{path}[{k!r}]"] = str(v.to_dict() if hasattr(v, "to_dict") else v.to_list() if hasattr(v, "to_list") else v)
        except TypeError:
            pass


def everything(path):
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False)
    out = {}
    for kind in sorted(dir(bpy.data)):
        items = getattr(bpy.data, kind)
        if isinstance(items, bpy.types.bpy_prop_collection):
            out[kind + ".len"] = len(items)
            for x in items:
                if isinstance(x, bpy.types.ID):
                    walk(x, f"{kind}[{x.name_full!r}]", out, set())
    return out


if __name__ == "__main__":
    files = sys.argv[sys.argv.index("--") + 1:]
    bad = 0
    for a, b in zip(files[::2], files[1::2]):
        x, y = everything(a), everything(b)
        wrong = [k for k in x if x[k] != y.get(k, "missing")] + [k for k in y if k not in x]
        print(f"compare {a}: {len(x)} values, {len(wrong)} differ")
        for k in wrong[:12]:
            print("   ", k, x.get(k, "missing"), y.get(k, "missing"))
        bad += bool(wrong)
    print("compare done,", bad, "files differ")
    sys.exit(bool(bad))
