# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare imbuf's Non-Color readers and writers using Blender 5.3.1."""
import os
import tempfile

import bpy
import items
import numpy as np


def check(case, writer):
    kind = case["feature"].split(".")[-1]
    if case["direction"] == "read":
        return {"pixels": items.image_file(case["file"], writer)}

    props = case["props"]
    w, h = 18, 7
    i = np.arange(w * h * 4)
    a = ((i * 47 + i // 13) % 256).astype(np.float32) / 255
    image = bpy.data.images.new("pattern", w, h, alpha=True, float_buffer=False)
    try:
        image.colorspace_settings.name = "Non-Color"
        image.alpha_mode = "CHANNEL_PACKED"
        image.pixels.foreach_set(a)
        image.update()
        settings = bpy.context.scene.render.image_settings
        settings.media_type = "IMAGE"
        settings.color_management = "OVERRIDE"
        settings.file_format = kind
        settings.color_mode = props["color_mode"]
        if "color_depth" in props:
            settings.color_depth = props["color_depth"]
        settings.use_cineon_log = False
        settings.linear_colorspace_settings.name = "Non-Color"
        settings.view_settings.view_transform = "Raw"
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "pattern" + bpy.context.scene.render.file_extension)
            image.save_render(path, scene=bpy.context.scene)
            with open(path, "rb") as f:
                data = bytearray(f.read())
        if kind == "CINEON":
            data[32:156] = bytes(124)
        if kind == "DPX":
            start = data.index(b"/")
            end = data.index(b"\0", start)
            data[start:end] = bytes(end - start)
        return {"file": items.values(np.frombuffer(data, dtype=np.uint8), writer, kind="u8")}
    finally:
        bpy.data.images.remove(image)
