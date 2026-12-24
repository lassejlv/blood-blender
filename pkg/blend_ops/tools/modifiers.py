# SPDX-License-Identifier: GPL-3.0-or-later
"""For check.sh: says where the modifiers in the open file, which this program added, are not as
Blender adds them, and evaluates the object with them."""
import bpy

ob = bpy.data.objects["Cube"]
print("== each modifier as it was added: nothing")
for m in ob.modifiers:
    base = {p.identifier for p in bpy.types.Modifier.bl_rna.properties} - {"show_viewport", "show_render", "show_in_editmode", "show_expanded"}
    want = bpy.data.objects.new("x", ob.data).modifiers.new("x", m.type)
    for p in m.bl_rna.properties:
        if p.identifier in base or p.type in {"POINTER", "COLLECTION"}:
            continue
        a, b = getattr(want, p.identifier), getattr(m, p.identifier)
        if getattr(p, "is_array", False):
            a, b = [x for x in a], [x for x in b]
        if a != b:
            print("%s.%s: %s, %s" % (m.type, p.identifier, a, b))
print(len(ob.modifiers), "modifiers,", len(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices), "vertices")
print("--")
