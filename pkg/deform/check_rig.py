# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare MOD_armature.cc with pose bones and deform groups."""
import bpy
import drivers
import items


def evaluate(case, w):
    ob = drivers.add_object("subject", items.make_mesh(case["mesh"]))
    rig = drivers.add_object("Rig", bpy.data.armatures.new("Rig"))
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bones = []
    for spec in case["bones"]:
        bone = rig.data.edit_bones.new(spec["name"])
        bone.head = spec["head"]
        bone.tail = spec["tail"]
        bone.roll = spec.get("roll", 0)
        if spec.get("parent", -1) >= 0:
            bone.parent = bones[spec["parent"]]
        bones.append(bone)
    bpy.ops.object.mode_set(mode="OBJECT")
    for spec in case["bones"]:
        p = rig.pose.bones[spec["name"]]
        p.rotation_mode = "XYZ"
        for field in ("location", "rotation_euler", "scale"):
            if field in spec:
                setattr(p, field, spec[field])
    for name, weights in case["groups"].items():
        group = ob.vertex_groups.new(name=name)
        for i, weight in enumerate(weights):
            if weight:
                group.add([i], weight, "REPLACE")
    modifier = ob.modifiers.new("Rig", "ARMATURE")
    items.set_props(modifier, case["props"], {"Rig": rig})
    evaluated = drivers.evaluated(ob).data
    return {"out": {"mesh": items.mesh(evaluated, w)}, "changed": not drivers.same(ob.data, evaluated)}
