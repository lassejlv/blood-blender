# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs an operator in edit mode in the real Blender: the operator driver of tools/parity, plus the
selection, modifiers and material slots on the subject, and the meshes of all other objects."""
import bpy
import numpy

import drivers
import items


def edit(case, w):
    case = {"mode": "EDIT", "read_select": True, **case}
    plain = drivers.add_object

    def add_object(name, data):
        ob = plain(name, data)
        for m in case.get("modifiers", ()) if name == "subject" else ():
            items.set_props(ob.modifiers.new(m["type"], m["type"]), m["props"])
        for _ in range(case.get("slots", 0) if name == "subject" else 0):
            data.materials.append(None)
        return ob

    drivers.add_object = add_object
    try:
        answer = drivers.operator(case, w)
    finally:
        drivers.add_object = plain
    ob = bpy.data.objects["subject"]
    normals = ob.data.attributes.get("custom_normal")
    if normals:
        steps = numpy.zeros(2 * len(normals.data), numpy.int32)
        normals.data.foreach_get("value", steps)
        # As parts of the whole range, so that a tolerance means the same as for positions.
        answer["out"]["mesh"]["attributes"]["custom_normal"]["data"] = w.array(steps / 32767.0, "f32")
    start = items.make_mesh(case["mesh"], "start")
    answer["changed"] = not drivers.same(start, ob.data) or not topology(start, ob.data)
    for other in sorted(bpy.context.scene.objects, key=lambda o: o.name):
        if other != ob and other.type == "MESH":
            answer["out"]["mesh " + other.name] = items.mesh(other.data, w, case.get("attributes"))
    return answer


def topology(a, b):
    return [tuple(f.vertices) for f in a.polygons] == [tuple(f.vertices) for f in b.polygons] and [
        tuple(e.vertices) for e in a.edges] == [tuple(e.vertices) for e in b.edges]
