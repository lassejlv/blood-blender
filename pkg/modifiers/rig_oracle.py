# SPDX-License-Identifier: GPL-3.0-or-later
"""Check rest bones, connected weights and the Armature binding created by Skin."""
import bpy
import drivers
import items


def rig(case, writer):
    mesh = items.make_mesh(case["mesh"])
    obj = drivers.add_object("subject", mesh)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    obj.modifiers.new("Skin", "SKIN")
    bpy.ops.object.skin_armature_create(modifier="Skin")
    md = obj.modifiers["Armature"]
    target = md.object
    arm = target.data
    names = [target.name, arm.name, arm.display_type, bpy.context.object.name]
    names.extend(m.name+":"+m.type for m in obj.modifiers)
    flags = [target.show_in_front, md.use_vertex_groups, md.use_bone_envelopes, md.use_deform_preserve_volume]
    data = []
    for b in arm.bones:
        names.extend([b.name, b.parent.name if b.parent else ""])
        data.extend([*b.head_local, *b.tail_local, b.head_radius, b.tail_radius, int(b.use_connect)])
        for row in b.matrix_local:
            data.extend(row)
    for g in obj.vertex_groups:
        names.append(g.name)
        data.extend(sum(vg.weight for vg in v.groups if vg.group == g.index) for v in mesh.vertices)
    return {"out": {"names": items.text(names), "data": items.values([*flags, *data], writer),
                    "mesh": items.mesh(mesh, writer)}, "changed": bool(arm.bones)}
