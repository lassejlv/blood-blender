# SPDX-License-Identifier: GPL-3.0-or-later
"""Sculpt mesh attributes in Blender 5.3.1, including creation and removal."""
import bpy
import drivers
import items


def snapshot(mesh):
    result = {}
    for attr in mesh.attributes:
        if not attr.name.startswith((".sculpt_", ".hide_")):
            continue
        if attr.data_type == "FLOAT_VECTOR":
            result[attr.name] = [x for v in attr.data for x in v.vector]
        else:
            result[attr.name] = [float(v.value) for v in attr.data]
    return result


def run(case, writer):
    with drivers.window_override():
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=4)
        m = bpy.context.object.data
        m.vertices[12].co.z = 0.375
        for i, v in enumerate(m.attributes.new(".sculpt_mask", "FLOAT", "POINT").data):
            v.value = (i % 5) / 4
        for i, v in enumerate(m.attributes.new(".sculpt_face_set", "INT", "FACE").data):
            v.value = 3 + i % 4
        for i, v in enumerate(m.polygons):
            v.select = i % 3 == 0
            v.material_index = i % 2
        for name, kind in (("sharp_edge", "BOOLEAN"), ("uv_seam", "BOOLEAN"),
                           ("crease_edge", "FLOAT"), ("bevel_weight_edge", "FLOAT")):
            attr = m.attributes.get(name) or m.attributes.new(name, kind, "EDGE")
            for e, v in zip(m.edges, attr.data):
                v.value = all(i % 5 == 2 for i in e.vertices)
        m.update()
        bpy.ops.ed.undo_push(message="Initialize sculpt undo")
        bpy.ops.sculpt.sculptmode_toggle()
        if case.get("hidden"):
            bpy.ops.paint.hide_show_masked(action="HIDE")
        before = snapshot(m)
        _, group, name = case["feature"].split(".")
        status = getattr(getattr(bpy.ops, group), name)(**case.get("props", {}))
        if status != {"FINISHED"}:
            raise RuntimeError(str(status))
        after = snapshot(m)
        return {"out": {k: items.values(v, writer, 3 if k.endswith(("_co", "_no")) else 1)
                        for k, v in after.items()}, "changed": before != after}
