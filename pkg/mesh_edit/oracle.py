# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs an operator in edit mode in the real Blender: the operator driver of tools/parity, plus the
selection, and the meshes of all other objects."""
import bpy

import drivers
import items


def edit(case, w):
    case = {"mode": "EDIT", "read_select": True, **case}
    answer = drivers.operator(case, w)
    ob = bpy.data.objects["subject"]
    start = items.make_mesh(case["mesh"], "start")
    answer["changed"] = not drivers.same(start, ob.data) or not topology(start, ob.data)
    for other in sorted(bpy.context.scene.objects, key=lambda o: o.name):
        if other != ob and other.type == "MESH":
            answer["out"]["mesh " + other.name] = items.mesh(other.data, w, case.get("attributes"))
    return answer


def topology(a, b):
    return [tuple(f.vertices) for f in a.polygons] == [tuple(f.vertices) for f in b.polygons] and [
        tuple(e.vertices) for e in a.edges] == [tuple(e.vertices) for e in b.edges]
