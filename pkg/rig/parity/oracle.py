# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare editable bone state and evaluated poses with Blender 5.3.1."""
import bpy
import items
import drivers
from types import SimpleNamespace
from bl_operators import bone_selection_sets

clipboard = SimpleNamespace(clipboard="")


def state(ob, table):
    a = ob.data
    edit = ob.mode == 'EDIT'
    bones = a.edit_bones if edit else a.bones
    names = [ob.mode, bones.active.name if bones.active else ""]
    numbers = []

    def add(value):
        if isinstance(value, str):
            names.append(value)
        elif isinstance(value, (bool, int, float)):
            numbers.append(float(value))
        else:
            for x in value:
                add(x)

    def record(o, group):
        for k in table[group].split():
            add(getattr(o, k))

    record(a, 'armature')
    add(ob.active_selection_set)
    for group in ob.selection_sets:
        add([group.name, group.is_selected, ",".join(b.name for b in group.bone_ids)])
    if clipboard.clipboard:
        add(clipboard.clipboard)
    add(a.collections.active_index)
    for col in a.collections_all:
        record(col, 'collection')
        add(col.parent.name if col.parent else "")
    for b in bones:
        record(b, 'bone')
        add(b.color.palette)
        add(b.parent.name if b.parent else "")
        add(",".join(sorted(c.name for c in b.collections)))
        if edit:
            record(b, 'edit')
            add([b.head, b.tail, b.roll])
        else:
            p = ob.pose.bones[b.name]
            add([b.head_local, b.tail_local, b.matrix_local])
            record(p, 'pose')
            add(p.color.palette)
            add([p.head, p.tail, p.matrix])
            for constraint in p.constraints:
                record(constraint, 'ik')
                add(constraint.target.name if constraint.target else "")
    return names, numbers


def invoke(id, props):
    if id == "palette":
        ob = bpy.context.object
        bone = ob.data.edit_bones.active if ob.mode == 'EDIT' else bpy.context.active_pose_bone
        bone.color.palette = "THEME05"
        return
    if id == "keying":
        keyset = bpy.context.scene.keying_sets.new(idname="Group", name="Group")
        keyset.paths.add(bpy.context.object, 'pose.bones["Target"].location')
        bpy.context.scene.keying_sets.active = keyset
        return
    if id in ("pose.selection_set_copy", "pose.selection_set_paste"):
        ctx = SimpleNamespace(object=bpy.context.object, window_manager=clipboard)
        op = getattr(bone_selection_sets, "POSE_OT_" + id.split(".")[1])
        op.execute(SimpleNamespace(report=lambda *_: None), ctx)
        return
    if id == "channels":
        b = bpy.context.object.pose.bones[props["name"]]
        for attr, value in props.items():
            if attr != "name":
                setattr(b, attr, value)
        bpy.context.view_layer.update()
        return
    if id == "collection":
        for name, value in props.items():
            setattr(bpy.context.object.data.collections.active, name, value)
        return
    if id == "rig.select_bone":
        ob = bpy.context.object
        edit = ob.mode == "EDIT"
        if not props.get("extend"):
            (bpy.ops.armature if edit else bpy.ops.pose).select_all(action="DESELECT")
        bones = ob.data.edit_bones if edit else ob.data.bones
        b = bones[props["name"]]
        bones.active = b
        if edit:
            b.select = b.select_head = b.select_tail = True
            if b.use_connect:
                b.parent.select_tail = True
            for other in bones:
                if other.use_connect:
                    other.select_head = other.parent.select_tail
                other.select = other.select_head and other.select_tail
        else:
            ob.pose.bones[b.name].select = True
        return
    group, op = id.split(".")
    getattr(getattr(bpy.ops, group), op)(**props)
    bpy.context.view_layer.update()


def check(case, w):
    clipboard.clipboard = ""
    table = items.read(case["fields"])
    bpy.context.scene.cursor.location = (0, 0, 0)
    bpy.ops.object.armature_add(enter_editmode=True)
    ob = bpy.context.object
    bpy.context.scene.cursor.location = (.75, 1.25, .5)
    for id, props in case.get("before", []):
        invoke(id, props)
    before = state(ob, table)
    if case["feature"] == "object.ARMATURE":
        bpy.ops.object.mode_set(mode="OBJECT")
        invoke("object.armature_add", case.get("props", {}))
        ob = bpy.context.object
    elif "view" in case:
        with drivers.window_override():
            region = bpy.context.space_data.region_3d
            assert max(abs(a - b) for a, b in zip(region.view_rotation, case["view"])) < 1e-6
            invoke(case["feature"].removeprefix("op."), case.get("props", {}))
    else:
        invoke(case.get("call", case["feature"].removeprefix("op.")), case.get("props", {}))
    for id, props in case.get("after", []):
        invoke(id, props)
    names, numbers = state(ob, table)
    if case["feature"] == "op.armature.separate":
        for other in bpy.context.scene.objects:
            if other != ob and other.type == 'ARMATURE':
                more, values = state(other, table)
                names.extend(more)
                numbers.extend(values)
    return {"out": {"names": items.text(names), "state": items.values(numbers, w)},
            "changed": before != (names, numbers)}
