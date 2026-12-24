# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender 5.3.1: editors/object/object_vgroup.cc and modifiers/intern/MOD_weightvg*.cc."""
import bmesh
import bpy
import drivers
import items


def snapshot(ob, w, prefix=""):
    me = ob.data
    return {prefix + key: value for key, value in {
        "groups": items.text([g.name for g in ob.vertex_groups]),
        "active": items.values([ob.vertex_groups.active_index], w),
        "locked": items.values([g.lock_weight for g in ob.vertex_groups], w),
        "counts": items.values([len(v.groups) for v in me.vertices], w),
        "weights": items.values([(g.group, g.weight) for v in me.vertices for g in v.groups], w, 2),
        "selection": items.values([x.select for domain in (me.vertices, me.edges, me.polygons) for x in domain], w),
        "mesh": items.mesh(me, w, ["UVMap"]),
    }.items()}


def setup(case):
    spec = items.read(case["mesh"])
    ob = drivers.add_object("Weighted", items.make_mesh(spec))
    ob.location = spec["location"]
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    for name, weights, locked in spec["groups"]:
        g = ob.vertex_groups.new(name=name)
        for i, weight in enumerate(weights):
            if weight >= 0:
                g.add([i], weight, "REPLACE")
        g.lock_weight = locked
    ob.vertex_groups.active_index = case.get("active", spec["active"])
    for v in ob.data.vertices:
        v.select = v.index in spec["selected"]
    for e in ob.data.edges:
        e.select = all(i in spec["selected"] for i in e.vertices)
    for f in ob.data.polygons:
        f.select = all(i in spec["selected"] for i in f.vertices)
    return ob, spec


def operator(case, w):
    ob, spec = setup(case)
    name = case["feature"].split(".")[-1]
    if case.get("bones"):
        rig = drivers.add_object("Rig", bpy.data.armatures.new("Rig"))
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        parent = None
        for i, bone_name in enumerate(case["bones"]):
            bone = rig.data.edit_bones.new(bone_name)
            bone.head, bone.tail = (0, i, 0), (0, i + 1, 0)
            bone.parent = parent
            parent = bone
        bpy.ops.object.mode_set(mode="OBJECT")
        bpy.context.view_layer.objects.active = ob
        ob.modifiers.new("Rig", "ARMATURE").object = rig
    copy = name == "vertex_group_copy_to_selected"
    if copy:
        dest = drivers.add_object("Copy", items.make_mesh(spec))
        dest.select_set(True)
        dest.vertex_groups.new(name="Old").add([0], 0.33, "REPLACE")
    edit = case.get("mode") == "EDIT"
    before = snapshot(ob, w)
    if copy:
        before.update(snapshot(dest, w, "copy "))
    if edit:
        bpy.context.scene.tool_settings.vertex_group_weight = case.get("assign", 1.0)
        bpy.ops.object.mode_set(mode="EDIT")
        bm = bmesh.from_edit_mesh(ob.data)
        bm.verts.ensure_lookup_table()
        bm.select_history.clear()
        bm.select_history.add(bm.verts[spec["active_vertex"]])
        bmesh.update_edit_mesh(ob.data)
    status = getattr(bpy.ops.object, name)(**case.get("props", {}))
    if edit:
        bpy.ops.object.mode_set(mode="OBJECT")
    out = snapshot(ob, w)
    if copy:
        out.update(snapshot(dest, w, "copy "))
    changed = before != out
    out["status"] = items.text(sorted(status))
    return {"out": out, "changed": changed}


def modifier(case, w):
    ob, spec = setup(case)
    target = drivers.add_object("Target", items.make_mesh(spec["target"]))
    target.location = spec["target_location"]
    before = snapshot(ob, w)
    mod = ob.modifiers.new("Weight", case["feature"].split(".")[-1])
    if mod.type == "VERTEX_WEIGHT_PROXIMITY":
        mod.target = target
    if case.get("texture"):
        texture = bpy.data.textures.new("Mask", type="BLEND")
        texture.use_color_ramp = True
        for stop, color in zip(texture.color_ramp.elements, spec["ramp"]):
            stop.color = color
        mod.mask_texture = texture
        mod.mask_tex_map_object = target
    items.set_props(mod, case.get("props", {}))
    out = snapshot(drivers.evaluated(ob), w)
    return {"out": out, "changed": before != out}
