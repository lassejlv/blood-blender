# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare editable bone state and evaluated poses with Blender 5.3.1."""
import bpy
import items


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
    add(a.collections.active_index)
    for col in a.collections_all:
        record(col, 'collection')
        add(col.parent.name if col.parent else "")
    for b in bones:
        record(b, 'bone')
        add(b.parent.name if b.parent else "")
        add(",".join(sorted(c.name for c in b.collections)))
        if edit:
            record(b, 'edit')
            add([b.head, b.tail, b.roll])
        else:
            p = ob.pose.bones[b.name]
            add([b.head_local, b.tail_local, b.matrix_local])
            record(p, 'pose')
            add([p.head, p.tail, p.matrix])
            for constraint in p.constraints:
                record(constraint, 'ik')
                add(constraint.target.name if constraint.target else "")
    return names, numbers


def invoke(id, props):
    group, op = id.split(".")
    getattr(getattr(bpy.ops, group), op)(**props)
    bpy.context.view_layer.update()


def check(case, w):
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
    else:
        invoke(case.get("call", case["feature"].removeprefix("op.")), case.get("props", {}))
    names, numbers = state(ob, table)
    return {"out": {"names": items.text(names), "state": items.values(numbers, w)},
            "changed": before != (names, numbers)}
