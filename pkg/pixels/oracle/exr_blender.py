# SPDX-License-Identifier: GPL-3.0-or-later
"""How Blender 5.3.1 reads and writes OpenEXR: the fixtures of pkg/pixels/exr/blender_tests.blood.

    ~/blender/blender --background --factory-startup --python-exit-code 1 --python exr_blender.py

fixtures/exr_blender/ gets the files, and expected.txt what Blender made of them:

    image FILE W H HASH            the pixels of bpy.types.Image, RGBA floats, bottom row first
    refused FILE                   Blender does not load the file
    layers FILE NAME|NAME          the layers of the Image node, in order
    views FILE NAME|NAME
    pass FILE LAYER VIEW NAME C    a pass with its number of channels, in the order of the sockets
    pixels FILE LAYER VIEW NAME HASH   the values that pass gives, RGBA floats, bottom row first"""
import os
import re
import shutil
import sys

import bpy
import numpy as np
import OpenEXR

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import comp

OUT = os.path.join(HERE, "..", "fixtures", "exr_blender")
lines = []


def fnv(a):
    h = 0xCBF29CE484222325
    for b in np.ascontiguousarray(a, "<f4").tobytes():
        h = (h ^ b) * 0x100000001B3 & (1 << 64) - 1
    return "%016x" % h


def path(name):
    return os.path.join(OUT, name + ".exr")


def renders():
    """Two layers, two views, every kind of pass, as one file with and without parts."""
    s = bpy.context.scene
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 20, 14, 100
    s.render.engine, s.cycles.samples = "CYCLES", 1
    s.render.ppm_factor, s.render.ppm_base = 100, 0.0254
    v = s.view_layers[0]
    v.use_pass_z = v.use_pass_normal = v.use_pass_uv = v.use_pass_vector = v.use_pass_diffuse_color = True
    v.use_pass_cryptomatte_object = v.use_pass_object_index = True
    s.view_layers.new("Second")
    s.render.use_multiview = True
    f = s.render.image_settings
    f.media_type, f.file_format, f.views_format = "MULTI_LAYER_IMAGE", "OPEN_EXR_MULTILAYER", "MULTIVIEW"
    bpy.ops.render.render()
    result = bpy.data.images["Render Result"]
    tmp = path("tmp")
    try:
        result.save_render(tmp)  # the first save after a render still writes a file for each view
    except RuntimeError:
        pass
    for f_ in os.listdir(OUT):
        if f_.startswith("tmp"):
            os.remove(os.path.join(OUT, f_))
    for name, depth, codec, parts in [
        ("render_32_parts", "32", "ZIP", True), ("render_32", "32", "ZIP", False), ("render_16_parts", "16", "ZIP", True),
        ("render_16", "16", "PIZ", False), ("render_16_parts_dwaa", "16", "DWAA", True), ("render_16_dwab", "16", "DWAB", False),
    ]:
        f.color_depth, f.exr_codec, f.use_exr_interleave, f.quality = depth, codec, not parts, 70
        result.save_render(path(name))
    s.render.use_multiview = False


def images():
    """Single images with values that do not fit a half, saved by Blender."""
    s = bpy.context.scene
    rng = np.random.default_rng(5)
    a = rng.uniform(0, 2, (9, 13, 4)).astype(np.float32)
    a[0, 0] = (np.inf, -np.inf, np.nan, 1)
    a[1, :4, 0] = (1e9, -1e9, 65519, 65520)
    a[2, :4, 1] = (1e-8, 5.96e-8, 3e-5, 6.1e-5)
    img = bpy.data.images.new("odd", 13, 9, float_buffer=True, alpha=True)
    img.pixels.foreach_set(a.ravel())
    img.update()
    a.tofile(os.path.join(OUT, "image_source.f32"))
    b = bpy.data.images.new("bytes", 16, 16, float_buffer=False, alpha=True)
    ramp = np.arange(256)
    c = np.stack([ramp, ramp[::-1], (ramp * 7) % 256, (ramp * 3) % 256], -1).astype(np.uint8)
    b.pixels.foreach_set((c / 255).astype(np.float32).ravel())
    b.update()
    c.tofile(os.path.join(OUT, "bytes_source.u8"))
    f = s.render.image_settings
    f.media_type, f.file_format, f.quality = "IMAGE", "OPEN_EXR", 90
    for name, image, depth, mode, codec in [
        ("image_half", img, "16", "RGBA", "ZIP"), ("image_float", img, "32", "RGBA", "PIZ"), ("image_rgb", img, "16", "RGB", "ZIPS"),
        ("image_dwaa", img, "16", "RGBA", "DWAA"), ("image_dwab", img, "16", "RGBA", "DWAB"),
    ]:
        f.color_depth, f.color_mode, f.exr_codec = depth, mode, codec
        image.save_render(path(name), scene=s)
    # Only a plain save hands the bytes themselves to the OpenEXR writer.
    b.filepath_raw, b.file_format = path("image_bytes"), "OPEN_EXR"
    b.save()


def crafted():
    """Channel names from other programs, written by OpenEXR's own module."""
    rng = np.random.default_rng(9)

    def ch(names, t=np.float32):
        return {n: rng.uniform(0, 1, (6, 8)).astype(t) for n in names}

    def part(name, names, **header):
        return OpenEXR.Part({"compression": OpenEXR.ZIP_COMPRESSION, "type": OpenEXR.scanlineimage, **header}, ch(names), name)

    one = {
        "xyz": ["X", "Y", "Z"], "xy": ["X", "Y"], "luma": ["Y"], "ycc": ["BY", "RY", "Y"], "words": ["red", "green", "blue", "alpha"],
        "Words": ["Red", "Green", "Blue"], "v": ["V", "A"], "rg": ["R", "G"], "other": ["density", "heat"], "lower": ["r", "g", "b"],
        "tail": ["B", "ExtraR", "G", "R"], "z": ["B", "G", "R", "Z"], "alpha": ["A"],
        "layer": ["R", "G", "B", "Glow.R", "Glow.G", "Glow.B", "Glow.A", "a.b.c.X", "a.b.c.Y", "a.b.c.Z", "a.b.c.W", "Z"],
        "pairs": ["l.NX", "l.NY", "l.NZ", "l.MQ", "motion.u", "motion.v", "m.s.U", "m.s.V", "m.s.A"],
        "bad": ["a..R", "b.", ".G", "x.R"], "depths": ["d.depth", "d.Alpha", "e.R", "e.G", "e.A", "f.R", "f.G", "f.B", "f.Q"],
        "long": ["a name for a layer that goes on for more than sixty three bytes in all.and a pass name too.R", "s.t.R"],
    }
    for n, names in one.items():
        OpenEXR.File({"compression": OpenEXR.ZIP_COMPRESSION, "type": OpenEXR.scanlineimage}, ch(names)).write(path("names_" + n))
    views = {"compression": OpenEXR.ZIP_COMPRESSION, "type": OpenEXR.scanlineimage, "multiView": ["left", "right"]}
    OpenEXR.File(views, ch(["R", "G", "B", "right.R", "right.G", "right.B", "glow.left.R", "glow.right.R", "mask.V"])).write(path("names_views"))
    OpenEXR.File([part("beauty", ["R", "G", "B", "A"]), part("fx.smoke", ["density", "fx.smoke.heat"]), part("Depth", ["Z"])]).write(path("names_parts"))
    OpenEXR.File([part("rgb.left", ["R", "G", "B"], view="left"), part("rgb-right", ["R", "G", "B"], view="right"), part("N.left", ["X", "Y", "Z"], view="left")]).write(path("names_part_views"))
    half = OpenEXR.File({"compression": OpenEXR.ZIP_COMPRESSION, "type": OpenEXR.scanlineimage, "dataWindow": ((2, 3), (9, 8)), "displayWindow": ((0, 0), (15, 11)), "xDensity": 300.0, "pixelAspectRatio": 1.5}, ch("RGBA", np.float16))
    half.write(path("names_window"))


def names_in(error):
    return re.findall(r"'([^']*)'", str(error).split("not found in", 1)[1])


def choices(node, prop):
    """The names of an enum that is filled in at run time, from the complaint about a wrong one."""
    try:
        setattr(node, prop, "\x01")
    except TypeError as e:
        return names_in(e)
    except AttributeError:
        return []
    return []


def read_back():
    for f in sorted(os.listdir(OUT)):
        if not f.endswith(".exr"):
            continue
        name = f[:-4]
        try:
            im = bpy.data.images.load(path(name))
        except RuntimeError:
            lines.append("refused %s" % name)
            continue
        w, h = im.size
        if im.type != "MULTILAYER" and w and len(im.pixels) == w * h * 4:
            a = np.empty(w * h * 4, np.float32)
            im.pixels.foreach_get(a)
            lines.append("image %s %d %d %s" % (name, w, h, fnv(a)))
            continue
        cases = comp.Cases()
        node = cases.tree.nodes.new("CompositorNodeImage")
        node.image = im
        layers = choices(node, "layer")
        views = [v for v in choices(node, "view") if v != "All"]
        lines.append("layers %s %s" % (name, "|".join(layers)))
        lines.append("views %s %s" % (name, "|".join(views)))
        wanted = []
        for layer in layers or [""]:
            for v in views or [""]:
                n = cases.tree.nodes.new("CompositorNodeImage")
                n.image = im
                if layer:
                    n.layer = layer
                if v:
                    n.view = v
                for o in n.outputs:
                    if not o.enabled or o.is_unavailable:
                        continue
                    lines.append("pass\t%s\t%s\t%s\t%s\t%s" % (name, layer, v, o.name, o.type))
                    if o.type in ("RGBA", "VALUE"):
                        wanted.append((layer, v, o.name))
                        cases.want("w%d" % len(wanted), o, "RGBA" if o.type == "RGBA" else "FLOAT")
        if wanted:
            got = cases.run("", save=False)
            for i, key in enumerate(wanted):
                lines.append("pixels\t%s\t%s\t%s\t%s\t%s" % (name, *key, fnv(got["w%d" % (i + 1)])))


shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT)
renders()
images()
crafted()
read_back()
with open(os.path.join(OUT, "expected.txt"), "w") as out:
    out.write("\n".join(lines) + "\n")
print(len(lines), "lines,", sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT)), "bytes")
