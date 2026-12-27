# SPDX-License-Identifier: GPL-3.0-or-later
"""`bpy.types`: every type of Blender with every property and function it has, and how classes and objects of them behave."""
CLEAN = True
SETUP = """
import bpy
T = bpy.types; C, D = bpy.context, bpy.data
def t(f, *a, **k):
    try: return f(*a, **k)
    except Exception as e: return type(e).__name__, str(e).split(" at 0x")[0]
# Those that register while Blender runs are of its add-ons and its user interface.
EVERY = [n for n in dir(T) if n[0] != "_" and isinstance(getattr(T, n), type) and issubclass(getattr(T, n), T.bpy_struct) and getattr(T, n).__module__ in ("bpy.types", "bpy_types")]
EVERY = [n for n in EVERY if getattr(getattr(T, n), "bl_rna", None) and not any(b.__name__ in ("Panel", "Menu", "Header", "UIList", "Operator", "KeyingSetInfo", "AddonPreferences", "PropertyGroup", "AssetShelf", "FileHandler", "Macro", "RenderEngine", "Gizmo", "GizmoGroup", "NodeTree", "Node") for b in getattr(T, n).__mro__[1:] if b.__name__ != n and b.__name__ != "NodeTree")]
# What dir() lists for the class in Blender beyond its properties, without what the scripts of its user interface register.
NAMES = {"bpy_struct": "as_pointer bl_rna_get_subclass bl_rna_get_subclass_py driver_add driver_remove get id_data id_properties_clear id_properties_ensure id_properties_ui is_property_hidden is_property_overridable_library is_property_readonly is_property_set items keyframe_delete keyframe_insert keys path_from_id path_from_module path_resolve pop property_overridable_library_set property_unset rna_ancestors type_recast values",
         "Object": "bl_rna children children_recursive evaluated_geometry users_collection users_scene",
         "Mesh": "bl_rna edge_creases edge_creases_ensure edge_creases_remove edge_keys from_pydata shade_flat shade_smooth vertex_creases vertex_creases_ensure vertex_creases_remove vertex_paint_mask vertex_paint_mask_ensure vertex_paint_mask_remove",
         "Scene": "bl_rna update_render_engine",
         "Material": "bl_rna inline_shader_nodes",
         "Collection": "bl_rna children_recursive users_dupli_group",
         "Bone": "AxisRollFromMatrix MatrixFromAxisRoll basename bl_rna center children_recursive children_recursive_basename parent_index parent_recursive translate vector x_axis y_axis z_axis",
         "PoseBone": "basename bl_rna center children children_recursive children_recursive_basename parent_index parent_recursive translate vector x_axis y_axis z_axis",
         "EditBone": "align_orientation basename bl_rna center children children_recursive children_recursive_basename parent_index parent_recursive transform translate vector x_axis y_axis z_axis",
         "Context": "bl_rna copy temp_override",
         "BlendData": "batch_remove bl_rna file_path_foreach file_path_map orphans_purge temp_data user_map",
         "Text": "as_module bl_rna region_as_string region_from_string",
         "Operator": "as_keywords bl_rna poll_message_set",
         "Panel": "append bl_rna is_extended prepend remove",
         "Menu": "append bl_rna draw_collapsible draw_preset is_extended path_menu prepend remove",
         "Header": "append bl_rna is_extended prepend remove",
         "UIList": "append bl_rna is_extended prepend remove",
         "WorkSpace": "bl_rna status_text_set status_text_set_internal",
         "WindowManager": "asset_library_status_begin_loading asset_library_status_failed_loading asset_library_status_finished_loading asset_library_status_ping_asset_file_failed asset_library_status_ping_asset_file_progress asset_library_status_ping_asset_file_succeeded asset_library_status_ping_finished_download_queue asset_library_status_ping_loaded_new_pages asset_library_status_ping_loaded_new_preview asset_library_status_ping_metafiles_in_place asset_library_status_ping_still_loading bl_rna clipboard draw_cursor_add draw_cursor_remove fileselect_add gizmo_group_type_ensure gizmo_group_type_unlink_delayed invoke_confirm invoke_popup invoke_props_dialog invoke_props_popup invoke_search_popup modal_handler_add operator_properties_last piemenu_begin__internal piemenu_end__internal popmenu_begin__internal popmenu_end__internal popover popover_begin__internal popover_end__internal popup_menu popup_menu_pie register_node_group_operators tag_script_reload",
         "Macro": "bl_rna define",
         "NodeTree": "bl_rna",
         "NodeSocket": "bl_rna links",
         "Texture": "bl_rna users_material users_object_modifier",
         "Gizmo": "bl_rna draw_custom_shape new_custom_shape target_get_range target_get_value target_set_handler target_set_value",
         "RenderEngine": "bl_rna"}
class P(T.PropertyGroup):
    a: bpy.props.IntProperty(default=4)
    b: bpy.props.StringProperty()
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
[(n, [prop(p) for p in getattr(T, n).bl_rna.properties if not p.is_runtime or p.identifier.startswith("cycles")]) for n in part(0, 5)]
[(n, [prop(p) for p in getattr(T, n).bl_rna.properties if not p.is_runtime or p.identifier.startswith("cycles")]) for n in part(1, 5)]
[(n, [prop(p) for p in getattr(T, n).bl_rna.properties if not p.is_runtime or p.identifier.startswith("cycles")]) for n in part(2, 5)]
[(n, [prop(p) for p in getattr(T, n).bl_rna.properties if not p.is_runtime or p.identifier.startswith("cycles")]) for n in part(3, 5)]
[(n, [prop(p) for p in getattr(T, n).bl_rna.properties if not p.is_runtime or p.identifier.startswith("cycles")]) for n in part(4, 5)]
[(n, p.identifier, [(i.identifier, i.name, i.description, i.icon, i.value) for i in p.enum_items_static]) for n in ("Object", "Modifier", "Constraint", "Light", "Image", "RenderSettings", "Mesh", "Material", "Camera", "FCurve", "Keyframe") for p in getattr(T, n).bl_rna.properties if p.type == "ENUM"]
[(n, [(f.identifier, f.description, f.use_self, f.is_registered, f.is_registered_optional, [(p.identifier, p.type, p.is_output, p.is_required) for p in f.parameters]) for f in getattr(T, n).bl_rna.functions]) for n in EVERY]
[(n, [x for x in NAMES[n].split() if not hasattr(getattr(T, n), x)]) for n in NAMES]
t(T.Object), t(T.Object, 1), t(getattr, T, "Nope"), t(T.bpy_struct), T.Object.__module__, repr(T.Object), T.ID.__doc__, type(T).__name__, t(getattr, T.Object, "location"), t(setattr, D, "nope", 1), T.Object.bl_rna.properties["location"].array_length
o = D.objects.new("O", None); type(o) is T.Object, isinstance(o, T.ID), o.bl_rna is T.Object.bl_rna, o.bl_rna.properties["name"].type, o.rna_type.identifier, T.Object.bl_rna_get_subclass_py("Nope"), o.is_property_readonly("type"), o.is_property_hidden("name"), t(o.is_property_set, "nope"), o.path_from_id("location"), t(o.path_from_id, "nope")
bpy.utils.register_class(P), setattr(T.Object, "pp", bpy.props.PointerProperty(type=P)), D.objects["O"].pp.a if "O" in D.objects else None, T.Object.bl_rna.properties["pp"].fixed_type.identifier, delattr(T.Object, "pp"), t(getattr, D.objects.new("Q", None), "pp"), bpy.utils.unregister_class(P)
"""
