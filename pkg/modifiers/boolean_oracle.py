# SPDX-License-Identifier: GPL-3.0-or-later
"""Run a Boolean with every test operand linked into one collection."""
import bpy
import drivers
import items


def collection(case, writer):
    target = drivers.add_object("subject", items.make_mesh(case["mesh"]))
    cutters = bpy.data.collections.new("Cutters")
    bpy.context.scene.collection.children.link(cutters)
    for ob in drivers.add_objects(case).values():
        cutters.objects.link(ob)
    modifier = target.modifiers.new("m", "BOOLEAN")
    items.set_props(modifier, case["props"])
    modifier.collection = cutters
    result = drivers.evaluated(target)
    return {"out": items.geometry(result, writer), "changed": not drivers.same(target.data, result.data)}
