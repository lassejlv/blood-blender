# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/intern/bpy_utils_previews.cc.
"""Previews of images that scripts load."""
_loaded = {}


def new(name):
    from .rna import class_of, make, struct
    if name not in _loaded:
        _loaded[name] = make(class_of(struct("ImagePreview")), 0, "", {"icon_id": 1000 + len(_loaded) + 1})
    return _loaded[name]


def load(name, filepath, filetype, force_reload=False):
    kinds = {"IMAGE", "MOVIE", "BLEND", "FONT", "OBJECT_IO"}
    if filetype not in kinds:
        raise ValueError("load: invalid '%s' filetype, only 'IMAGE', 'MOVIE', 'BLEND', 'FONT', 'OBJECT_IO' are supported" % filetype)
    p = new(name)
    p._data["_file"] = filepath
    return p


def release(name):
    _loaded.pop(name, None)
