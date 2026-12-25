# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs an operator of the image editor in the real Blender.

A case has the props of the operator, and also:

    space   zoom, offset, cursor, tiles, image (width, height and the shape of a pixel), view (left,
            right, bottom, top), to_mouse (the preference "Zoom to Mouse Position")
    mesh    a mesh with a UV map in edit mode, everything selected
    render  size (width, height and percentage), border (left, right, bottom, top), crop, into (the
            slots that get a render, the first is 0) and the active slot
    pixels  size and float of an image that is filled with numbers; without a size there is none.
            tiles (number, width and height each) are more tiles, and active the place of one
    files   images of a folder, names when they have others there, and steps: operators with their
            props, one after another. "remove" takes the first file away
"""
import ctypes
import os
import shutil
import tempfile

import bpy
import numpy

import drivers
import items

PIXELS = (1578, 956)
# Where the ends of the line are in a Histogram: after mode and flag, shorts, comes the height, an int.
ENDS = 8 + 5120 + 8 + 8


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
            im = bpy.data.images.new("subject", x, y, alpha=True, float_buffer=spec.get("float", False), tiled="tiles" in spec)
            i = numpy.arange(x * y * 4, dtype=numpy.int64)
            k = i * i * 7 + i * 13
            before = (k % 1021 / 512 - 0.25 if spec.get("float") else k % 256 / 255).astype(numpy.float32)
            im.pixels.foreach_set(before)
            s.image = im
            s.use_image_pin = False
        tiles = spec.get("tiles", ())
        # Without a window there is no undo stack yet, and these operators crash without one.
        bpy.ops.ed.undo_push(message="start")
        for number, x, y in zip(tiles[::3], tiles[1::3], tiles[2::3]):
            bpy.ops.image.tile_add(number=number, width=x, height=y, generated_type="COLOR_GRID", float=spec.get("float", False))
        if tiles:
            im.tiles.active_index = spec["active"]
        if case["feature"] == "op.image.sample_line":
            return line(case, w)
        # Adding tiles that are all there already is cancelled.
        getattr(bpy.ops.image, case["feature"].split(".")[2])("EXEC_DEFAULT", **case.get("props", {}))
        im = s.image
        view = [numbers(s)[4], *numbers(s)[2:4]]
        about = [f"{im.name} {im.colorspace_settings.name} float {str(im.is_float).lower()} pinned {str(s.use_image_pin).lower()} dirty {str(im.is_dirty).lower()}"]
        if im.source == "TILED":
            about += [f"{t.number} '{t.label}' {t.size[0]} x {t.size[1]}" for t in im.tiles] + [f"on {im.tiles.active_index}"]
            # Python only sees the pixels of the first tile.
            every = [read(im)]
            while len(im.tiles) > 1:
                im.tiles.remove(im.tiles[0])
                every.append(read(im))
            after = numpy.concatenate(every)
            out = {"tiles": items.values(after, w, 4)}
        else:
            after = read(im)
            out = {"pixels": items.image(after, *im.size, 4, w)}
    out.update(view=items.values(view, w), image=items.text(about))
    return {"out": out, "changed": before is None or bool(tiles) or before.tobytes() != after.tobytes()}


def line(case, w):
    """The histogram of a line. Python does not tell its numbers. DNA_color_types.h: Histogram has two
    ints, 256 floats each of luma, r, g, b and a, xmax, ymax, mode, flag, height, and the ends."""
    s, v = bpy.context.space_data, bpy.context.region.view2d.as_pointer()
    (ctypes.c_float * 4).from_address(v + 16)[:] = case["space"]["view"]
    (ctypes.c_int * 4).from_address(v + 64)[:] = (0, PIXELS[0] - 1, 0, PIXELS[1] - 1)
    at = s.sample_histogram.as_pointer()
    result = bpy.ops.image.sample_line("EXEC_DEFAULT", **case["props"])
    assert result == {"FINISHED"}, result
    all = (ctypes.c_float * 1280).from_address(at + 8)
    size = numpy.frombuffer((ctypes.c_char * 64).from_address(at + 8 + 5120), numpy.float32)
    assert tuple(size[:2]) == (1, 1), size
    out = {name: items.values(all[i * 256:i * 256 + 256], w) for i, name in enumerate(("luma", "r", "g", "b", "a"))}
    out["ends"] = items.values(list((ctypes.c_float * 4).from_address(at + ENDS)), w, 2)
    return {"out": out, "changed": True}


def read(im):
    a = numpy.empty(len(im.pixels), numpy.float32)
    im.pixels.foreach_get(a)
    return a


def render(case, w):
    """Runs an operator on the Render Result, after tiny renders into some of its slots."""
    spec, scene = case["render"], bpy.context.scene
    r = scene.render
    scene.camera = drivers.add_object("camera", bpy.data.cameras.new("camera"))
    r.engine = "CYCLES"
    scene.cycles.samples = 1
    scene.cycles.use_denoising = False
    r.resolution_x, r.resolution_y, r.resolution_percentage = spec["size"]
    r.use_border, r.use_crop_to_border = "border" in spec, spec.get("crop", False)
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = spec.get("border", (0, 1, 0, 1))
    bpy.ops.render.render()
    im = bpy.data.images["Render Result"]
    for i in spec["into"][1:]:
        im.render_slots.active_index = i
        bpy.ops.render.render()
    im.render_slots.active_index = spec["active"]
    drivers.window_override("UV")
    with drivers.window_override("UV"):
        s, region = bpy.context.space_data, bpy.context.region
        s.image = im
        # Removing a slot needs the scene of the editor, which drawing sets. DNA_image_types.h:
        # ImageUser starts with it.
        ctypes.c_void_p.from_address(s.image_user.as_pointer()).value = scene.as_pointer()
        v = region.view2d.as_pointer()
        (ctypes.c_float * 4).from_address(v + 16)[:] = case["space"]["view"]
        (ctypes.c_int * 4).from_address(v + 64)[:] = (0, PIXELS[0] - 1, 0, PIXELS[1] - 1)

        def filled(slot):
            """DNA_image_types.h: the render of a RenderSlot comes after two pointers and the name."""
            return bool(ctypes.c_void_p.from_address(slot.as_pointer() + 80).value)

        def state():
            return ([r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y],
                    [f"region {str(r.use_border).lower()}", *(slot.name for slot in im.render_slots), f"on {im.render_slots.active_index}"])

        before = state(), list(map(filled, im.render_slots))
        getattr(bpy.ops.image, case["feature"].split(".")[2])("EXEC_DEFAULT", **case.get("props", {}))
        after = state(), list(map(filled, im.render_slots))
        border, lines = after[0]
        lines = list(lines)
        for _ in range(10):
            bpy.ops.image.cycle_render_slot()
            lines.append(f"then {im.render_slots.active_index}")
    return {"out": {"border": items.values(border, w, 4), "slots": items.text(lines)}, "changed": before != after}


def word(name):
    return "".join(part.title() for part in name.split("_"))


def folder(case, w):
    """Runs operators one after another in a folder with some images, and reads the images of the
    document and the files that were written."""
    drivers.window_override("UV")
    with tempfile.TemporaryDirectory() as home, drivers.window_override("UV"):
        home += "/"
        for path, name in zip(case["files"], case.get("names") or map(os.path.basename, case["files"])):
            shutil.copy(path, home + name)
        for name in os.listdir(home):
            os.utime(home + name, (0, 0))
        s = bpy.context.space_data
        s.image = None
        s.use_image_pin = False
        # Saving a tiled image leaves the number of the last tile behind, and no other image is found
        # with it. DNA_image_types.h: ImageUser has it at byte 28.
        ctypes.c_int.from_address(s.image_user.as_pointer() + 28).value = 0
        bpy.context.scene.render.image_settings.file_format = "PNG"
        if case.get("blend"):
            bpy.ops.wm.save_as_mainfile(filepath=home + "a.blend", check_existing=False)
        bpy.ops.ed.undo_push(message="start")
        done = False
        for name, props in case["steps"]:
            if name == "remove":
                os.remove(home + os.path.basename(case["files"][0]))
                continue
            props = {**props}
            if "filepath" in props:
                props["filepath"] = home + props["filepath"]
                # Without a blend file a path cannot be relative to one.
                props["relative_path"] = False
            if "directory" in props:
                props["directory"] = home
                props["files"] = [{"name": n} for n in props["files"]]
                props["relative_path"] = False
            before = state(home)
            if name == "image.file_browse":
                # Without its window the operator is cancelled. This is what it does once a file was
                # picked: it writes the path into the image.
                s.image.filepath = props["filepath"]
                continue
            try:
                getattr(bpy.ops.image, name.split(".")[1])("EXEC_DEFAULT", **props)
            except RuntimeError:
                if not case.get("may_fail"):
                    raise
            look()
            done = state(home) != before
        out = {"images": items.text(sorted(line for line, _ in state(home)))}
        for im in shown_images():
            if im.source == "TILED":
                # Python only sees the pixels of the first tile.
                while True:
                    if im.has_data:
                        out[f"pixels {im.name} {im.tiles[0].number}"] = items.image(read(im), *im.size, 4, w)
                    if len(im.tiles) == 1:
                        break
                    im.tiles.remove(im.tiles[0])
            elif im.has_data and has_frame(im):
                out["pixels " + im.name] = items.image(read(im), *im.size, 4, w)
        everything = [os.path.relpath(os.path.join(d, n), home) for d, _, names in os.walk(home) for n in names]
        for n in sorted(everything):
            if not n.startswith("a.blend") and os.stat(home + n).st_mtime > 0:
                out["file " + n] = items.image_file(home + n, w)
    return {"out": out, "changed": done or bool([k for k in out if k.startswith("file ")])}


def look():
    """Shows the image as a window would: the frame of a sequence is worked out, and its file read."""
    scene, s = bpy.context.scene, bpy.context.space_data
    if s.image and s.image.source == "SEQUENCE":
        scene.frame_set(scene.frame_current)
        bpy.ops.image.sample_line(xstart=0, xend=1, ystart=0, yend=1)


def has_frame(im):
    """Whether the frame of a sequence that is on show has a file. Without one Blender shows nothing,
    but Python still gets the last frame that was read."""
    s = bpy.context.space_data
    return im.source != "SEQUENCE" or s.image == im and os.path.exists(im.filepath_from_user(image_user=s.image_user))


def shown_images():
    return [im for im in bpy.data.images if im.type not in {"RENDER_RESULT", "COMPOSITING"}]


def state(home):
    out = []
    for im in shown_images():
        x, y = im.size if has_frame(im) else (0, 0)
        here = "shown" if bpy.context.space_data.image == im else ""
        if im.source == "SEQUENCE" and not here:
            # What a sequence holds depends on who looks at it.
            out.append((f"{im.name} '{im.filepath.replace(home, '')}'", b""))
            continue
        about = (f"{im.name} {word(im.source)} '{im.filepath.replace(home, '')}' {im.colorspace_settings.name} {word(im.alpha_mode)} depth {im.depth} {word(im.file_format)} "
                 f"dirty {str(im.is_dirty).lower()} packed {str(im.packed_file is not None).lower()} {x} x {y} {here}")
        if im.source == "TILED":
            about += f" on {im.tiles.active_index}" + "".join(f", {t.number} '{t.label}' {t.size[0]} x {t.size[1]}" for t in im.tiles) + f", {len(im.packed_files)} files"
        if im.source == "SEQUENCE" and here:
            u = bpy.context.space_data.image_user
            about += f" {u.frame_duration} from {u.frame_start} offset {u.frame_offset} at {u.frame_current}"
        out.append((about, read(im).tobytes() if im.has_data else b""))
    return out


def run(case, w):
    if "steps" in case:
        return folder(case, w)
    if "render" in case:
        return render(case, w)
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
