# SPDX-License-Identifier: GPL-3.0-or-later
"""Dynamic paint slots, layer types and corner bytes in Blender 5.3.1."""
import bpy
import drivers
import items


def paint(case, w):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=8, y_subdivisions=8)
    ob = bpy.context.object
    bpy.ops.object.modifier_add(type="DYNAMIC_PAINT")
    mod = ob.modifiers[0]
    op = case["feature"].split(".")[-1]
    props = case.get("props", {})
    if op != "type_toggle" or case.get("remove"):
        bpy.ops.dpaint.type_toggle(type=props.get("type", "CANVAS"))
    if op == "surface_slot_remove" and case.get("two"):
        bpy.ops.dpaint.surface_slot_add()

    def state():
        surfaces = mod.canvas_settings.canvas_surfaces if mod.canvas_settings else None
        return [mod.canvas_settings is not None, mod.brush_settings is not None,
                surfaces.active_index if surfaces is not None else -1,
                len(surfaces) if surfaces is not None else 0, len(ob.data.color_attributes)]

    before = state()
    assert "FINISHED" in getattr(bpy.ops.dpaint, op)(**props)
    changed = state() != before
    values = state()[:-1]
    labels = [mod.name]
    if mod.canvas_settings:
        for surface in mod.canvas_settings.canvas_surfaces:
            labels.extend((surface.name, surface.output_name_a, surface.output_name_b))
            values.extend((surface.frame_start, surface.frame_end))
    if op == "output_toggle":
        bpy.ops.mesh.primitive_cube_add(size=0.9)
        bpy.ops.object.modifier_add(type="DYNAMIC_PAINT")
        if case.get("brush"):
            bpy.context.object.modifiers[0].ui_type = "BRUSH"
        bpy.ops.dpaint.type_toggle(type="BRUSH")
        bpy.context.scene.frame_set(1)
        for layer in drivers.evaluated(ob).data.color_attributes:
            assert (layer.domain, layer.data_type) == ("CORNER", "BYTE_COLOR")
            labels.append(layer.name)
            for pixel in layer.data:
                values.extend(round(x * 255) for x in pixel.color_srgb)
    return {"changed": changed, "out": {"names": items.text(labels), "surface": items.values(values, w)}}
