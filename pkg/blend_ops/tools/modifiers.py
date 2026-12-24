# SPDX-License-Identifier: GPL-3.0-or-later
"""For check.sh: says where the modifiers in the open file, which this program added, are not as
Blender adds them, and evaluates the objects with them."""
import bpy

print("== each modifier as it was added: nothing")
mods = [m for ob in bpy.data.objects for m in ob.modifiers]
base = {p.identifier for p in bpy.types.Modifier.bl_rna.properties} - {"show_viewport", "show_render", "show_in_editmode", "show_expanded"}
for m in mods:
    want = bpy.data.objects.new("x", m.id_data.data).modifiers.new("x", m.type)
    for p in m.bl_rna.properties:
        if p.identifier in base or p.is_readonly or p.type in {"POINTER", "COLLECTION"}:
            continue
        a, b = getattr(want, p.identifier), getattr(m, p.identifier)
        if getattr(p, "is_array", False):
            a, b = [x for x in a], [x for x in b]
        if a != b:
            print("%s.%s: %s, %s" % (m.type, p.identifier, a, b))
# With the settings that need a curve of the modifier.
for m in mods:
    for p, v in (("profile_type", "CUSTOM"), ("falloff_type", "CURVE")):
        if hasattr(m, p):
            setattr(m, p, v)
    if m.type in {"HOOK", "WARP"} or m.type.startswith("VERTEX_WEIGHT"):
        m.id_data.vertex_groups.new(name="Group").add(range(8), 0.5, "REPLACE")
        setattr(m, "vertex_group_a" if hasattr(m, "vertex_group_a") else "vertex_group", "Group")
    for p in ("object", "object_from", "object_to", "target"):
        if m.type in {"HOOK", "WARP", "VERTEX_WEIGHT_PROXIMITY"} and hasattr(m, p):
            setattr(m, p, bpy.data.objects["Camera" if p == "object_to" else "Cube"])
graph = bpy.context.evaluated_depsgraph_get()
print(len(mods), "modifiers,", sum(len(m.id_data.evaluated_get(graph).data.vertices) for m in mods), "vertices")
print("--")
