# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure both the original mesh and any extracted object, with their attributes."""
import bpy
import drivers
import items


def run(case, writer):
    with drivers.window_override():
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=4, calc_uvs=False)
        original = bpy.context.object
        mesh = original.data
        for seq in (mesh.vertices, mesh.edges, mesh.polygons):
            for element in seq:
                element.select = False
        for f in mesh.polygons:
            f.use_smooth = True
        mesh.vertices[12].co.z = 0.375
        for i, value in enumerate(mesh.attributes.new(".sculpt_mask", "FLOAT", "POINT").data):
            value.value = float(1 <= i % 5 <= 3 and 1 <= i // 5 <= 3)
        for i, value in enumerate(mesh.attributes.new(".sculpt_face_set", "INT", "FACE").data):
            value.value = 2 if i % 4 in (1, 2) and i // 4 in (1, 2) else 1
        mesh.update()
        bpy.ops.ed.undo_push(message="Initialize sculpt undo")
        bpy.ops.sculpt.sculptmode_toggle()

        def state():
            return (len(mesh.vertices), [tuple(v.co) for v in mesh.vertices],
                    [x.value for x in mesh.attributes[".sculpt_face_set"].data],
                    bpy.context.object == original)

        before = state()
        status = getattr(bpy.ops.sculpt, case["feature"].split(".")[-1])(**case.get("props", {}))
        if status != {"FINISHED"}:
            raise RuntimeError(str(status))
        out = {"mesh": items.mesh(mesh, writer, set(mesh.attributes.keys())),
               "mode": items.text([original.mode])}
        if original != bpy.context.object:
            target = bpy.context.object
            out["patch"] = items.mesh(target.data, writer, set(target.data.attributes.keys()))
            out["modifiers"] = items.text([md.type + ":" + md.name for md in target.modifiers])
        return {"out": out, "changed": before != state()}
