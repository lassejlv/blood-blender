# SPDX-License-Identifier: GPL-3.0-or-later
"""Drivers for checks of image files.

`save`: a picture of tools/parity/fixtures, or chart.json here, as a float image that Blender saves as a
render. "props" are settings of the scene's display, its view and the image format, by their own names. The
answer is what the file holds, without any color conversion, and with "bytes" the file itself, see `parts`. With "may_refuse"
the answer can also be that Blender does not write such a file.
`load`: a file with the color space Blender gives it, or "space", and its alpha as "alpha_mode" says.
`render_file` and `read_layers`: a render that Blender saves by itself, and what an Image node reads, see ../compositor/oracle.py.
"""
import importlib.util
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


def parts(data):
    """The bytes of a file without where it was saved and when. Of a TIFF file, whose parts can be in any order,
    the first value of each tag that is not a place in the file, and then the pixels."""
    data = bytearray(data)
    if data[:4] in (b"SDPX", b"XPDS"):
        data[36:136] = bytes(100)
        data[136:160] = bytes(24)
    elif data[:4] == b"\x80\x2a\x5f\xd7":
        data[32:156] = bytes(124)
    elif data[:4] == b"II*\0":
        at = int.from_bytes(data[4:8], "little")
        tags, places, sizes = [], [], []
        for i in range(int.from_bytes(data[at:at + 2], "little")):
            e = data[at + 2 + i * 12:at + 14 + i * 12]
            tag, kind, count, value = (int.from_bytes(e[a:b], "little") for a, b in ((0, 2), (2, 4), (4, 8), (8, 12)))
            size = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 7: 1}[kind]
            if tag in (273, 279):
                from_ = at + 10 + i * 12 if count * size <= 4 else value
                (places if tag == 273 else sizes).extend(
                    int.from_bytes(data[from_ + k * size:from_ + k * size + size], "little") for k in range(count))
            elif tag != 306:
                first = value if count * size <= 4 else int.from_bytes(data[value:value + min(size, 4)], "little")
                tags += [tag >> 8, tag & 255, count & 255, first & 255, first >> 8 & 255]
        return bytes(tags) + b"".join(bytes(data[p:p + n]) for p, n in zip(places, sizes))
    return bytes(data)


def save(case, writer):
    scene = bpy.context.scene
    if scene.view_settings.view_transform != "AgX":
        raise RuntimeError("the scene is not as Blender starts: %s" % scene.view_settings.view_transform)
    image = picture(case["picture"], case.get("gain", 1))
    try:
        # The scorer puts the modes it goes through beside the props.
        props = {**case.get("props", {}), **{k: case[k] for k in ("display", "look") if k in case}}
        apply(scene, props, case.get("points"))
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
                out["file"] = items.values(np.frombuffer(parts(data), dtype=np.uint8), writer, kind="u8")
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
            "about": items.text([image.colorspace_settings.name, "float" if image.is_float else "byte", image.alpha_mode]),
        }
    finally:
        bpy.data.images.remove(image)


def compositor():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "compositor", "oracle.py")
    spec = importlib.util.spec_from_file_location("compositor_oracle", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def render_file(case, writer):
    return compositor().render_file(case, writer)


def read_layers(case, writer):
    return compositor().read_layers(case, writer)
