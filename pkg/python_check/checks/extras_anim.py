# SPDX-License-Identifier: GPL-3.0-or-later
import os

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scene.py"), encoding="utf-8").read())
STORY = True
SETUP = on("""
import collections.abc, contextlib, dataclasses, typing
from bpy_extras import anim_utils as M
def curves(bag): return bag and [(f.data_path, f.array_index, f.group and f.group.name, [(near(k.co), k.interpolation, k.type) for k in f.keyframe_points]) for f in bag.fcurves]
def options(**k): return M.BakeOptions(**dict(dict(only_selected=False, do_pose=False, do_object=True, do_visual_keying=True, do_constraint_clear=False, do_parents_clear=False, do_clean=False, do_location=True, do_rotation=True, do_scale=True, do_bbone=False, do_custom_props=False), **k))
def moving(name="A", mode="XYZ"):
    o = add(name, grid(name)); o.rotation_mode = mode
    for f in (1, 6): o.location = (f, 2 * f, 0); o.rotation_euler = (0, 0, f * .5); o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)
    return o
def bag(o): return M.animdata_get_channelbag_for_assigned_slot(o.animation_data)
def rig():
    a = D.armatures.new("Rig"); o = add("Rig", a); C.view_layer.objects.active = o; bpy.ops.object.mode_set(mode="EDIT")
    b = a.edit_bones.new("One"); b.head = (0, 0, 0); b.tail = (0, 0, 1); c = a.edit_bones.new("Two"); c.head = (0, 0, 1); c.tail = (0, 1, 2); c.parent = b; bpy.ops.object.mode_set(mode="OBJECT"); return o
class Bag:
    fcurves = None
""")
CASES = {
    "bpy": "M.bpy is bpy",
    "ActionChannelbag": "M.ActionChannelbag is bpy.types.ActionChannelbag",
    "PoseBone": "M.PoseBone is bpy.types.PoseBone",
    "Iterable": "M.Iterable is typing.Iterable",
    "Mapping": "M.Mapping is collections.abc.Mapping",
    "Sequence": "M.Sequence is collections.abc.Sequence",
    "contextlib": "M.contextlib is contextlib",
    "dataclass": "M.dataclass is dataclasses.dataclass",
    "FCurveKey": "M.FCurveKey",
    "ListKeyframes": "M.ListKeyframes",
    "rna_idprop_value_to_python": """
o = add("A"); o["a"] = 3; o["b"] = [1, 2, 3]; o["c"] = {"x": 1.5, "y": [1, 2]}; o["d"] = "t"; [M.rna_idprop_value_to_python(o[k]) for k in "abcd"]
""",
    "BakeOptions": """
options(), options(do_clean=True) == options(), [f.name for f in dataclasses.fields(M.BakeOptions)]
M.BakeOptions(only_selected=True)
""",
    "action_get_channelbag_for_slot": """
o = moving(); a = o.animation_data; b = M.action_get_channelbag_for_slot(a.action, a.action_slot); curves(b), b.slot == a.action_slot, b.slot_handle == a.action_slot.handle
s = a.action.slots.new("OBJECT", "Other"); M.action_get_channelbag_for_slot(a.action, s), M.action_get_channelbag_for_slot(None, s), M.action_get_channelbag_for_slot(a.action, None)
""",
    "action_get_first_suitable_slot": """
a = D.actions.new("Act"); M.action_get_first_suitable_slot(a, "OBJECT"), M.action_get_first_suitable_slot(None, "OBJECT")
s = a.slots.new("MATERIAL", "M"); t = a.slots.new("OBJECT", "O"); u = a.slots.new("OBJECT", "O"); [(x.identifier, x.name_display, x.target_id_type) for x in a.slots], M.action_get_first_suitable_slot(a, "OBJECT").identifier, M.action_get_first_suitable_slot(a, "MATERIAL").identifier, M.action_get_first_suitable_slot(a, "MESH")
""",
    "action_ensure_channelbag_for_slot": """
a = D.actions.new("Act"); s = a.slots.new("OBJECT", "O"); len(a.layers), a.is_empty, a.is_action_layered, a.is_action_legacy
b = M.action_ensure_channelbag_for_slot(a, s); [(l.name, l.influence, l.mix_mode, [(x.type, len(x.channelbags)) for x in l.strips]) for l in a.layers], b.slot == s, len(b.fcurves), len(b.groups), a.is_empty
M.action_ensure_channelbag_for_slot(a, s) == b, len(a.layers[0].strips[0].channelbags)
""",
    "animdata_get_channelbag_for_assigned_slot": """
o = moving(); curves(M.animdata_get_channelbag_for_assigned_slot(o.animation_data)); p = add("B"); M.animdata_get_channelbag_for_assigned_slot(p.animation_data), M.animdata_get_channelbag_for_assigned_slot(p.animation_data_create())
""",
    "KeyframesCo": """
k = M.KeyframesCo(); k.add_paths("location", 3); k.add_paths("scale", 1); k.extend_co_values("location", 3, 1, (1, 2, 3)); k.extend_co_values("location", 3, 5, Vector((4, 5, 6))); k.keyframes_from_fcurve
a = D.actions.new("Act"); s = a.slots.new("OBJECT", "O"); b = M.action_ensure_channelbag_for_slot(a, s); k.insert_keyframes_into_new_action(2, b, "G"); curves(b)
q = M.KeyframesCo(); q.add_paths("location", 3); q.add_paths("scale", 1); [q.extend_co_values("location", 3, f, (f, f, f)) for f in (3, 9)]; [q.extend_co_value("scale", f, f * .5) for f in (3, 9)]; q.insert_keyframes_into_existing_action({(f.data_path, f.array_index): f for f in b.fcurves}, 2, b); curves(b)
q.extend_co_value("nope", 1, 2)
""",
    "bake_action": """
o = moving(); p = add("P"); p.location = (0, 0, 5); p.rotation_euler = (.3, 0, 0); o.parent = p; C.view_layer.update(); a = M.bake_action(o, action=None, frames=range(1, 7, 2), bake_options=options()); a.name, curves(bag(o)), o.parent.name, S.frame_current
M.bake_action(o, action=None, frames=[1], bake_options=options(do_object=False))
o = moving("Q", "QUATERNION"); M.bake_action(o, action=None, frames=range(1, 4), bake_options=options(do_scale=False)).name, curves(bag(o))
o = moving("R"); o["x"] = 2.5; a = M.bake_action(o, action=o.animation_data.action, frames=range(1, 7), bake_options=options(do_clean=True, do_custom_props=True)); a.name, curves(bag(o))
o = moving("T"); o.parent = p; C.view_layer.update(); a = M.bake_action(o, action=None, frames=(1, 6), bake_options=options(do_parents_clear=True)); curves(bag(o)), o.parent
r = rig(); b = r.pose.bones["Two"]; b.rotation_mode = "XYZ"; b.rotation_euler = (.5, 0, 0); r.pose.bones["One"].location = (1, 0, 0); C.view_layer.update(); a = M.bake_action(r, action=None, frames=(1, 2), bake_options=options(do_pose=True, do_object=False)); a.name, curves(bag(r))
""",
    "bake_action_iter": """
o = moving(); g = M.bake_action_iter(o, action=None, bake_options=options(do_rotation=False)); [g.send(x) for x in (None, 1, 3)], g.send(None).name, curves(bag(o))
g = M.bake_action_iter(add("E"), action=None, bake_options=options(do_object=False, do_pose=True)); g.send(None)
""",
    "bake_action_objects": """
o, p = moving("A"), moving("B"); [a.name for a in M.bake_action_objects([(o, None), (p, p.animation_data.action)], frames=(1, 4), bake_options=options())], curves(bag(o)), curves(bag(p))
M.bake_action_objects([(o, None)], frames=(1, 4), bake_options=options(do_object=False))
""",
    "bake_action_objects_iter": """
o, p = moving("A"), moving("B"); S.frame_set(5); g = M.bake_action_objects_iter([(o, None), (p, None)], options(do_scale=False)); g.send(None); g.send(2); S.frame_current, [a.name for a in g.send(None)], S.frame_current, curves(bag(o))
""",
    "AutoKeying": """
A = M.AutoKeying; A._keytype, A._force_autokey, A._use_loc, sorted(A.keying_options(C)), A.autokeying_options(C)
with A.keytype("JITTER"): r = A._keytype
r, A._keytype
with A.options(keytype="EXTREME", use_loc=False, force_autokey=True): r = A._keytype, A._use_loc, A._use_rot, sorted(A.autokeying_options(C))
r, A._keytype, A._use_loc
o = add("A"); A.key_transformation(o, set()); curves(bag(o))
o = add("B"); o.lock_location = (True, False, False); o.rotation_mode = "QUATERNION"; o.lock_rotations_4d = True; o.lock_rotation_w = True; o.lock_scale = (True,) * 3; A.get_4d_rotlock(o), A.key_transformation(o, set()), curves(bag(o))
o = add("D"); A.autokey_transformation(C, o); r = bag(o); S.tool_settings.use_keyframe_insert_auto = True; A.autokey_transformation(C, o); r, curves(bag(o)), sorted(A.autokeying_options(C))
r = rig(); b = r.pose.bones["Two"]; A.key_transformation(b, set()); curves(bag(r))
k = S.keying_sets.new(idname="KS", name="KS"); o = add("F"); k.paths.add(o, "location"); k.use_insertkey_visual = True; [(x.data_path, x.id == o, x.group_method, x.group) for x in k.paths], sorted(A.keying_options_from_keyingset(C, k)), A.active_keyingset(C)
""",
}
