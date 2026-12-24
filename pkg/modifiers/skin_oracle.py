# SPDX-License-Identifier: GPL-3.0-or-later
"""Evaluate a skin-data edit and return the original, not the generated, mesh."""
import bmesh
import bpy
import drivers
import items


def edit(case, writer):
    mesh = items.make_mesh(case["mesh"])
    ob = drivers.add_object("subject", mesh)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    before = items.mesh(mesh, writer)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="DESELECT")
    bm = bmesh.from_edit_mesh(mesh)
    bm.verts.ensure_lookup_table()
    for index in case["verts"]:
        bm.verts[index].select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(mesh)
    op = getattr(bpy.ops.object, case["feature"].split(".")[-1])
    status = op(**case.get("props", {}))
    bpy.ops.object.mode_set(mode="OBJECT")
    after = items.mesh(mesh, writer)
    return {"out": {"mesh": after}, "changed": "FINISHED" in status and before != after}
