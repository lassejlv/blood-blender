# SPDX-License-Identifier: GPL-3.0-or-later
"""Drivers for checks of image files.

`save`: a picture of tools/parity/fixtures, or chart.json here, as a float image that Blender saves as a
render. "props" are settings of the scene's display, its view and the image format, by their own names. The
answer is what the file holds, without any color conversion, and with "bytes" the file itself. With "may_refuse"
the answer can also be that Blender does not write such a file.
`load`: a file with the color space Blender gives it, or "space", and its alpha as "alpha_mode" says.
"""
import os
import sys
import tempfile

import bpy
import numpy as np

import items

VIEW = {
    "view_transform", "look", "exposure", "gamma", "use_curve_mapping", "use_white_balance",
    "white_balance_temperature", "white_balance_tint",
}


def apply(scene, props, points):
    # The display and the format come first: they decide which views and depths there are.
    order = ["display", "media_type", "file_format", "color_mode", "color_depth", "color_management", "view_transform"]
    settings = scene.render.image_settings
    for name in sorted(props, key=lambda n: order.index(n) if n in order else len(order)):
        value = props[name]
        view, display = scene.view_settings, scene.display_settings
        if settings.color_management == "OVERRIDE":
            view, display = settings.view_settings, settings.display_settings
        if name == "display":
            display.display_device = value
        elif name == "linear_space":
            settings.linear_colorspace_settings.name = value
        elif name in VIEW:
            setattr(view, name, value)
        else:
            setattr(settings, name, value)
    if points:
        mapping = scene.view_settings.curve_mapping
        for curve, x, y in points:
            mapping.curves[curve].points.new(x, y)
        mapping.update()


def picture(path, gain):
    data = items.read(path)
    image = bpy.data.images.new("picture", data["width"], data["height"], alpha=True, float_buffer=True)
    a = np.array(data["pixels"], np.float32)
    if gain != 1:
        a = a.reshape(-1, 4)
        a[:, :3] *= np.float32(gain)
        a = a.reshape(-1)
    image.pixels.foreach_set(a)
    image.update()
    return image


def save(case, writer):
    scene = bpy.context.scene
    if scene.view_settings.view_transform != "AgX":
        raise RuntimeError("the scene is not as Blender starts: %s" % scene.view_settings.view_transform)
    image = picture(case["picture"], case.get("gain", 1))
    try:
        apply(scene, case.get("props", {}), case.get("points"))
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "picture" + scene.render.file_extension)
            try:
                image.save_render(path, scene=scene)
            except RuntimeError:
                if not case.get("may_refuse"):
                    raise
                return {"refused": items.text([""])}
            out = {}
            if case.get("pixels", True):
                out["pixels"] = items.image_file(path, writer)
            with open(path, "rb") as f:
                data = f.read()
            if "bytes" in case:
                out["file"] = items.values(np.frombuffer(data, dtype=np.uint8), writer, kind="u8")
            if os.environ.get("KEEP"):
                with open(os.path.join(os.environ["KEEP"], case["id"] + os.path.splitext(path)[1]), "wb") as f:
                    f.write(data)
            return out
    finally:
        bpy.ops.wm.read_factory_settings(use_empty=False)


def load(case, writer):
    image = bpy.data.images.load(case["file"])
    try:
        image.alpha_mode = case.get("alpha_mode", image.alpha_mode)
        if "space" in case:
            image.colorspace_settings.name = case["space"]
        w, h = image.size
        a = np.empty(w * h * image.channels, np.float32)
        image.pixels.foreach_get(a)
        return {
            "pixels": items.image(a, w, h, image.channels, writer),
            "about": items.text([image.colorspace_settings.name, "float" if image.is_float else "byte"]),
        }
    finally:
        bpy.data.images.remove(image)
