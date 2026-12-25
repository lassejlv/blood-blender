# SPDX-License-Identifier: GPL-3.0-or-later
"""Object force fields. The automatic seed is wall time modulo 128 in BKE_partdeflect_new."""
import bpy
import items


def field(case, w):
    add = case["feature"] == "op.object.effector_add"
    if not add:
        bpy.ops.mesh.primitive_cube_add()
        if case.get("on"):
            bpy.ops.object.forcefield_toggle()
    before = len(bpy.context.scene.objects) if add else getattr(bpy.context.object.field, "type", "NONE")
    getattr(bpy.ops.object, case["feature"].split(".")[-1])(**case.get("props", {}))
    ob = bpy.context.object
    f = ob.field
    changed = before != (len(bpy.context.scene.objects) if add else f.type)
    numbers = [*ob.location, *ob.rotation_euler, ob.empty_display_size]
    labels = [ob.name, ob.empty_display_type]
    for prop in f.bl_rna.properties:
        name = prop.identifier
        if name in ("rna_type", "seed"):
            continue
        value = getattr(f, name)
        if prop.type == "ENUM":
            labels.append(f"{name}={value}")
        else:
            numbers.append(value is not None if prop.type == "POINTER" else value)
    if ob.type == "CURVE":
        spline = ob.data.splines[0]
        numbers.extend([ob.data.use_path, spline.order_u, spline.use_endpoint_u])
        for point in spline.points:
            numbers.extend(point.co)
    return {"changed": changed, "out": {"settings": items.values(numbers, w), "labels": items.text(labels)}}
