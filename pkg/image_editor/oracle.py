# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs an operator of the image editor in the real Blender.

A case has the props of the operator, and also:

    space   zoom, offset, cursor, tiles, image (width, height and the shape of a pixel), view (left,
            right, bottom, top), to_mouse (the preference "Zoom to Mouse Position")
    mesh    a mesh with a UV map in edit mode, everything selected
    pixels  size and float of an image that is filled with numbers; without a size there is none
"""
import ctypes

import bpy
import numpy

import drivers
import items

PIXELS = (1578, 956)


def numbers(space):
    """The view: Blender only tells the zoom, and rounded. DNA_space_types.h: SpaceImage has `cursor`
    at byte 10528, then `xof`, `yof` and `zoom`."""
    at = (ctypes.c_float * 5).from_address(space.as_pointer() + 10528)
    assert tuple(at[:2]) == tuple(space.cursor_location)
    return at


def pixels(case, w):
    """Runs an operator on an image that is filled with numbers, and reads the image on show."""
    spec = case["pixels"]
    drivers.window_override("UV")
    with drivers.window_override("UV"):
        s = bpy.context.space_data
        s.image = None
        s.use_image_pin = False
        before = None
        if "size" in spec:
            x, y = spec["size"]
            im = bpy.data.images.new("subject", x, y, alpha=True, float_buffer=spec.get("float", False))
            i = numpy.arange(x * y * 4, dtype=numpy.int64)
            k = i * i * 7 + i * 13
            before = (k % 1021 / 512 - 0.25 if spec.get("float") else k % 256 / 255).astype(numpy.float32)
            im.pixels.foreach_set(before)
            s.image = im
            s.use_image_pin = False
        # Without a window there is no undo stack yet, and these operators crash without one.
        bpy.ops.ed.undo_push(message="start")
        result = getattr(bpy.ops.image, case["feature"].split(".")[2])("EXEC_DEFAULT", **case.get("props", {}))
        assert result == {"FINISHED"}, result
        im = s.image
        after = numpy.empty(len(im.pixels), numpy.float32)
        im.pixels.foreach_get(after)
        view = [numbers(s)[4], *numbers(s)[2:4]]
        about = f"{im.name} {im.colorspace_settings.name} float {str(im.is_float).lower()} pinned {str(s.use_image_pin).lower()}"
    out = {"pixels": items.image(after, *im.size, 4, w), "view": items.values(view, w), "image": items.text([about])}
    return {"out": out, "changed": before is None or before.tobytes() != after.tobytes()}


def run(case, w):
    if "pixels" in case:
        return pixels(case, w)
    if "mesh" in case:
        ob = drivers.add_object("subject", items.make_mesh(case["mesh"], "subject"))
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        for elems in (ob.data.vertices, ob.data.edges, ob.data.polygons):
            elems.foreach_set("select", [True] * len(elems))
        bpy.context.scene.tool_settings.use_uv_select_sync = True
        bpy.ops.object.mode_set(mode="EDIT")
    spec = case["space"]
    bpy.context.preferences.inputs.use_zoom_to_mouse = spec.get("to_mouse", False)
    bpy.context.scene.frame_set(1)
    # The areas come out the same size when the editor was changed once.
    drivers.window_override("UV")
    with drivers.window_override("UV"):
        s, region = bpy.context.space_data, bpy.context.region
        assert (region.width, region.height) == PIXELS
        s.image = None
        if "image" in spec:
            s.image = bpy.data.images.new("shown", *map(int, spec["image"][:2]))
            s.image.display_aspect = spec["image"][2:]
        s.uv_editor.tile_grid_shape = spec.get("tiles", (1, 1))
        s.cursor_location = spec.get("cursor", (0, 0))
        at = numbers(s)
        at[2:] = [*spec.get("offset", (0, 0)), spec.get("zoom", 1)]
        if "view" in spec:
            # Blender works the view out when it draws. DNA_view2d_types.h: View2D starts with the
            # boxes tot, cur, vert, hor and mask, 16 bytes each: xmin, xmax, ymin, ymax.
            v = region.view2d.as_pointer()
            (ctypes.c_float * 4).from_address(v + 16)[:] = spec["view"]
            (ctypes.c_int * 4).from_address(v + 64)[:] = (0, PIXELS[0] - 1, 0, PIXELS[1] - 1)
        before = list(at), bpy.context.scene.frame_current
        name = case["feature"].split(".")[2]
        result = getattr(bpy.ops.image, name)("EXEC_DEFAULT", **case.get("props", {}))
        assert result == {"FINISHED"}, result
        after = list(at), bpy.context.scene.frame_current
    if "mesh" in case:
        bpy.ops.object.mode_set(mode="OBJECT")
    out = {"zoom": items.values([after[0][4]], w), "offset": items.values(after[0][2:4], w, 2), "cursor": items.values(after[0][:2], w, 2), "frame": items.values([after[1]], w)}
    return {"out": out, "changed": before != after}
