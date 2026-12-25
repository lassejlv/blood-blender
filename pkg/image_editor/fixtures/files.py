# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes files/: small images of every kind that the cases open.

    blender -b --factory-startup -P pkg/image_editor/fixtures/files.py
"""
import os

import bpy
import numpy

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "files")
W, H = 12, 7
scene = bpy.context.scene
scene.view_settings.view_transform = "Raw"
os.makedirs(HERE, exist_ok=True)


def make(name, kind, mode="RGBA", depth="8", deep=False):
    im = bpy.data.images.new(name, W, H, alpha=True, float_buffer=deep)
    i = numpy.arange(W * H * 4, dtype=numpy.int64)
    a = (i * i * 7 + i * 13) % 256 / 255
    if mode == "RGB":
        a[3::4] = 1
    if deep:
        a = a * 1.5
        a[3::4] = 1
    im.pixels.foreach_set(a.astype(numpy.float32))
    s = scene.render.image_settings
    s.file_format = kind
    s.color_mode = mode
    if depth != s.color_depth:
        s.color_depth = depth
    im.save_render(os.path.join(HERE, name), scene=scene)


make("clear.png", "PNG")
make("solid.png", "PNG", "RGB")
make("deep.png", "PNG", "RGBA", "16", True)
make("photo.jpg", "JPEG", "RGB")
make("old.tga", "TARGA")
make("raw.tga", "TARGA_RAW", "RGB")
make("page.bmp", "BMP", "RGB")
make("print.tif", "TIFF")
make("light.exr", "OPEN_EXR", "RGBA", "32", True)
make("sky.hdr", "HDR", "RGB", "32", True)
