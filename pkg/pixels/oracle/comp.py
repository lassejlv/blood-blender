# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs compositor node trees in the real Blender 5.3.1 (CPU, full precision) and returns the pixels.

    cases = Cases()
    img = cases.image(array)                       # an Image node holding the array, exactly
    n = cases.node("CompositorNodeBlur", {"Size": (8, 4)}, {"Image": img})
    cases.want("blur_8x4", n.outputs[0])           # fixtures/<folder>/blur_8x4.pxf
    cases.run("blur")

Run a script that uses it with: ~/blender/blender --background --factory-startup --python x.py"""
import os
import shutil
import tempfile

import bpy
import numpy as np
import OpenImageIO as oiio

import pxf


class Cases:
    def __init__(self):
        self.scene = bpy.context.scene
        self.scene.render.compositor_device = "CPU"
        self.scene.render.compositor_precision = "FULL"
        self.tree = bpy.data.node_groups.new("cases", "CompositorNodeTree")
        self.scene.compositing_node_group = self.tree
        self.dir = tempfile.mkdtemp(prefix="pixels-oracle-")
        self.file = self.tree.nodes.new("CompositorNodeOutputFile")
        self.file.directory = self.dir
        self.file.file_name = "case_"
        f = self.file.format
        f.media_type, f.file_format, f.color_depth, f.exr_codec = "IMAGE", "OPEN_EXR", "32", "ZIP"
        f.color_mode = "RGBA"
        self.names = []

    def image(self, a):
        """An Image node whose pixels are `a` (h, w, 4), bottom row first, passed on unchanged."""
        a = np.ascontiguousarray(a, dtype=np.float32)
        h, w, c = a.shape
        assert c == 4
        i = bpy.data.images.new("in", w, h, float_buffer=True, alpha=True)
        i.pixels.foreach_set(a.ravel())
        i.update()
        n = self.tree.nodes.new("CompositorNodeImage")
        n.image = i
        return n.outputs[0]

    def node(self, kind, values=None, links=None, props=None):
        """`values` sets sockets by name or index, `links` joins outputs to them, `props` sets attributes."""
        n = self.tree.nodes.new(kind)
        for k, v in (props or {}).items():
            setattr(n, k, v)
        for k, v in (values or {}).items():
            n.inputs[k].default_value = v
        for k, v in (links or {}).items():
            self.tree.links.new(v, n.inputs[k])
        return n

    def want(self, name, output, kind=None):
        """Record `output` as the fixture `name`. Floats, vectors and colours keep their own type."""
        kind = kind or {"VALUE": "FLOAT", "INT": "FLOAT", "BOOLEAN": "FLOAT", "VECTOR": "VECTOR"}.get(output.type, "RGBA")
        self.file.file_output_items.new(kind, "%04d" % len(self.names))
        self.tree.links.new(output, self.file.inputs[len(self.names)])
        self.names.append(name)

    def run(self, folder, save=True):
        bpy.ops.render.render()
        found = {}
        for f in os.listdir(self.dir):
            for i, name in enumerate(self.names):
                if f.startswith("case_%04d" % i):
                    a = oiio.ImageBuf(os.path.join(self.dir, f)).get_pixels(oiio.FLOAT)[::-1]
                    found[name] = a
        missing = [n for n in self.names if n not in found]
        assert not missing, "Blender wrote nothing for %s" % missing
        for name, a in found.items():
            print(name, a.shape, float(np.nanmin(a)), float(np.nanmax(a)))
            if save:
                pxf.save(os.path.join(folder, name), a)
        shutil.rmtree(self.dir)
        return found


def noise(w, h, seed=0, lo=0.0, hi=1.0, alpha=True):
    a = np.random.default_rng(seed).uniform(lo, hi, (h, w, 4)).astype(np.float32)
    if not alpha:
        a[..., 3] = 1
    return a
