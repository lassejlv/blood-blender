# SPDX-License-Identifier: GPL-3.0-or-later
"""Evaluates shader nodes in the real Cycles, one independent case per pixel.

A mesh of N x N quads fills an orthographic camera, one quad per pixel. Every input of the node
under test is a face attribute, so each pixel sees its own exact input values, and AOV passes
bring the outputs back as 32-bit floats. One sample, no filtering across faces.

Run the scripts that use it with: ~/blender/blender --background --python FILE.py
"""
import os
import struct
import tempfile

import bpy
import numpy as np
import OpenImageIO as oiio

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    c = s.cycles
    c.device = "CPU"
    c.samples = 1
    c.use_adaptive_sampling = False
    c.use_denoising = False
    c.pixel_filter_type = "BOX"
    c.filter_width = 0.01
    c.sample_clamp_direct = 0
    c.sample_clamp_indirect = 0
    s.render.use_persistent_data = False
    s.display_settings.display_device = "sRGB"
    s.view_settings.view_transform = "Raw"
    s.render.film_transparent = False
    w = bpy.data.worlds.new("w")
    s.world = w
    return s


def quad_mesh(n, columns):
    """n x n unit quads in the XY plane, with face attributes from `columns`."""
    x, y = np.meshgrid(np.arange(n), np.arange(n))
    x = x.ravel().astype(np.float32)
    y = y.ravel().astype(np.float32)
    co = np.stack([np.stack([x + dx, y + dy, np.zeros_like(x)], 1) for dx, dy in ((0, 0), (1, 0), (1, 1), (0, 1))], 1)
    me = bpy.data.meshes.new("quads")
    f = n * n
    me.from_pydata(co.reshape(-1, 3).tolist(), [], np.arange(f * 4).reshape(f, 4).tolist())
    add_attributes(me, f, columns)
    return me


def add_attributes(me, f, columns):
    for name, v in columns.items():
        v = np.asarray(v, dtype=np.float32)
        full = np.zeros((f,) + v.shape[1:], np.float32)
        full[: len(v)] = v
        if v.ndim == 1:
            me.attributes.new(name, "FLOAT", "FACE").data.foreach_set("value", full)
        else:
            me.attributes.new(name, "FLOAT_VECTOR", "FACE").data.foreach_set("vector", full.ravel())


class Builder:
    """A material under construction. `attr(name)` is the socket that carries a column."""

    def __init__(self, name="m"):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.nt = self.mat.node_tree
        self.nt.nodes.clear()
        self.columns = {}
        self.sockets = {}

    def attr(self, name):
        if name not in self.sockets:
            a = self.nt.nodes.new("ShaderNodeAttribute")
            a.attribute_name = name
            self.sockets[name] = a.outputs["Fac"] if self.columns[name].ndim == 1 else a.outputs["Vector"]
        return self.sockets[name]

    def node(self, idname, props=None, inputs=None):
        """Adds a node; `inputs` maps a socket identifier to a constant, a column name or a socket."""
        n = self.nt.nodes.new(idname)
        for k, v in (props or {}).items():
            setattr(n, k, v)
        for k, v in (inputs or {}).items():
            sock = next(s for s in n.inputs if s.identifier == k or s.name == k and s.enabled)
            if isinstance(v, str):
                v = self.attr(v)
            if isinstance(v, bpy.types.NodeSocket):
                self.nt.links.new(v, sock)
            else:
                sock.default_value = v
        return n

    def aov(self, name, socket):
        o = self.nt.nodes.new("ShaderNodeOutputAOV")
        o.aov_name = name
        vector = socket.type in {"RGBA", "VECTOR"}
        self.nt.links.new(socket, o.inputs["Color" if vector else "Value"])
        a = bpy.context.view_layer.aovs.add()
        a.name = name
        a.type = "COLOR" if vector else "VALUE"
        return 3 if vector else 1


def render_layers(scene):
    """Renders and returns {pass name: array (h, w, channels)}, bottom row first."""
    path = os.path.join(tempfile.mkdtemp(), "o.exr")
    im = scene.render.image_settings
    im.media_type = "MULTI_LAYER_IMAGE"
    im.file_format = "OPEN_EXR_MULTILAYER"
    im.color_depth = "32"
    im.exr_codec = "NONE"
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    inp = oiio.ImageInput.open(path)
    out = {}
    part = 0
    while inp.seek_subimage(part, 0):
        spec = inp.spec()
        px = inp.read_image(part, 0, 0, spec.nchannels, "float").reshape(spec.height, spec.width, -1)[::-1]
        for i, ch in enumerate(spec.channelnames):
            names = ch.split(".")
            key = names[-2] if len(names) > 1 else spec.getattribute("name") or "Combined"
            out.setdefault(key.split(".")[-1], []).append((names[-1], px[:, :, i]))
        part += 1
    order = "RGBAXYZV"
    return {k: np.stack([c for _, c in sorted(v, key=lambda e: order.index(e[0]) if e[0] in order else 99)], -1) for k, v in out.items()}


def ortho_camera(scene, n):
    cam = bpy.data.cameras.new("c")
    cam.type = "ORTHO"
    cam.ortho_scale = n
    ob = bpy.data.objects.new("c", cam)
    ob.location = (n / 2, n / 2, 10)
    scene.collection.objects.link(ob)
    scene.camera = ob
    scene.render.resolution_x = scene.render.resolution_y = n
    scene.render.resolution_percentage = 100


def evaluate(columns, build):
    """`columns`: {name: (n,) or (n, 3) array}. `build(b)` returns the output sockets.

    Returns (inputs, outputs): the inputs as Cycles saw them, because interpolating a face
    attribute can move the last bit, and an (n, total output channels) array."""
    columns = {k: np.asarray(v, np.float32) for k, v in columns.items()}
    count = len(next(iter(columns.values())))
    n = max(int(np.ceil(np.sqrt(count))), 4)
    s = reset()
    b = Builder()
    b.columns = columns
    outs = [b.attr(k) for k in columns] + list(build(b))
    widths = [b.aov("o%02d" % i, o) for i, o in enumerate(outs)]
    e = b.nt.nodes.new("ShaderNodeEmission")
    m = b.nt.nodes.new("ShaderNodeOutputMaterial")
    b.nt.links.new(e.outputs[0], m.inputs["Surface"])
    me = quad_mesh(n, columns)
    me.materials.append(b.mat)
    ob = bpy.data.objects.new("q", me)
    s.collection.objects.link(ob)
    ortho_camera(s, n)
    layers = render_layers(s)
    res = []
    for i, w in enumerate(widths):
        res.append(layers["o%02d" % i].reshape(n * n, -1)[:count, :w])
    k = len(columns)
    return np.concatenate(res[:k], 1), np.concatenate(res[k:], 1)


def save(name, *columns):
    """Writes the columns side by side as a table: 'SHTB', rows, columns, then f32 rows."""
    cols = [np.asarray(c, np.float32) for c in columns]
    t = np.concatenate([c.reshape(len(c), -1) for c in cols], 1).astype("<f4")
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, name + ".tab"), "wb") as f:
        f.write(b"SHTB" + struct.pack("<II", *t.shape))
        f.write(t.tobytes())
    print("saved", name, t.shape, "nan" if not np.isfinite(t).all() else "")
