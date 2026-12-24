# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared by the oracle scripts of the image file formats.

A pack holds many small files and what the real Blender 5.3.1 makes of each: zlib over a count, then for
each case the lengths of its name and file, flags (1 it loads, 2 it is a float image), width, height, the
resolution in pixels a metre, the name, the file, and four channels a pixel, bottom row first, as bytes or
as f32. The colour space is Non-Color, so nothing is converted and the alpha is left alone.

Run a script that uses it with: ~/blender/blender --background --factory-startup --python-exit-code 1 --python x.py"""
import os
import struct
import sys
import tempfile
import zlib

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures")
TMP = tempfile.mkdtemp(prefix="pixels-formats-")


def load(path):
    """(is_float, pixels (h, w, 4), pixels a metre) as Blender loads the file, or None."""
    try:
        i = bpy.data.images.load(path)
    except RuntimeError:
        return None
    try:
        i.colorspace_settings.name = "Non-Color"
        i.reload()
        w, h = i.size
        if w == 0 or h == 0 or not i.has_data and len(i.pixels) == 0:
            return None
        a = np.empty(len(i.pixels), np.float32)
        i.pixels.foreach_get(a)
        assert i.channels == 4
        return i.is_float, a.reshape(h, w, 4), tuple(i.resolution)
    finally:
        bpy.data.images.remove(i)


class Pack:
    def __init__(self, suffix):
        self.suffix = suffix
        self.out = []

    def add(self, name, data):
        path = os.path.join(TMP, name + self.suffix)
        with open(path, "wb") as f:
            f.write(data)
        r = load(path)
        head = struct.pack("<II", len(name), len(data))
        if r is None:
            print("%-28s Blender refuses it" % name)
            self.out.append(head + struct.pack("<IIIdd", 0, 0, 0, 0, 0) + name.encode() + bytes(data))
            return None
        is_float, a, ppm = r
        h, w, _ = a.shape
        if is_float:
            body = a.astype("<f4").tobytes()
        else:
            b = np.rint(a * 255)
            assert np.abs(b / 255 - a).max() < 1e-6
            body = b.astype(np.uint8).tobytes()
        print("%-28s %dx%d %s" % (name, w, h, "float" if is_float else "bytes"))
        flags = 1 | (2 if is_float else 0)
        self.out.append(head + struct.pack("<IIIdd", flags, w, h, *ppm) + name.encode() + bytes(data) + body)
        return a

    def save(self, name):
        path = os.path.join(FIXTURES, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(zlib.compress(struct.pack("<I", len(self.out)) + b"".join(self.out), 9))
        print(name, len(self.out), "cases,", os.path.getsize(path), "bytes")


def image(a, is_float, name="in"):
    """A Non-Color image datablock holding (h, w, 4) floats, bottom row first."""
    h, w, _ = a.shape
    i = bpy.data.images.new(name, w, h, alpha=True, float_buffer=is_float)
    i.colorspace_settings.name = "Non-Color"
    i.alpha_mode = "CHANNEL_PACKED"
    i.pixels.foreach_set(np.ascontiguousarray(a, np.float32).ravel())
    i.update()
    return i


def render_as(i, name, media="IMAGE", **settings):
    """The bytes Blender writes for an image with the given ImageFormatSettings and no colour conversion."""
    s = bpy.context.scene.render.image_settings
    s.media_type = media
    s.color_management = "OVERRIDE"
    s.file_format = settings.pop("file_format")
    for k, v in settings.items():
        setattr(s, k, v)
    s.linear_colorspace_settings.name = "Non-Color"
    s.view_settings.view_transform = "Raw"
    path = os.path.join(TMP, name)
    i.save_render(path, scene=bpy.context.scene)
    with open(path, "rb") as f:
        return f.read()


def noise(w, h, c=4, seed=1):
    return np.random.default_rng(seed).random((h, w, c)).astype(np.float32)


def blocks(w, h, c=4, seed=1):
    """Runs of equal pixels between noisy ones, so that every kind of run length packet appears."""
    r = np.random.default_rng(seed)
    a = np.zeros((h * w, c), np.float32)
    at = 0
    while at < h * w:
        n = int(r.choice([1, 1, 1, 2, 3, 4, 5, 9, 40, 140]))
        a[at:at + n] = r.integers(0, 256, c) / 255 if r.random() < 0.7 else r.integers(0, 256, (len(a[at:at + n]), c)) / 255
        at += n
    return a.reshape(h, w, c)


def put(name, data):
    path = os.path.join(FIXTURES, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
