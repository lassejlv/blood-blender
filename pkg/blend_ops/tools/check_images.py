# SPDX-License-Identifier: GPL-3.0-or-later
"""Images in files, checked with the real Blender. check.sh calls it.

    blender -b --factory-startup -P check_images.py -- make FILE     a file with images of every kind
    blender -b FILE -P check_images.py -- tell JSON                  what Blender sees in a file
    python3 check_images.py same ONE OTHER                           where two of those differ
"""
import json
import sys

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]


def make(path):
    import os
    import tempfile
    import bpy

    def picture(name, w, h, float_=False, alpha=True, pack=True, space=None):
        im = bpy.data.images.new(name, w, h, alpha=alpha, float_buffer=float_)
        if space:
            im.colorspace_settings.name = space
        px = []
        for y in range(h):
            for x in range(w):
                px += [(x * 7 + y * 3) % 256 / 255 * (3 if float_ else 1), (x * x + y * 5) % 256 / 255, (x ^ y) * 3 % 256 / 255, (x * 11 + y * 13) % 256 / 255 if alpha else 1]
        im.pixels = px
        if pack:
            im.pack()
        im.use_fake_user = True
        return im

    picture("Bytes", 37, 21)
    picture("Solid", 16, 9, alpha=False)
    picture("Floats", 23, 17, float_=True)
    picture("Data", 8, 8, space="Non-Color").alpha_mode = "CHANNEL_PACKED"
    made = bpy.data.images.new("Made", 32, 16, alpha=True)
    made.generated_type, made.generated_color, made.use_fake_user = "COLOR_GRID", (0.1, 0.2, 0.3, 0.4), True
    folder = tempfile.mkdtemp()
    for kind, end in (("JPEG", "jpg"), ("TARGA", "tga"), ("OPEN_EXR", "exr")):
        source = picture("source", 24, 24, pack=False, alpha=False, float_=kind == "OPEN_EXR")
        source.file_format = kind
        source.filepath_raw = os.path.join(folder, "x." + end)
        source.save()
        bpy.data.images.remove(source)
        im = bpy.data.images.load(os.path.join(folder, "x." + end))
        im.name, im.use_fake_user = kind, True
        im.pack()
    away = bpy.data.images.new("Away", 4, 4)
    away.source, away.filepath, away.use_fake_user = "FILE", "//textures/away.png", True
    away.use_view_as_render, away.seam_margin, away.display_aspect = True, 3, (2, 1)
    ma = bpy.data.materials.new("Skin")
    ma.use_fake_user = True
    ma.use_nodes = True
    node = ma.node_tree.nodes.new("ShaderNodeTexImage")
    node.name, node.image = "Picture", bpy.data.images["Bytes"]
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=False)


def tell(path):
    import bpy
    out = {}
    for im in bpy.data.images:
        if im.source == "VIEWER":
            continue
        packed = im.packed_file
        out[im.name] = {
            "size": list(im.size), "pixels": [float("%.6g" % x) for x in im.pixels], "is_float": im.is_float, "source": im.source, "type": im.type,
            "filepath": im.filepath, "space": im.colorspace_settings.name, "alpha": im.alpha_mode, "packed": packed.size if packed else 0,
            "packed files": len(im.packed_files), "aspect": list(im.display_aspect), "seam": im.seam_margin, "view": im.use_view_as_render, "user": im.use_fake_user,
            "made": [im.generated_type, im.generated_width, im.generated_height, im.use_generated_float, [round(x, 6) for x in im.generated_color]],
            "tiles": [t.number for t in im.tiles],
        }
    out["nodes"] = {f"{m.name}.{n.name}": n.image.name if n.image else None for m in bpy.data.materials if m.node_tree for n in m.node_tree.nodes if n.type == "TEX_IMAGE"}
    with open(path, "w") as f:
        json.dump(out, f)


def same(one, other):
    """Of an image that was packed again, the file and what it needs to be read may be different, but not the pixels."""
    a, b = json.load(open(one)), json.load(open(other))
    for name in sorted({*a, *b}):
        for key in sorted({*a.get(name, {}), *b.get(name, {})}):
            x, y = a.get(name, {}).get(key), b.get(name, {}).get(key)
            if x != y:
                print(f"{name}.{key}: {str(x)[:60]} and {str(y)[:60]}" if key != "pixels" else f"{name}: pixels differ")


{"make": make, "tell": tell, "same": same}[ARGS[0]](*ARGS[1:])
