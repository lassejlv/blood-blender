# SPDX-License-Identifier: GPL-3.0-or-later
"""Modifier binding in source/blender/editors/object/object_modifier.cc."""
import bpy
import drivers
import items


def run(case, w):
    ob = drivers.add_object("subject", items.make_mesh(case["mesh"]))
    others = drivers.add_objects(case)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    kind = case["kind"]
    for name, weights in case.get("groups", {}).items():
        group = ob.vertex_groups.new(name=name)
        for i, weight in enumerate(weights):
            if weight:
                group.add([i], weight, "REPLACE")
    mod = ob.modifiers.new("deform", kind)
    items.set_props(mod, case.get("props"), others)
    bpy.context.view_layer.update()
    op = getattr(bpy.ops.object, case["op"])
    attr = "is_bind" if kind in ("CORRECTIVE_SMOOTH", "LAPLACIANDEFORM") else "is_bound"
    initial = getattr(mod, attr)
    if "FINISHED" not in op(modifier=mod.name):
        raise ValueError("bind failed")
    bpy.context.view_layer.update()
    if case.get("unbind"):
        op(modifier=mod.name)
    moved = others.get("Target", ob)
    for i, delta in enumerate(case["delta"]):
        for j in range(3):
            moved.data.vertices[i].co[j] += delta[j]
    moved.data.update()
    bpy.context.view_layer.update()
    bound = getattr(mod, attr)
    mesh = drivers.evaluated(ob).data
    changed = initial != bound if case["feature"].startswith("op.") else not drivers.same(ob.data, mesh)
    return {"out": {"bound": items.values([int(bound)], w), "mesh": items.mesh(mesh, w)}, "changed": changed}
