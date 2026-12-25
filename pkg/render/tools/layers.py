# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare the EXR file of a render with three view layers, of which some are turned off.

Without a window Blender takes no notice of render.use_single_layer and of the operator's layer."""
from pathlib import Path
import sys
import tempfile

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import document
import merging

NAMES = ("ViewLayer", "Floor", "Quick")


def build():
    s = document.build()
    shapes = bpy.data.collections.new("Shapes")
    s.collection.children.link(shapes)
    for name in ("Cube", "Instance"):
        s.collection.objects.unlink(s.objects[name])
        shapes.objects.link(bpy.data.objects[name])
    for name in NAMES[1:]:
        s.view_layers.new(name)
    first, floor, quick = s.view_layers
    first.use_pass_normal = True
    floor.layer_collection.children["Shapes"].exclude = True
    floor.use_pass_z = floor.use_pass_diffuse_color = True
    quick.samples = 4
    quick.use_pass_object_index = True
    return s


def save(s):
    with tempfile.TemporaryDirectory() as folder:
        s.render.filepath = str(Path(folder) / "picture.exr")
        bpy.ops.render.render(write_still=True)
        return merging.read(s.render.filepath)


def check(case, writer):
    import items
    s = build()
    i = s.render.image_settings
    if case.get("format", "OPEN_EXR_MULTILAYER") == "OPEN_EXR_MULTILAYER":
        i.media_type = "MULTI_LAYER_IMAGE"
    i.file_format = case.get("format", "OPEN_EXR_MULTILAYER")
    i.color_depth, i.exr_codec, i.use_exr_interleave = "32", "ZIP", True
    before, _, _ = save(s)
    for k in case.get("off", []):
        s.view_layers[k].use = False
    planes, about, kinds = save(s)
    out = {n: items.image(a.ravel().tolist(), a.shape[1], a.shape[0], 1, writer) for n, a in planes.items()}
    out["About"] = items.text([a for a in about if a.startswith("cycles.") and ".samples=" in a])
    out["Channels"] = items.text(kinds)
    return {"changed": before.keys() != planes.keys() or any((before[n] != a).any() for n, a in planes.items()), "out": out}
