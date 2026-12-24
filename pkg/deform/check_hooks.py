# SPDX-License-Identifier: GPL-3.0-or-later
"""State affected by source/blender/editors/object/object_hook.cc and object_relations.cc."""
import bmesh
import bpy
import drivers
import items


def run(case, w):
    op = case["feature"].split(".")[-1]
    ob = drivers.add_object("subject", items.make_mesh(case["mesh"]))
    target = drivers.add_object("Target", None)
    ob.location = case["location"]
    target.location = case["target"]
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    if op != "hook_add_newob":
        target.select_set(True)
    if op not in ("hook_add_newob", "hook_add_selob", "vertex_parent_set"):
        hook = ob.modifiers.new("Bind", "HOOK")
        hook.object = target
        hook.center = (0.1, 0.2, 0.3)
        hook.vertex_indices_set(case["bound"])
        hook.matrix_inverse.identity()
    bpy.context.scene.cursor.location = case["cursor"]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="DESELECT")
    bm = bmesh.from_edit_mesh(ob.data)
    for vertex in bm.verts:
        vertex.select_set(vertex.index in case["selected"])
    bmesh.update_edit_mesh(ob.data)
    kwargs = {"modifier": "Bind"} if ob.modifiers else {}
    status = getattr(bpy.ops.object, op)(**kwargs)
    if "FINISHED" not in status:
        raise ValueError(status)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    out = {"selected": items.values([int(v.select) for v in ob.data.vertices], w),
           "count": items.values([len(ob.modifiers)], w),
           "mesh": items.mesh(drivers.evaluated(ob).data, w)}
    if ob.modifiers:
        hook = ob.modifiers[0]
        out["indices"] = items.values(list(hook.vertex_indices), w)
        out["center"] = items.values(hook.center, w, 3)
        out["bind"] = items.transforms([hook.matrix_inverse, hook.object.matrix_world], w)
        out["name"] = items.text([hook.name, hook.object.name])
    if op == "vertex_parent_set":
        out["parent"] = items.text([target.parent.name, target.parent_type])
        out["indices"] = items.values(target.parent_vertices, w)
        out["bind"] = items.transforms([target.matrix_parent_inverse, target.matrix_world], w)
    return out
