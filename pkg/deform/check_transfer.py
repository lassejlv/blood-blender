# SPDX-License-Identifier: GPL-3.0-or-later
"""Data and layout transfer from source/blender/editors/object/object_data_transfer.cc."""
import bpy
import drivers
import items


def fill(ob, spec, values):
    me = ob.data
    if spec["type"] == "GROUP":
        group = ob.vertex_groups.new(name=spec["name"])
        for i, value in enumerate(values):
            if value:
                group.add([i], value, "REPLACE")
    elif spec["type"] == "CUSTOM":
        me.normals_split_custom_set(values)
    else:
        a = me.attributes.new(spec["name"], spec["type"], spec["domain"])
        for elem, value in zip(a.data, values):
            setattr(elem, items.ATTRIBUTE[spec["type"]][0], value)
        if spec["type"] == "FLOAT_COLOR":
            me.color_attributes.active_color = me.color_attributes[spec["name"]]


def armature(source):
    rig = drivers.add_object("Rig", bpy.data.armatures.new("Rig"))
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    bone = rig.data.edit_bones.new("Bone")
    bone.head = (0, 0, 0)
    bone.tail = (0, 1, 0)
    bone.select = bone.select_head = bone.select_tail = True
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.mode_set(mode="POSE")
    rig.select_set(False)
    source.modifiers.new("Pose", "ARMATURE").object = rig


def snapshot(ob, me, w):
    groups = [g.name for g in ob.vertex_groups]
    out = {"mesh": items.mesh(me, w), "groups": items.text(groups)}
    if groups:
        out["weights"] = items.values([next((member.weight for member in v.groups if member.group == k), 0)
                                      for v in me.vertices for k in range(len(groups))], w)
    return out


def run(case, w):
    if case.get("source_last"):
        dst = drivers.add_object("Target", items.make_mesh(case.get("target", case["mesh"])))
    src = drivers.add_object("Source", items.make_mesh(case["mesh"]))
    if not case.get("source_last"):
        dst = drivers.add_object("Target", items.make_mesh(case.get("target", case["mesh"])))
    spec = case["layer"]
    fill(src, spec, spec["src"])
    if "dst" in spec:
        fill(dst, spec, spec["dst"])
    props = dict(case["props"])
    if props.get("layers_select_src", "").startswith("BONE_"):
        armature(src)
    bpy.context.view_layer.objects.active = src
    for ob in (src, dst):
        ob.select_set(True)
    bpy.context.view_layer.update()
    before = snapshot(dst, dst.data, w)
    if case["feature"].startswith("modifier."):
        modifier = dst.modifiers.new("transfer", "DATA_TRANSFER")
        modifier.object = src
        items.set_props(modifier, props)
        evaluated = drivers.evaluated(dst)
        after = snapshot(evaluated, evaluated.data, w)
    else:
        result = getattr(bpy.ops.object, case["feature"].split(".")[-1])(**props)
        if "FINISHED" not in result:
            raise ValueError(result)
        bpy.context.view_layer.update()
        after = snapshot(dst, dst.data, w)
    return {"out": after, "changed": before != after}
