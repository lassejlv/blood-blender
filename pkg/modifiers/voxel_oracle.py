# SPDX-License-Identifier: GPL-3.0-or-later
"""Use the mesh's voxel size, with Blender's factory-default projection flags."""
import bpy
import drivers
import items


def voxel(case, writer):
    ob = drivers.add_object("subject", items.make_mesh(case["mesh"]))
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    ob.data.remesh_voxel_size = case["size"]
    before = ob.data.copy()
    bpy.ops.object.voxel_remesh()
    return {"out": {"mesh": items.mesh(ob.data, writer)}, "changed": not drivers.same(before, ob.data)}
