# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender 5.3.1 reference for object.cc, object_dupli.cc and transform_ops.cc.

Run tools/parity/parity --from pkg/transform. Matrix comparisons allow a few dozen
float ulps for normalization, inverse and the products of several affine matrices.
"""
import bpy
import bmesh
from mathutils import Matrix, Vector

import drivers
import items


def set_object(ob, props):
    for key, value in props.items():
        if key == "matrix_parent_inverse":
            value = Matrix(value)
        setattr(ob, key, value)


def parent(case, writer):
    ctx = bpy.context
    mode = case["props"]["parent_type"]
    data = None
    if mode in {"VERTEX", "VERTEX_3"}:
        data = items.make_mesh(case["mesh"])
    elif mode in {"ARMATURE", "BONE"}:
        data = bpy.data.armatures.new("Rig")
    elif mode == "LATTICE":
        data = bpy.data.lattices.new("Lattice")
    root = drivers.add_object("Parent", data)
    set_object(root, case["parent"])
    if mode == "BONE":
        ctx.view_layer.objects.active = root
        root.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        bone = data.edit_bones.new("Bone")
        bone.head, bone.tail, bone.roll = case["head"], case["tail"], case["roll"]
        bpy.ops.object.mode_set(mode="OBJECT")
        data.bones["Bone"].use_relative_parent = case.get("relative", False)
        pose = root.pose.bones["Bone"]
        set_object(pose, case["pose"])
    ob = drivers.add_object("Child", None)
    ob.parent = root
    ob.parent_type = mode
    if mode == "BONE":
        ob.parent_bone = "Bone"
        ob.parent_bone_head_tail_factor = case.get("head_tail", 1.0)
    ob.rotation_mode = case["props"]["rotation_mode"]
    set_object(ob, case["child"])
    ctx.view_layer.update()
    # give_parvert needs the evaluated parent's mesh, absent on the original RNA object.
    ob = drivers.evaluated(ob)
    space = ob.matrix_world @ ob.matrix_basis.inverted()
    result = {
        "parent": items.transforms([root.matrix_world, space, ob.matrix_parent_inverse], writer),
        "child": items.transforms([ob.matrix_basis, ob.matrix_local, ob.matrix_world], writer),
    }
    if mode == "BONE":
        result["pose"] = items.transforms([pose.matrix, pose.matrix @ pose.bone.matrix_local.inverted()], writer)
    return {"out": result, "changed": ob.matrix_world != ob.matrix_basis}


def instances(case, writer):
    mode = case["props"]["instance_type"]
    root = drivers.add_object("Parent", None if mode == "COLLECTION" else items.make_mesh(case["mesh"]))
    set_object(root, case["parent"])
    if mode == "COLLECTION":
        pack = bpy.data.collections.new("Pack")
        pack.instance_offset = case["offset"]
        for key in ("child", "extra"):
            ob = bpy.data.objects.new(key.title(), None)
            pack.objects.link(ob)
            set_object(ob, case[key])
        root.instance_collection = pack
    else:
        ob = drivers.add_object("Child", None)
        ob.parent = root
        set_object(ob, case["child"])
    root.instance_type = mode
    set_object(root, case.get("settings", {}))
    graph = bpy.context.evaluated_depsgraph_get()
    names, matrices = [], []
    for instance in graph.object_instances:
        if instance.is_instance:
            names.append(instance.object.original.name)
            matrices.append(instance.matrix_world.copy())
    return {"changed": bool(names), "out": {
        "objects": items.text(names),
        "instances": items.transforms(matrices, writer),
        "instancer": items.transforms([root.matrix_world], writer),
    }}


def orientation(case, writer):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ctx = bpy.context
    ob = drivers.add_object("Target", items.make_mesh(case["mesh"]) if "mesh" in case else None)
    if "parent" in case:
        ob.parent = drivers.add_object("Parent", None)
        set_object(ob.parent, case["parent"])
    set_object(ob, case["object"])
    ctx.view_layer.objects.active = ob
    ob.select_set(True)
    if "cursor" in case:
        ctx.scene.cursor.rotation_euler = case["cursor"]
    ctx.view_layer.update()
    area = next(a for a in ctx.screen.areas if a.type == "VIEW_3D")
    region = next(r for r in area.regions if r.type == "WINDOW")
    with ctx.temp_override(area=area, region=region):
        if "view" in case:
            # createViewSpace uses rv3d->viewinv, not the startup region's stale view_rotation.
            rotation = ctx.region_data.view_matrix.inverted().to_quaternion()
            assert all(abs(x - y) < 1e-6 for x, y in zip(rotation, case["view"]))
        slot = ctx.scene.transform_orientation_slots[0]
        if "prepare" in case:
            old = ob.rotation_euler.copy()
            ob.rotation_euler = case.get("before_rotation", (0, 0, 0))
            ctx.view_layer.update()
            bpy.ops.transform.create_orientation(**case["prepare"])
            ob.rotation_euler = old
            ctx.view_layer.update()
        operation = case["feature"].split(".")[-1]
        previous = slot.type
        if "edit" in case:
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="DESELECT")
            mesh = bmesh.from_edit_mesh(ob.data)
            for domain, indices in case["edit"].items():
                elements = getattr(mesh, domain)
                elements.ensure_lookup_table()
                for index in indices:
                    elements[index].select_set(True)
            bmesh.update_edit_mesh(ob.data)
        assert getattr(bpy.ops.transform, operation)(**case.get("props", {})) == {"FINISHED"}
        if "edit" in case:
            bpy.ops.object.mode_set(mode="OBJECT")
            ctx.view_layer.update()
        active = slot.type
        # Read the actual orientation through three constrained unit translations.
        origin = ob.location.copy()
        start = ob.matrix_world.translation.copy()
        axes = Matrix.Identity(4)
        for i in range(3):
            unit = Vector((0, 0, 0))
            unit[i] = 1
            bpy.ops.transform.translate(value=unit, constraint_axis=tuple(bool(x) for x in unit))
            ctx.view_layer.update()
            axes.col[i].xyz = ob.matrix_world.translation - start
            ob.location = origin
            ctx.view_layer.update()
        stored, names = [], []
        for name in case.get("probe", []):
            try:
                bpy.ops.transform.select_orientation(orientation=name)
            except TypeError:
                continue
            names.append(slot.custom_orientation.name)
            stored.append(slot.custom_orientation.matrix.to_4x4())
        return {"changed": active != previous or operation == "create_orientation" and bool(names), "out": {
            "active": items.text([active]),
            "axes": items.transforms([axes], writer),
            "custom": items.text(names),
            "stored": items.transforms(stored, writer),
        }}
