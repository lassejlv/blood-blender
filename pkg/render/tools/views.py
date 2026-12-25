# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare the EXR files of a render with several views. views.blood does the same."""
from pathlib import Path
import sys
import tempfile

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import document
import merging


def build(case):
    s = document.build()
    s.camera.name = case.get("camera", "Camera")
    s.camera.location.z = 4.5
    s.camera.data.type = case.get("type", "PERSP")
    s.camera.data.shift_x = 0.05
    for name, place, lens in case.get("cameras", []):
        ob = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        ob.location, ob.data.lens = place, lens
        s.collection.objects.link(ob)
    if case.get("second"):
        s.view_layers[0].use_pass_normal = True
        s.view_layers.new("Second").use_pass_z = True
    s.view_layers[0].use_pass_vector = case.get("vector", False)
    r = s.render
    for name, suffix in case.get("views", []):
        v = r.views.new(name)
        v.file_suffix = v.camera_suffix = suffix
    for name in case.get("off", []):
        r.views[name].use = False
    i = r.image_settings
    layers = case.get("layers", True)
    if layers:
        i.media_type = "MULTI_LAYER_IMAGE"
    i.file_format = "OPEN_EXR_MULTILAYER" if layers else "OPEN_EXR"
    i.color_depth, i.exr_codec, i.use_exr_interleave = "32", "ZIP", True
    return s


def save(s, case):
    files = {}
    with tempfile.TemporaryDirectory() as folder:
        s.render.filepath = str(Path(folder) / "picture.exr")
        if s.render.use_multiview:
            s.render.image_settings.views_format = case.get("files", "MULTIVIEW")
        if "frames" in case:
            s.render.filepath = str(Path(folder) / "picture_#")
            s.frame_start, s.frame_end = 1, case["frames"]
            bpy.ops.render.render(animation=True)
        else:
            bpy.ops.render.render(write_still=True)
        for p in sorted(Path(folder).iterdir()):
            files[p.name] = merging.read(str(p))
    return files


def check(case, writer):
    import items
    s = build(case)
    prop = case["feature"].rsplit(".", 1)[1]
    s.render.use_multiview = prop != "use_multiview"
    before = save(s, case)
    s.render.use_multiview = True
    s.render.views_format = case.get("props", {}).get("views_format", "STEREO_3D")
    out, changed = {}, False
    files = save(s, case)
    for name, (planes, about, kinds) in files.items():
        old = before.get(name, ({},))[0]
        changed |= old.keys() != planes.keys() or any((old[n] != a).any() for n, a in planes.items())
        for n, a in planes.items():
            out[f"{name}/{n}"] = items.image(a.ravel().tolist(), a.shape[1], a.shape[0], 1, writer)
        out[f"{name}/Channels"] = items.text(kinds)
    out["Files"] = items.text(list(files))
    return {"changed": changed, "out": out}
