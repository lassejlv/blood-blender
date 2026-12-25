# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate the rig operator sweeps for tools/parity/parity."""
import json
import random
import subprocess
from pathlib import Path

checks = []


def case(feature, *, before=None, call=None, props=None, sweep=(), alternatives=None):
    shared = {"fields": "./parity/fields.json"}
    if before:
        shared["before"] = before
    if props:
        shared["props"] = props
    if call:
        shared["call"] = call
    checks.append({"name": feature.replace(".", "_"), "feature": feature, "driver": "./parity/oracle.py:check",
                   "tolerance": {"abs": 5e-6, "rel": 2e-6}, "case": shared, "sweep": sweep,
                   "cases": alternatives or [{}]})


extra = ["armature.bone_primitive_add", {"name": "Target", "length": .75, "align": "AXES"}]
pose = ["object.mode_set", {"mode": "POSE"}]
leave = ["object.mode_set", {"mode": "OBJECT"}]
selected = [extra, pose, ["pose.select_all", {"action": "SELECT"}]]
case("object.ARMATURE", props={"radius": 1.5})
case("mode.EDIT_ARMATURE", before=[leave], call="object.mode_set", props={"mode": "EDIT"})
case("mode.POSE", call="object.mode_set", props={"mode": "POSE"})
case("op.object.posemode_toggle", before=[leave])
actions = [{"props": {"action": action}} for action in ("SELECT", "DESELECT", "INVERT", "TOGGLE")]
case("op.armature.select_all", before=[extra], alternatives=actions)
case("op.pose.select_all", before=[extra, pose], alternatives=actions)
case("op.armature.bone_primitive_add", sweep=["space", "align"], props={"name": "Bone", "length": 1.375, "use_deform": False})
case("op.armature.click_extrude")
case("op.armature.extrude", alternatives=[{}, {"props": {"forked": True}}])
case("op.pose.ik_add", before=selected, alternatives=[{}, {"props": {"with_targets": False}}])
case("op.pose.ik_clear", before=selected + [["pose.ik_add", {}]])


def pick(name="Bone", extend=False):
    return ["rig.select_bone", {"name": name, "extend": extend}]


chain = [["armature.click_extrude", {}]]
chain_all = chain + [["armature.select_all", {"action": "SELECT"}]]
single = [extra, pick()]
both = single + [pick("Target", True)]
for op in ("subdivide", "duplicate", "roll_clear", "switch_direction", "align"):
    options = {"subdivide": {"number_cuts": 3}, "roll_clear": {"roll": .52}, "duplicate": {"do_flip_names": True}}
    case("op.armature." + op, before=chain_all, props=options.get(op))
for op in ("delete", "split", "select_linked", "select_less"):
    case("op.armature." + op, before=chain + [pick()])
case("op.armature.dissolve", before=chain_all)
case("op.armature.select_more", before=chain)
case("op.armature.fill")
case("op.armature.parent_set", before=both, sweep=["type"])
case("op.armature.parent_clear", before=chain + [pick("Bone.001")], sweep=["type"])
case("op.pose.select_parent", before=chain + [pose, pick("Bone.001")])
case("op.pose.select_constraint_target", before=selected + [["pose.ik_add", {}], pick()])
case("op.pose.select_linked", before=chain + [pose, pick()])
for group, enter in (("armature", []), ("pose", [pose])):
    case("op." + group + ".select_hierarchy", alternatives=[
        {"before": chain + enter + [pick(name)], "props": {"direction": direction, "extend": extend}}
        for direction, name in (("PARENT", "Bone.001"), ("CHILD", "Bone")) for extend in (True, False)])
    case("op." + group + ".hide", before=[extra] + enter + [pick()],
         alternatives=[{"props": {"unselected": x}} for x in (True, False)])
    case("op." + group + ".reveal", before=[extra] + enter + [pick(), [group + ".hide", {}]],
         alternatives=[{"props": {"select": x}} for x in (True, False)])
add_col = ["armature.collection_add", {}]
case("op.armature.collection_add")
case("op.armature.collection_remove", before=[add_col])
case("op.armature.collection_move", before=[add_col], props={"direction": "UP"})
case("op.armature.collection_assign", before=single + [add_col])
case("op.armature.collection_unassign", before=single)
case("op.armature.collection_unassign_named", before=single, props={"name": "Bones", "bone_name": "Bone"})
case("op.armature.collection_create_and_assign", before=both, props={"name": "Guides"})
case("op.armature.collection_select", before=[extra])
case("op.armature.collection_deselect", before=both)
case("op.armature.collection_show_all", before=[["collection", {"is_visible": False}]])
case("op.armature.collection_unsolo_all", before=[["collection", {"is_solo": True}]])
case("op.armature.collection_remove_unused", before=[add_col])
for op in ("assign_to_collection", "move_to_collection"):
    case("op.armature." + op, before=single, props={"new_collection_name": "Helpers"})
side = ["armature.bone_primitive_add", {"name": "Hand.L"}]
other = ["armature.bone_primitive_add", {"name": "Hand.R"}]
for group, enter, axis in (("armature", [], "type"), ("pose", [pose], "axis")):
    case("op." + group + ".flip_names", before=[side] + enter + [pick("Hand.L")])
    case("op." + group + ".autoside_names", before=[extra] + enter + [pick("Target")], sweep=[axis])
    case("op." + group + ".select_mirror", before=[side, other] + enter + [pick("Hand.L")],
         alternatives=[{}, {"props": {"extend": True, "only_active": True}}])
case("op.armature.symmetrize", before=[side, pick("Hand.L")], sweep=["direction"])
view_query = ("import bpy,json; v=next(a for a in bpy.context.screen.areas if a.type=='VIEW_3D').spaces.active.region_3d;"
              "print('VIEW:',json.dumps(list(v.view_rotation)))")
startup = subprocess.check_output([Path.home() / "blender/blender", "-b", "--factory-startup", "--python-expr", view_query], text=True)
rotation = json.loads(startup.split("VIEW: ", 1)[1].splitlines()[0])
case("op.armature.calculate_roll", before=chain_all, alternatives=[
    {"props": {"type": roll}} for roll in ("POS_X", "POS_Z", "GLOBAL_POS_X", "GLOBAL_POS_Y", "GLOBAL_POS_Z",
                                           "NEG_X", "NEG_Z", "GLOBAL_NEG_X", "GLOBAL_NEG_Y", "GLOBAL_NEG_Z",
                                           "ACTIVE", "CURSOR")] + [{"view": rotation, "props": {"type": "VIEW"}}])
edited = ["channels", {"name": "Bone", "location": [.25, .1, -.6], "scale": [1.2, .9, 1.4],
                       "rotation_quaternion": [.8, 0, .6, 0], "bbone_curveinx": .16, "bbone_rollin": -.125, "bbone_easeout": .34}]
turned = [pose, pick(), edited]
for op in ("loc_clear", "rot_clear", "scale_clear", "transforms_clear", "quaternions_flip", "user_transforms_clear"):
    case("op.pose." + op, before=turned)
case("op.pose.rotation_mode_set", before=turned, sweep=["type"])
case("op.pose.visual_transform_apply", before=selected + [["pose.ik_add", {}]])
clear = ["pose.transforms_clear", {}]
case("op.pose.copy", before=turned, alternatives=[{"after": [clear, ["pose.paste", {"factor": .5}]]}])
case("op.pose.paste", before=turned + [["pose.copy", {}], clear], alternatives=[
    {}, {"props": {"factor": .5, "selected_mask": True}}, {"props": {"flipped": True}}])
new = ["pose.selection_set_add", {}]
assign = ["pose.selection_set_add_and_assign", {}]
groups = selected + [assign]
for name, before in {
    "add": groups,
    "add_and_assign": selected,
    "remove": groups + [new],
    "delete_all": groups,
    "assign": selected + [new],
    "unassign": groups + [pick()],
    "remove_bones": groups + [assign, pick()],
    "select": groups + [["pose.select_all", {"action": "DESELECT"}]],
    "deselect": groups,
    "move": groups + [new],
    "copy": groups,
    "paste": groups + [["pose.selection_set_copy", {}]],
}.items():
    case("op.pose.selection_set_" + name, before=before)
case("op.armature.copy_bone_color_to_selected", alternatives=[
    {"props": {"bone_type": mode}, "before": start + [["palette", {}]]} for mode, start in [("EDIT", both), ("POSE", selected)]])
case("op.armature.duplicate_rename", before=both, props={"search": "Bone", "replace": "Foot"})
case("op.armature.separate", before=single)
case("op.armature.select_similar", alternatives=[
    {"props": {"type": mode}, "before": chain + [extra, leave, ["object.mode_set", {"mode": "EDIT"}], pick()]}
    for mode in ("CHILDREN", "CHILDREN_IMMEDIATE", "SIBLINGS", "LENGTH", "DIRECTION", "PREFIX", "SUFFIX",
                 "BONE_COLLECTION", "COLOR", "SHAPE")])
case("op.pose.select_grouped", alternatives=[
    {"props": {"type": mode}, "before": chain + [extra, pose, pick("Bone.001" if mode == "PARENT" else "Bone")] +
     ([["keying", {}]] if mode == "KEYINGSET" else [])}
    for mode in ("COLLECTION", "COLOR", "KEYINGSET", "CHILDREN", "CHILDREN_IMMEDIATE", "PARENT", "SIBLINGS")])
def stack(op, bone, seed=None, props=None, options=None):
    common = {"fields": "./parity/constraints.json", "stack": True, "bone": bone}
    if seed:
        common["seed"] = seed
    if props:
        common["props"] = props
    checks.append({"name": op + (" bones" if bone else " objects"), "feature": "op." + op,
                   "driver": "./parity/stack.py:run", "tolerance": {"abs": 5e-6, "rel": 2e-6},
                   "case": common, "cases": options or [{}]})


types = json.loads(Path(__file__).with_name("constraints.json").read_text())
for bone in (False, True):
    prefix = "pose." if bone else "object."
    options = [{"props": {"type": t}} for t in types if bone or t not in ("IK", "SPLINE_IK")]
    for op in ("constraint_add", "constraint_add_with_targets"):
        stack(prefix + op, bone, options=options)
    seeds = [{"type": t} for t in ("LIMIT_ROTATION", "COPY_SCALE", "COPY_LOCATION")]
    stack(prefix + "constraints_clear", bone, seeds)
    stack(prefix + "constraints_copy", bone, seeds)
    owner = {"owner": "BONE" if bone else "OBJECT"}
    for op in ("move_up", "move_down", "move_to_index", "delete", "copy", "copy_to_selected"):
        props = dict(owner, constraint="Copy Scale")
        if op == "move_to_index":
            props["index"] = 2
        stack("constraint." + op, bone, seeds, props)
    for op, t, name, values in (
        ("apply", "COPY_LOCATION", "Copy Location", {"target": "Other", "influence": .5}),
        ("limitdistance_reset", "LIMIT_DISTANCE", "Limit Distance", {"distance": 3.25}),
        ("stretchto_reset", "STRETCH_TO", "Stretch To", {"rest_length": 2.25}),
        ("childof_set_inverse", "CHILD_OF", "Child Of", {"target": "Other", "set_inverse_pending": False}),
        ("childof_clear_inverse", "CHILD_OF", "Child Of", {"target": "Other"}),
    ):
        stack("constraint." + op, bone, [dict(type=t, **values)], dict(owner, constraint=name))
for op in ("add_target", "remove_target", "normalize_target_weights"):
    stack("constraint." + op, False, [{"type": "ARMATURE", "targets": [.2, .3]}])
stack("constraint.disable_keep_transform", False, [{"type": "COPY_LOCATION", "target": "Other", "influence": .5}])
stack("constraint.followpath_path_animate", False, [{"type": "FOLLOW_PATH"}],
      {"constraint": "Follow Path", "owner": "OBJECT", "frame_start": 3, "length": 28})
def motion(id, sweep=(), props=None):
    checks.append({"name": id, "feature": "op." + id, "driver": "./parity/animation.py:run",
                   "tolerance": {"abs": 5e-6, "rel": 2e-6}, "case": {"motion": True, "props": props or {}},
                   "sweep": sweep, "cases": [{}]})


for op in ("blend_to_neighbor", "breakdown", "push", "relax", "blend_with_rest"):
    motion("pose." + op, ["channels", "axis_lock"], {"factor": .3, "prev_frame": 2, "next_frame": 8})
motion("pose.propagate", ["mode"], {"end_frame": 11})
for owner in ("pose", "object"):
    motion(owner + ".paths_calculate", ["display_type", "range"] + (["bake_location"] if owner == "pose" else []))
    motion(owner + ".paths_update")
    motion(owner + ".paths_clear")
motion("object.paths_update_visible")
motion("pose.paths_range_update")
case("op.pose.armature_apply", before=turned)
for kind, sweep, props in [
    ("IK", ["reference_axis", "ik_type", "limit_mode"], {"chain_count": 2, "distance": .35}),
    ("SPLINE_IK", ["xz_scale_mode", "y_scale_mode"], {"chain_count": 2}),
]:
    checks.append({"name": kind, "feature": "constraint." + kind, "driver": "./parity/chains.py:run",
                   "tolerance": {"abs": 5e-6, "rel": 2e-6}, "sweep": sweep, "cases": [{}],
                   "case": {"props": props, "location": [-.4, .2, 1.2] if kind == "IK" else [.2, -.1, .05],
                            "points": [[0, 0, 0], [.3, .2, 1], [.8, .5, 1.6], [.9, 0, 2.2]]}})
for op in ("create_pose_asset", "apply_pose_asset", "blend_pose_asset", "pose_asset_select_bones", "restore_previous_action",
           "copy_as_asset", "paste_asset"):
    props = {}
    if op == "create_pose_asset":
        props["pose_name"] = "Lift"
    if op in ("apply_pose_asset", "blend_pose_asset"):
        props.update(asset_library_type="LOCAL", asset_library_identifier="", relative_asset_identifier="Action/Lift",
                     blend_factor=.375 if op == "blend_pose_asset" else 1.0)
    checks.append({"name": op, "feature": "op.poselib." + op, "driver": "./parity/assets.py:check",
                   "tolerance": {"abs": 5e-6, "rel": 2e-6},
                   "case": {"props": props}, "cases": [{}, {"props": {"flipped": True}}] if "pose_asset" in op and "blend" in op else [{}]})
def target(kind, cases, sweep=()):
    checks.append({"name": kind, "feature": "constraint." + kind, "driver": "./parity/targets.py:run",
                   "tolerance": {"abs": 5e-6, "rel": 2e-6}, "case": {"target_data": True},
                   "sweep": sweep, "cases": cases})


target("ARMATURE", [{"props": {"use_deform_preserve_volume": dq, "use_current_location": current}}
                    for dq in (False, True) for current in (False, True)])
target("ACTION", [{"props": {"frame_start": 1, "frame_end": 13, "min": 0, "max": 1.7 if channel != "ROTATION" else 20,
                             "transform_channel": channel + "_" + axis}} for channel in ("LOCATION", "SCALE", "ROTATION") for axis in "XYZ"],
       ["mix_mode"])
shrink = []
for i, axis in enumerate("XYZ"):
    for sign in (1, -1):
        pos = [.1, .2, .3]
        pos[i] = sign * -2
        shrink.append({"position": pos, "props": {"shrinkwrap_type": "PROJECT", "project_axis": ("POS_" if sign == 1 else "NEG_") + axis,
                      "project_axis_space": ("WORLD", "POSE", "LOCAL_WITH_PARENT", "LOCAL", "CUSTOM", "WORLD")[len(shrink)],
                      "distance": .2, "cull_face": ("OFF", "FRONT", "BACK")[i]}})
for i, axis in enumerate(("TRACK_X", "TRACK_Y", "TRACK_Z", "TRACK_NEGATIVE_X", "TRACK_NEGATIVE_Y", "TRACK_NEGATIVE_Z")):
    shrink.append({"position": [.2, .3, 1.75], "props": {"shrinkwrap_type": ("NEAREST_SURFACE", "NEAREST_VERTEX", "TARGET_PROJECT")[i % 3],
                   "use_track_normal": True, "distance": .125, "track_axis": axis,
                   "wrap_mode": ("ON_SURFACE", "INSIDE", "OUTSIDE", "OUTSIDE_SURFACE", "ABOVE_SURFACE", "ON_SURFACE")[i]}})
target("SHRINKWRAP", shrink)

sizes = {"FLOAT": 1, "INT": 1, "BOOLEAN": 1, "FLOAT_COLOR": 4, "FLOAT_VECTOR": 3, "QUATERNION": 4, "FLOAT4X4": 16}
counts = {"MESH": {"POINT": 8, "EDGE": 12, "FACE": 6, "CORNER": 24}, "CURVES": {"POINT": 5, "CURVE": 2}, "POINTS": {"POINT": 3}}


def sampled(shape, kind, on, domain, data_type, index, **props):
    rng = random.Random(shape + kind + on)
    found = {"shape": shape, "props": {"attribute_name": "extra" if kind else "position", "domain": domain,
                                       "data_type": data_type, "sample_index": index, **props}}
    if shape != "MESH":
        found["positions"] = [round(rng.uniform(-2, 2), 3) for _ in range(3 * counts[shape]["POINT"])]
    if kind:
        found |= {"type": kind, "on": on}
        n = counts[shape][on]
        if kind == "FLOAT4X4":
            found["values"] = []
            for _ in range(n):
                x, y, z = (round(rng.uniform(.5, 1.5), 3) for _ in range(3))
                s = round(rng.uniform(-.4, .4), 3)
                found["values"] += [x, s, 0, 0, -s, y, s, 0, 0, -s, z, 0, *(round(rng.uniform(-2, 2), 3) for _ in range(3)), 1]
        elif kind in ("INT", "BOOLEAN"):
            found["values"] = [rng.randint(0, 1 if kind == "BOOLEAN" else 4) for _ in range(n)]
        else:
            found["values"] = [round(rng.uniform(.1, 1), 3) for _ in range(n * sizes[kind])]
    return found


attribute = [sampled("MESH", "", "", domain, "VECTOR", index) for domain, index in
             (("POINT", 3), ("POINT", 99), ("POINT", -4), ("EDGE", 5), ("FACE", 2), ("FACE_CORNER", 17), ("CURVE", 0))]
attribute += [sampled("MESH", kind, on, domain, "VECTOR", 4) for kind, on, domain in
              (("FLOAT", "POINT", "POINT"), ("INT", "FACE", "FACE"), ("BOOLEAN", "EDGE", "EDGE"), ("FLOAT_COLOR", "CORNER", "POINT"),
               ("FLOAT_VECTOR", "FACE", "POINT"), ("FLOAT_VECTOR", "CORNER", "EDGE"), ("FLOAT_VECTOR", "EDGE", "FACE_CORNER"),
               ("QUATERNION", "POINT", "POINT"), ("FLOAT4X4", "POINT", "POINT"))]
attribute += [sampled("MESH", kind, "POINT", "POINT", "QUATERNION", 2) for kind in ("QUATERNION", "FLOAT4X4", "FLOAT_VECTOR", "FLOAT", "INT")]
attribute += [sampled("MESH", kind, "POINT", "POINT", "FLOAT4X4", 6) for kind in ("FLOAT4X4", "QUATERNION", "FLOAT_VECTOR")]
attribute += [sampled("MESH", "FLOAT4X4", "POINT", "POINT", data_type, 1, mix_mode=mix, apply_target_transform=mix != "REPLACE")
              for data_type in ("VECTOR", "QUATERNION", "FLOAT4X4")
              for mix in ("REPLACE", "BEFORE_FULL", "BEFORE_SPLIT", "AFTER_FULL", "AFTER_SPLIT")]
attribute += [sampled("MESH", "FLOAT4X4", "POINT", "POINT", "FLOAT4X4", 5, **{"mix_" + off: False}) for off in ("loc", "rot", "scl")]
attribute += [sampled("CURVES", "", "", "POINT", "VECTOR", 4), sampled("CURVES", "", "", "CURVE", "VECTOR", 1),
              sampled("CURVES", "FLOAT_VECTOR", "CURVE", "POINT", "VECTOR", 3), sampled("CURVES", "QUATERNION", "POINT", "POINT", "QUATERNION", 1),
              sampled("POINTS", "", "", "POINT", "VECTOR", 1), sampled("POINTS", "FLOAT4X4", "POINT", "POINT", "FLOAT4X4", 2),
              sampled("POINTS", "", "", "INSTANCE", "VECTOR", 0)]
target("GEOMETRY_ATTRIBUTE", attribute)

solved = json.loads(Path(__file__).with_name("solved.json").read_text())


def tracked(feature, cases, **tolerance):
    checks.append({"name": feature.split(".")[-1], "feature": feature, "driver": "./parity/tracking.py:run",
                   "tolerance": {"abs": 5e-6, "rel": 2e-6} | tolerance, "case": {"clip": solved, "props": {}}, "cases": cases})


moments = [{"frame": 5}, {"frame": 7, "subframe": .5}, {"frame": 2}, {"frame": 40}]
tracked("constraint.CAMERA_SOLVER", [moment | {"own": own} for moment in moments for own in (False, True)] + [{"frame": 9, "bone": True}])
follow = [moment | {"props": {"track": track, "object": ob, "use_3d_position": True}, "solved_camera": ob == ""}
          for moment in moments for track, ob in (("T00", ""), ("T02", "thing"))]
follow += [moment | {"props": {"track": track, "object": ob}} for moment in moments for track, ob in (("T01", ""), ("T02", ""), ("T00", "thing"))]
for i, method in enumerate(("STRETCH", "FIT", "CROP")):
    for render in ([1920, 1080, 1, 1], [800, 1000, 1, 1.5], [1000, 300, 1.25, 1]):
        follow.append({"frame": 8, "render": render, "display_aspect": [1.25, 1] if i % 2 else [1, 2], "own": i == 1,
                       "view": {"type": "ORTHO" if i == 2 else "PERSP", "lens": 35, "ortho_scale": 4.5, "sensor_width": 30, "shift_x": .1, "shift_y": -.15},
                       "props": {"track": "T00", "frame_method": method}})
lenses = [{"distortion_model": "POLYNOMIAL", "k1": -.12, "k2": .03, "k3": .01}, {"distortion_model": "DIVISION", "division_k1": .15, "division_k2": -.04},
          {"distortion_model": "NUKE", "nuke_k1": .1, "nuke_k2": -.03, "nuke_p1": .05, "nuke_p2": -.02},
          {"distortion_model": "BROWN", "brown_k1": .1, "brown_k2": -.05, "brown_k3": .02, "brown_k4": .01, "brown_p1": .01, "brown_p2": -.02}]
follow += [{"frame": 6, "lens": lens | {"principal_point": [.1, -.05], "pixel_aspect": 1.25}, "props": {"track": "T01", "use_undistorted_position": True}}
           for lens in lenses]
follow += [{"frame": 6, "wall": True, "props": {"track": "T00"}}, {"frame": 6, "bone": True, "props": {"track": "T01"}},
           {"frame": 6, "bone": True, "props": {"track": "T01", "object": "thing", "use_3d_position": True}}, {"frame": 6, "props": {"track": "T00", "influence": .4}}]
tracked("constraint.FOLLOW_TRACK", follow)
tracked("constraint.OBJECT_SOLVER", [moment | {"own": own, "props": {"object": "thing"}} for moment in moments for own in (False, True)]
        + [{"frame": 9, "bone": True, "props": {"object": "thing"}}, {"frame": 9, "solved_camera": True, "props": {"object": "thing"}}])
for op in ("set", "clear"):
    tracked("op.constraint.objectsolver_%s_inverse" % op, [{"frame": 7, "bone": bone, "own": own, "props": {"object": "thing"}}
                                                           for bone in (False, True) for own in (False, True)])

def recorded(feature, cases):
    checks.append({"name": feature.split(".")[-1], "feature": feature, "driver": "./parity/window.py:run",
                   "tolerance": {"abs": 5e-6, "rel": 2e-6}, "case": {"fields": "./parity/fields.json"},
                   "cases": [{"record": "%s %d" % (feature, i), "before": before, "props": props}
                             for i, (before, props) in enumerate(cases)]})


every = ["armature.select_all", {"action": "SELECT"}]
none = ["armature.select_all", {"action": "DESELECT"}]
chained = [extra, pick(), ["armature.click_extrude", {}]]
forked = chained + [pick("Target"), pick("Bone", True), ["armature.parent_set", {"type": "CONNECTED"}]]
recorded("op.armature.select_linked_pick", [
    (chained + [none], {"name": "Bone.001"}), (chained + [every], {"name": "Bone", "deselect": True}), (chained + [none], {"name": "Target"}),
    (forked + [none], {"name": "Bone.001"}), (forked + [none], {"name": "Bone.001", "all_forks": True}),
    (forked + [every], {"name": "Target", "all_forks": True, "deselect": True})])
recorded("op.pose.select_linked_pick", [
    (chained + [pose, pick("Target")], {"name": "Bone.001"}), (chained + [every, pose, ["pose.select_all", {"action": "SELECT"}]], {"name": "Bone", "extend": True}),
    (forked + [pose, pick("Target")], {"name": "Bone.001"})])
split = [every, ["armature.subdivide", {"number_cuts": 2}]]
recorded("op.armature.shortest_path_pick", [
    (split + [pick("Bone")], {"name": "Bone.002"}), (split + [pick("Bone.002")], {"name": "Bone"}),
    (forked + [pick("Target")], {"name": "Bone.001"})])
lift = [["channels", {"name": "Bone", "location": [.25, -.5, .75], "scale": [1.1, 1.25, .8], "bbone_rollin": .34}],
        ["channels", {"name": "Target", "location": [.1, .2, .3]}]]
moved = [["channels", {"name": "Bone", "location": [-.4, .6, .15], "rotation_quaternion": [.8, 0, .6, 0]}],
         ["channels", {"name": "Target", "location": [.7, -.2, .4], "bbone_curveinx": -.125}]]
create = [["poselib.create_pose_asset", {"pose_name": "Lift"}]]
two = [pick(), pick("Target", True)]
recorded("op.poselib.asset_modify", [
    ([extra, pose] + lift + made + create + moved + selected_now, {"asset": "Lift", "mode": mode})
    for mode in ("ADJUST", "REPLACE", "ADD", "REMOVE")
    for made, selected_now in (([pick()], two), (two, [pick("Target")]))])
recorded("op.poselib.asset_delete", [([extra, pose] + lift + two + create, {"asset": "Lift"})])

bend = {"type": "BEZIER", "points": [[-2, -1, 0, -1, 0, .2, 0, 1, .5, .3, 1], [.5, .2, 1, 1, 0, 1.4, 1.4, -.2, 1.6, -.4, 1.5], [1.8, 1, 2, 2.2, 1.5, 1.8, 2.6, 2, 1.6, .8, .7]]}
nurbs = {"type": "NURBS", "points": [[-1, 0, 0, 1, .2, 1], [0, 1.5, .5, 2, 0, 1.2], [1, -1, 1, 1, .5, .8], [2, .5, 1.5, .5, -.3, 1], [3, 0, 2, 1, 0, 1.4]]}
line = {"type": "POLY", "points": [[-1, 0, 0, 1, .2, 1], [0, 1.5, .5, 1, 0, 1.2], [1.5, 1, 1.4, 1, .5, .8]]}
timed = {"use_path": True, "path_duration": 80, "eval_time": 33.5}
bent = [bend | {"props": timed}, bend | {"props": timed | {"twist_mode": "TANGENT"}, "spline": {"resolution_u": 5, "tilt_interpolation": "CARDINAL", "radius_interpolation": "EASE"}},
        bend | {"props": timed | {"twist_mode": "Z_UP", "eval_time": 95, "use_path_clamp": True}}, bend | {"props": timed | {"eval_time": -10}, "spline": {"use_cyclic_u": True}},
        bend | {"dimensions": "2D", "props": timed}, nurbs | {"props": timed}, nurbs | {"props": timed | {"twist_smooth": 3}, "spline": {"use_endpoint_u": True, "order_u": 3}},
        nurbs | {"props": timed, "spline": {"use_cyclic_u": True}}, line | {"props": timed}]


def along(kind, props):
    checks.append({"name": kind + " curves", "feature": "constraint." + kind, "driver": "./parity/paths.py:constraint",
                   "tolerance": {"abs": 5e-6, "rel": 2e-6}, "case": {}, "cases": [{"curve": cu, "props": p} for cu in bent for p in props]})


along("FOLLOW_PATH", [{}, {"use_curve_follow": True, "use_curve_radius": True, "forward_axis": "TRACK_NEGATIVE_X", "up_axis": "UP_Y"},
                      {"use_fixed_location": True, "offset_factor": .6, "use_curve_follow": True},
                      *({"use_curve_follow": True, "offset": 7, "forward_axis": forward, "up_axis": up} for forward, up in
                        (("FORWARD_X", "UP_Z"), ("FORWARD_Z", "UP_X"), ("TRACK_NEGATIVE_Y", "UP_X"), ("TRACK_NEGATIVE_Z", "UP_Y")))])
along("CLAMP_TO", [{}, *({"main_axis": "CLAMPTO_" + axis, "use_cyclic": axis == "X"} for axis in "XYZ")])
along("SPLINE_IK", [{"chain_count": 2}, {"chain_count": 2, "y_scale_mode": "BONE_ORIGINAL", "xz_scale_mode": "VOLUME_PRESERVE"}])
make_parent = [{"props": {"type": kind, "keep_transform": keep}} for kind in ("ARMATURE", "ARMATURE_NAME", "ARMATURE_AUTO", "ARMATURE_ENVELOPE", "BONE", "BONE_RELATIVE", "LATTICE")
               for keep in (False, True)]
make_parent += [{"curve": cu, "props": {"type": kind}} for kind in ("CURVE", "FOLLOW", "PATH_CONST", "OBJECT") for cu in (bent[0], bent[3], bent[5], bend | {"props": {"path_duration": 60}})]
checks.append({"name": "object.parent_set", "feature": "op.object.parent_set", "driver": "./parity/paths.py:parent",
               "tolerance": {"abs": 5e-6, "rel": 2e-6}, "case": {}, "cases": make_parent})
rows = ",\n".join("    " + json.dumps(check) for check in checks)
Path(__file__).parents[1].joinpath("parity.json").write_text(
    '{\n  "port": {"entry": "rig.parity.main"},\n  "checks": [\n' + rows + "\n  ]\n}\n")
