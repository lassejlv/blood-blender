# SPDX-License-Identifier: GPL-3.0-or-later
"""Filter a grid carrying an asymmetric peak, mask, face sets and float colors."""
import ctypes

import bpy
import drivers
import items


def run(case, writer):
    with drivers.window_override():
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=4)
        mesh = bpy.context.object.data
        mesh.use_mirror_x = False
        mesh.vertices[12].co.z = 0.375
        mesh.vertices[8].co.z = -0.125
        for i, item in enumerate(mesh.attributes.new(".sculpt_mask", "FLOAT", "POINT").data):
            item.value = (i % 3) / 4
        for i, item in enumerate(mesh.attributes.new(".sculpt_face_set", "INT", "FACE").data):
            item.value = 1 + (i % 4 >= 2)
        colors = mesh.color_attributes.new(name="Paint", type="FLOAT_COLOR", domain="POINT")
        for i, item in enumerate(colors.data):
            item.color = (i % 5 / 8, i // 5 / 8, 0.25 + i % 3 / 8, 1.0)
        mesh.color_attributes.active_color = colors
        mesh.update()
        bpy.ops.ed.undo_push(message="Initialize sculpt undo")
        bpy.ops.sculpt.sculptmode_toggle()

        def snapshot():
            return ([x for v in mesh.vertices for x in v.co],
                    [x for v in mesh.color_attributes["Paint"].data for x in v.color])

        paint = bpy.context.tool_settings.sculpt
        for settings in (paint.mesh_automasking_settings, paint.brush.mesh_automasking_settings):
            if any(getattr(settings, name) for name in dir(settings) if name.startswith("use_automasking")):
                raise RuntimeError("An earlier case left automasking on")

        props = dict(case["props"])
        if "deform_axis" in props:
            props["deform_axis"] = set(props["deform_axis"])
        before = snapshot()
        if props["type"] == "RANDOM":
            rand = ctypes.CDLL(None)
            rand.srand(1)
            if rand.rand() != case["seed"]:
                raise RuntimeError("Record libc's first rand() for this platform")
            rand.srand(1)
        status = getattr(bpy.ops.sculpt, case["feature"].split(".")[-1])(**props)
        if status != {"FINISHED"}:
            raise RuntimeError(str(status))
        after = snapshot()
        return {"out": {"positions": items.values(after[0], writer, 3),
                        "colors": items.values(after[1], writer, 4)}, "changed": before != after}
