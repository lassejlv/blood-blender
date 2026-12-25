# SPDX-License-Identifier: GPL-3.0-or-later
"""Images: made and loaded by scripts."""
import os

from .data import new_block


def create(name, width, height, alpha, float_buffer, is_data, tiled):
    image = new_block("IMAGE", name)
    return image


def load(collection, path, check_existing):
    import bpy
    full = bpy.path.abspath(path)
    if check_existing:
        for i in collection:
            if bpy.path.abspath(i.filepath) == full:
                return i
    if not os.path.isfile(full):
        raise RuntimeError("Error: Cannot read '%s': No such file or directory\n" % path)
    image = new_block("IMAGE", os.path.basename(full))
    image.filepath = path
    return image
