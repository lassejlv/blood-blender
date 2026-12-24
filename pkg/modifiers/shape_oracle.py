# SPDX-License-Identifier: GPL-3.0-or-later
"""Read every shape key coordinate and the original mesh after applying Smooth."""
import bpy
import drivers
import items


def shape(case, writer):
    objects = [drivers.add_object(name, items.make_mesh(case["mesh"])) for name in ("Source", "Other")]
    bpy.context.view_layer.objects.active = objects[0]
    for ob in objects:
        ob.select_set(True)
        ob.modifiers.new("Smooth", "SMOOTH")
    for _ in range(case.get("repeat", 1)):
        bpy.ops.object.modifier_apply_as_shapekey(**case["props"])
    out = {}
    for ob in objects:
        keys = ob.data.shape_keys.key_blocks if ob.data.shape_keys else []
        out[ob.name] = items.mesh(ob.data, writer)
        out[ob.name+" modifiers"] = items.text([m.name for m in ob.modifiers])
        out[ob.name+" keys"] = items.text([k.name for k in keys])
        for key in keys:
            out[ob.name+" "+key.name] = items.values([p.co[:] for p in key.data], writer, size=3)
    return {"out": out, "changed": objects[0].data.shape_keys is not None}
