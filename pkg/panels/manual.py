# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes manual.blood: the pages of Blender's manual and the RNA classes that links to it name.

usage: blender --background --factory-startup --python pkg/panels/manual.py -- pkg/panels/manual.blood
"""
import re
import sys

import bpy
from _rna_manual_reference import url_manual_mapping

pages = {}
patterns = []
for pattern, url in url_manual_mapping:
    page, _, anchor = url.partition("#")
    usual = re.sub(r"[._]", "-", pattern.replace("*", ""))
    # The anchor is nearly always the pattern itself.
    patterns.append("|".join([pattern.removeprefix("bpy."), str(pages.setdefault(page, len(pages))), *([anchor] if anchor != usual else [])]))

classes = {}
for name in dir(bpy.types):
    kind = getattr(bpy.types, name)
    rna = getattr(kind, "bl_rna", None)
    if rna is not None and rna.identifier == name and not re.search(r"_(PT|MT|OT|HT|UL|AST|FH|GT|GGT|KT|WST|OT)_", name):
        classes[name] = rna
# Those of add-ons, such as Cycles, are only known to the class they are based on.
for kind in (bpy.types.PropertyGroup, bpy.types.AddonPreferences):
    for sub in kind.__subclasses__():
        if getattr(sub, "is_registered", False):
            classes.setdefault(sub.bl_rna.identifier, sub.bl_rna)
# A class lists what it adds to the one it is based on.
own = []
for name, rna in sorted(classes.items()):
    had = {p.identifier for p in rna.base.properties} if rna.base else {"rna_type"}
    own.append(f"{name}|{rna.base.identifier if rna.base else ''}|,{''.join(p.identifier + ',' for p in rna.properties if p.identifier not in had)}")
# The classes that a path from a data-block goes through.
seen, todo = set(), sorted(name for name, rna in classes.items() if name == "ID" or (rna.base and rna.base.identifier == "ID") or name.endswith("Modifier") or name.endswith("Constraint"))
steps = []
while todo:
    name = todo.pop(0)
    if name in seen:
        continue
    seen.add(name)
    for p in classes[name].properties:
        if p.type in {"POINTER", "COLLECTION"} and p.identifier != "rna_type" and p.fixed_type.identifier in classes:
            kind = p.fixed_type
            is_id = kind.identifier == "ID" or (kind.base and kind.base.identifier in {"ID", "NodeTree", "Light", "Texture", "Curve"})
            if not is_id and (kind.identifier != "Node" and kind.identifier != "NodeSocket"):
                steps.append(f"{name}.{p.identifier}|{kind.identifier}")
                todo.append(kind.identifier)

ob = bpy.context.object
kinds = []
for item in bpy.types.Modifier.bl_rna.properties["type"].enum_items:
    try:
        m = ob.modifiers.new("x", item.identifier)
        if m:
            kinds.append(f"{item.identifier}|{m.bl_rna.identifier}")
            ob.modifiers.clear()
    except (RuntimeError, TypeError):
        pass
for item in bpy.types.Constraint.bl_rna.properties["type"].enum_items:
    c = ob.constraints.new(item.identifier)
    kinds.append(f"{item.identifier}|{c.bl_rna.identifier}")
    ob.constraints.remove(c)


def quoted(lines):
    return '"' + "\\n".join(lines).replace('"', '\\"').replace("$", "\\$") + '"'


out = ["// SPDX-License-Identifier: GPL-3.0-or-later", "// Written by manual.py from scripts/modules/_rna_manual_reference.py and Blender's RNA. Do not edit.", "namespace panels", ""]
for name, doc, lines in [
    ("MANUAL_PAGES", "The pages of the manual", list(pages)),
    ("MANUAL_PATTERNS", "What a page is for: a pattern without bpy., the number of its page, and its anchor when that is not the pattern", patterns),
    ("RNA_CLASSES", "Every class, the one it is based on, and the properties it adds", own),
    ("RNA_STEPS", "The class that a property of another one leads to", steps),
    ("RNA_KINDS", "The class of each modifier and constraint", kinds),
]:
    out += [f"/// {doc}", f"priv const {name}: str = {quoted(lines)}", ""]
    print(name, len(lines), sum(map(len, lines)))
with open(sys.argv[-1], "w", encoding="utf-8") as f:
    f.write("\n".join(out))
