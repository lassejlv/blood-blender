# SPDX-License-Identifier: GPL-3.0-or-later
"""Inspect constraint creation and editing independently of scene evaluation."""
import bpy
import drivers
import items


def snapshot(owners, fields, bone):
    names, numbers = [], []

    def add(v):
        if isinstance(v, str):
            names.append(v)
        elif v is None or isinstance(v, bpy.types.ID):
            names.append(v.name if v else "")
        elif isinstance(v, (float, int)):
            numbers.append(float(v))
        else:
            for x in v:
                add(x)

    for o in owners:
        add(len(o.constraints))
        for c in o.constraints:
            add([c.name, c.type, c.enabled, c.influence])
            for attr in fields[c.type]:
                v = getattr(c, attr)
                if attr == "targets":
                    for t in v:
                        add([t.target, t.subtarget, t.weight])
                elif attr == "inverse_matrix":
                    add(v.col)
                else:
                    add(v)
        add([o.location, o.rotation_quaternion, o.scale] if bone else o.matrix_basis)
    return names, numbers


def run(case, w):
    fields = items.read(case["fields"])
    bone = case["bone"]
    other = drivers.add_object("Other", None)
    other.location = 2, -1, .5
    if bone:
        bpy.ops.object.armature_add(enter_editmode=True)
        bpy.ops.armature.bone_primitive_add(name="Target", align="AXES")
        bpy.ops.object.mode_set(mode="POSE")
        bpy.ops.pose.select_all(action="SELECT")
        owners = list(bpy.context.object.pose.bones)
    else:
        owner = drivers.add_object("Owner", None)
        bpy.context.view_layer.objects.active = owner
        owner.select_set(True)
        other.select_set(True)
        owners = [owner, other]
    for spec in case.get("seed", []):
        (bpy.ops.pose if bone else bpy.ops.object).constraint_add(type=spec["type"])
        con = owners[0].constraints[-1]
        for key, value in spec.items():
            if key == "targets":
                for weight in value:
                    con.targets.new().weight = weight
            elif key != "type":
                setattr(con, key, other if key == "target" else value)
    bpy.context.view_layer.update()
    before = snapshot(owners, fields, bone)
    _, group, id = case["feature"].split(".")
    context = {}
    if group == "constraint" and owners[0].constraints:
        context["constraint"] = owners[0].constraints.get(case.get("props", {}).get("constraint", ""), owners[0].constraints[-1])
    if id == "disable_keep_transform":
        with drivers.window_override("PROPERTIES"), bpy.context.temp_override(**context):
            bpy.context.space_data.context = "CONSTRAINT"
            bpy.ops.constraint.disable_keep_transform()
    else:
        with bpy.context.temp_override(**context):
            getattr(getattr(bpy.ops, group), id)(**case.get("props", {}))
    bpy.context.view_layer.update()
    if id == "followpath_path_animate":
        bpy.context.scene.frame_set(bpy.context.scene.frame_current)
    names, numbers = snapshot(owners, fields, bone)
    if id == "followpath_path_animate":
        ad = owners[0].animation_data
        bag = ad.action.layers[0].strips[0].channelbag(ad.action_slot)
        for f in bag.fcurves:
            names.append(f.data_path)
            numbers.extend(f.evaluate(frame) for frame in (1, 3, 11, 31, 35))
    return {"out": {"names": items.text(names), "state": items.values(numbers, w)}, "changed": before != (names, numbers)}
