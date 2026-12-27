# SPDX-License-Identifier: GPL-3.0-or-later
"""Every member of `bpy.context`, asked in nine situations."""
STORY = True
CLEAN = True
SETUP = """
import bpy
C, D = bpy.context, bpy.data
def t(f, *a, **k):
    try: return f(*a, **k)
    except Exception as e: return type(e).__name__, str(e).split(" at 0x")[0]
def show(v):
    if isinstance(v, (list, tuple)): return [show(x) for x in v]
    if isinstance(v, bpy.types.bpy_struct): return type(v).__name__, repr(v).split(" at 0x")[0]
    if isinstance(v, bpy.types.bpy_prop_collection): return [show(x) for x in v]
    return v if isinstance(v, (str, int, float, type(None))) else type(v).__name__
def mode(m): return bpy.ops.object.mode_set(mode=m)
def pick(*names):
    if C.object and C.object.mode != "OBJECT": mode("OBJECT")
    for o in C.view_layer.objects: o.select_set(o.name in names)
    C.view_layer.objects.active = D.objects.get(names[0]) if names else None
for kind in ("objects", "meshes", "cameras", "lights"):
    for x in list(getattr(D, kind)): getattr(D, kind).remove(x)
def mesh(n):
    m = D.meshes.new(n); m.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [], [(0, 1, 2, 3)]); return m
def add(n, d): o = D.objects.new(n, d); C.collection.objects.link(o); return o
a, b, e = add("A", mesh("A")), add("B", mesh("B")), add("E", None); b.hide_viewport = False
rig = D.armatures.new("Rig"); r = add("R", rig); pick("R"); mode("EDIT")
one = rig.edit_bones.new("One"); one.tail = (0, 0, 1); two = rig.edit_bones.new("Two"); two.head = (0, 0, 1); two.tail = (0, 0, 2); two.parent = one; two.use_connect = True; mode("OBJECT")
h = add("H", mesh("H")); h.hide_set(True); s = add("S", mesh("S")); s.hide_select = True
"""
STATES = """
pick("A", "B")
pick()
pick("E")
pick("A"); mode("EDIT")
pick("R"); mode("POSE"); [setattr(x, "select", x.name == "Two") for x in r.pose.bones]; rig.bones.active = rig.bones["Two"]
pick("R"); mode("EDIT"); [setattr(x, "select", x.name == "One") for x in rig.edit_bones]; rig.edit_bones.active = rig.edit_bones["One"]
pick("A"); mode("WEIGHT_PAINT")
pick("A"); mode("SCULPT")
pick("B"); b.keyframe_insert("location", frame=1); C.scene.timeline_markers.new("M", frame=3)
"""
MEMBERS = """active_action active_annotation_layer active_bone active_editable_fcurve active_nla_strip active_nla_track active_object active_operator active_pose_bone active_strip annotation_data
annotation_data_owner area asset asset_library_reference collection edit_object editable_bones editable_fcurves editable_objects engine gizmo_group grease_pencil image_paint_object
layer_collection markers mode object objects_in_mode objects_in_mode_unique_data particle_edit_object pose_object property region region_data region_popup scene sculpt_object
selectable_objects selected_bones selected_editable_actions selected_editable_bones selected_editable_fcurves selected_editable_keyframes selected_editable_objects selected_editable_strips selected_markers
selected_movieclip_tracks selected_nla_strips selected_objects selected_pose_bones selected_pose_bones_from_active_object selected_strips selected_visible_actions selected_visible_fcurves sequencer_scene
space_data strips tool_settings ui_list vertex_paint_object view_layer visible_bones visible_fcurves visible_objects visible_pose_bones weight_paint_object window_manager""".split()
CASES = {m: "\n".join(line + "; hasattr(C, %r), show(getattr(C, %r, None)), %r in dir(C)" % (m, m, m) for line in STATES.strip().split("\n")) for m in MEMBERS}
CASES.update({
    "bl_rna": "C.bl_rna.identifier, sorted(p.identifier for p in C.bl_rna.properties), sorted(f.identifier for f in C.bl_rna.functions), C.rna_type == C.bl_rna, type(C).__name__, repr(C).split(' at ')[0]",
    "rna_type": "C.rna_type.identifier, C.rna_type.name, C.rna_type.description",
    "blend_data": "type(C.blend_data).__name__, C.blend_data == D, show(C.blend_data.scenes)",
    "copy": "x = C.copy(); type(x).__name__, x['scene'] == C.scene, x['active_object'], sorted(k for k in x if k in ('scene', 'mode', 'copy', 'object', 'bl_rna', 'rna_type', 'view_layer')), t(C.copy, 1)",
    "path_resolve": "C.path_resolve('scene.name'), C.path_resolve('scene').name, t(C.path_resolve, 'nope'), t(C.path_resolve), C.path_resolve('scene.render.resolution_x'), t(C.path_resolve, 'object.location[0]')",
    "evaluated_depsgraph_get": "x = C.evaluated_depsgraph_get(); type(x).__name__, x.scene == C.scene, x.mode, x.view_layer.name, t(C.evaluated_depsgraph_get, 1)",
    "temp_override": """
pick("A"); c = C.temp_override(active_object=b, selected_objects=[b, e], object=b); type(c).__name__, type(c.__enter__()).__name__, C.active_object.name, show(C.selected_objects), C.object.name, c.__exit__(None, None, None), C.active_object.name
with_ = C.temp_override(mine=3); type(with_.__enter__()).__name__, hasattr(C, "mine"), "mine" in C.copy(), "mine" in dir(C), with_.__exit__(None, None, None), hasattr(C, "mine")
t(C.temp_override, 1), t(C.temp_override, window=3), t(C.temp_override, area="x")
c = C.temp_override(active_object=b, object=b); type(c.__enter__()).__name__, bpy.ops.object.shade_smooth.poll(), c.logging_set(True), c.logging_set(False), c.__exit__(None, None, None)
""",
    "preferences": "type(C.preferences).__name__, C.preferences == bpy.context.preferences, C.preferences.edit.undo_steps, C.preferences.view.language, len(C.preferences.addons) >= 0, C.preferences.filepaths.use_relative_paths",
    "window": "show(C.window), C.window.width > 0, C.window == C.window_manager.windows[0], C.window.scene == C.scene, C.window.view_layer.name, C.window.parent, C.window.stereo_3d_display.display_mode",
    "workspace": "show(C.workspace), C.workspace.name, C.workspace.object_mode, C.workspace.use_filter_by_owner, C.workspace == C.window.workspace, show(C.workspace.screens), len(C.workspace.tools)",
    "screen": """
show(C.screen), C.screen == C.window.screen, sorted((a.type, a.ui_type) for a in C.screen.areas), C.screen.is_animation_playing, C.screen.show_fullscreen
[(a.type, sorted(r.type for r in a.regions), a.spaces.active.type, len(a.spaces)) for a in sorted(C.screen.areas, key=lambda a: a.type)]
""",
})
