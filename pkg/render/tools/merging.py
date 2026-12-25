# SPDX-License-Identifier: GPL-3.0-or-later
"""Merge two renders that Blender made, kept as base64 in inputs/. merging.blood reads the same files.

Make them again with: blender -b --python tools/merging.py -- make"""
import base64
from pathlib import Path
import sys
import tempfile

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
VOLATILE = ("cycles.", "RenderTime")


def make():
    import document
    s = document.build()
    layer = s.view_layers[0]
    layer.use_pass_z = layer.use_pass_normal = layer.use_pass_object_index = True
    s.objects["Cube"].pass_index = 3
    r = s.render
    r.resolution_x, r.resolution_y = 12, 9
    r.image_settings.media_type = "MULTI_LAYER_IMAGE"
    r.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    r.image_settings.exr_codec = "ZIP"
    # Otherwise each pass is a part of its own, and Cycles merges the first one only.
    r.image_settings.use_exr_interleave = True
    for name, samples, seed, depth, counted in (("a", 4, 1, "16", False), ("b", 12, 2, "16", False), ("c", 64, 3, "32", True), ("d", 40, 4, "32", True)):
        s.cycles.samples, s.cycles.seed = samples, seed
        s.cycles.use_adaptive_sampling, s.cycles.adaptive_threshold, s.cycles.adaptive_min_samples = counted, 0.2, 4
        layer.cycles.pass_debug_sample_count = counted
        r.image_settings.color_depth = depth
        with tempfile.TemporaryDirectory() as folder:
            r.filepath = str(Path(folder) / "m.exr")
            bpy.ops.render.render(write_still=True)
            (HERE.parent / "inputs" / f"merge_{name}.b64").write_text(base64.b64encode(Path(r.filepath).read_bytes()).decode())


def read(path):
    import OpenImageIO as oiio
    f = oiio.ImageInput.open(str(path))
    spec = f.spec()
    pixels = f.read_image(oiio.FLOAT)
    out = {n: pixels[:, :, i] for i, n in enumerate(spec.channelnames)}
    about = sorted(f"{a.name}={a.value}" for a in spec.extra_attribs if a.name.startswith(VOLATILE))
    kinds = [f"{n} {f}" for n, f in zip(spec.channelnames, spec.channelformats or [spec.format] * len(spec.channelnames))]
    f.close()
    return out, about, sorted(kinds)


def check(case, writer):
    import items
    with tempfile.TemporaryDirectory() as folder:
        paths = []
        for word in ("first", "second"):
            path = Path(folder) / f"{word}.exr"
            path.write_bytes(base64.b64decode(Path(case[word]).read_text()))
            paths.append(str(path))
        done = str(Path(folder) / "done.exr")
        bpy.ops.cycles.merge_images(input_filepath1=paths[0], input_filepath2=paths[1], output_filepath=done)
        before, _, _ = read(paths[0])
        planes, about, kinds = read(done)
        out = {n: items.image(a.ravel().tolist(), a.shape[1], a.shape[0], 1, writer) for n, a in planes.items()}
        out["About"] = items.text(about)
        out["Channels"] = items.text(kinds)
        return {"changed": any(n not in before or (before[n] != a).any() for n, a in planes.items()), "out": out}


if "make" in sys.argv:
    make()
