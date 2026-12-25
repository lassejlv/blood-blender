# SPDX-License-Identifier: GPL-3.0-or-later
"""`bpy.types`: every type of Blender with every property and function it has, and how classes and objects of them behave."""
SETUP = """
import bpy
T = bpy.types; C, D = bpy.context, bpy.data
def t(f, *a, **k):
    try: return f(*a, **k)
    except Exception as e: return type(e).__name__, str(e).split(" at 0x")[0]
# Those that register while Blender runs are of its add-ons and its user interface.
EVERY = [n for n in dir(T) if n[0] != "_" and isinstance(getattr(T, n), type) and issubclass(getattr(T, n), T.bpy_struct) and getattr(T, n).__module__ in ("bpy.types", "bpy_types")]
EVERY = [n for n in EVERY if getattr(getattr(T, n), "bl_rna", None) and not any(b.__name__ in ("Panel", "Menu", "Header", "UIList", "Operator", "KeyingSetInfo", "AddonPreferences", "PropertyGroup", "AssetShelf", "FileHandler", "Macro", "RenderEngine", "Gizmo", "GizmoGroup", "NodeTree", "Node") for b in getattr(T, n).__mro__[1:] if b.__name__ != n and b.__name__ != "NodeTree")]
def part(i, n): return [x for x in EVERY if len(x) % n == i]
def prop(p):
    out = [p.identifier, p.name, p.description, p.type, p.subtype, p.unit, p.is_readonly, p.is_hidden, p.is_required, p.is_animatable, p.is_never_none]
    if p.type in ("INT", "FLOAT"): out += [p.hard_min, p.hard_max, p.soft_min, p.soft_max, p.step]
    if p.type in ("BOOLEAN", "INT", "FLOAT"): out += [p.array_length, p.default if not p.is_array else tuple(p.default_array)]
    if p.type == "STRING": out += [p.default, p.length_max]
    if p.type == "ENUM": out += [p.is_enum_flag]
    if p.type in ("POINTER", "COLLECTION"): out += [p.fixed_type.identifier]
    return out
"""
ALL = """
len(EVERY), EVERY
[(n, getattr(T, n).bl_rna.identifier, getattr(T, n).bl_rna.name, getattr(T, n).bl_rna.description) for n in EVERY]
[(n, [b.__name__ for b in getattr(T, n).__mro__]) for n in EVERY]
[(n, getattr(T, n).bl_rna.base.identifier if getattr(T, n).bl_rna.base else None, getattr(T, n).bl_rna.nested.identifier if getattr(T, n).bl_rna.nested else None) for n in EVERY]
[(n, [prop(p) for p in getattr(T, n).bl_rna.properties]) for n in part(0, 5)]
[(n, [prop(p) for p in getattr(T, n).bl_rna.properties]) for n in part(1, 5)]
[(n, [prop(p) for p in getattr(T, n).bl_rna.properties]) for n in part(2, 5)]
[(n, [prop(p) for p in getattr(T, n).bl_rna.properties]) for n in part(3, 5)]
[(n, [prop(p) for p in getattr(T, n).bl_rna.properties]) for n in part(4, 5)]
[(n, p.identifier, [(i.identifier, i.name, i.description, i.icon, i.value) for i in p.enum_items_static]) for n in ("Object", "Modifier", "Constraint", "Light", "Image", "RenderSettings", "Mesh", "Material", "Camera", "FCurve", "Keyframe") for p in getattr(T, n).bl_rna.properties if p.type == "ENUM"]
[(n, [(f.identifier, f.description, f.use_self, f.is_registered, f.is_registered_optional, [(p.identifier, p.type, p.is_output, p.is_required) for p in f.parameters]) for f in getattr(T, n).bl_rna.functions]) for n in EVERY]
[(n, sorted(x for x in dir(getattr(T, n)) if x[:2] != "__")) for n in ("Object", "Mesh", "Scene", "Material", "Collection", "Bone", "PoseBone", "Context", "BlendData", "Text", "Operator", "Panel", "ID")]
t(T.Object), t(T.Object, 1), t(getattr, T, "Nope"), t(T.bpy_struct), T.Object.__module__, repr(T.Object), T.ID.__doc__, type(T).__name__, t(getattr, T.Object, "location"), t(setattr, D, "nope", 1), T.Object.bl_rna.properties["location"].array_length
o = D.objects.new("O", None); type(o) is T.Object, isinstance(o, T.ID), o.bl_rna is T.Object.bl_rna, o.bl_rna.properties["name"].type, o.rna_type.identifier, T.Object.bl_rna_get_subclass_py("Nope"), o.is_property_readonly("type"), o.is_property_hidden("name"), t(o.is_property_set, "nope"), o.path_from_id("location"), t(o.path_from_id, "nope")
class P(T.PropertyGroup): a: bpy.props.IntProperty(default=4); b: bpy.props.StringProperty()
bpy.utils.register_class(P), setattr(T.Object, "pp", bpy.props.PointerProperty(type=P)), D.objects["O"].pp.a if "O" in D.objects else None, T.Object.bl_rna.properties["pp"].fixed_type.identifier, delattr(T.Object, "pp"), t(getattr, D.objects.new("Q", None), "pp"), bpy.utils.unregister_class(P)
"""
