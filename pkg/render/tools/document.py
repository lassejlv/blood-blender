# SPDX-License-Identifier: GPL-3.0-or-later
"""Render the document in document_tests.blood with Blender 5.3.1."""
import sys
from pathlib import Path
import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "trace/tools"))
import export as x


def build():
    s = x.reset(width=32, height=24, samples=16)
    s.cycles.sampling_pattern = "BLUE_NOISE"
    s.cycles.seed = 7
    s.cycles.blur_glossy = 1
    s.view_settings.view_transform = "Standard"
    s.render.dither_intensity = 0
    s.world = x.world((0.1, 0.2, 0.4), 0.75)
    cam = x.add_camera((0, 0, 6), (0, 0, 0))
    cam.rotation_euler = (0, 0, 0)
    x.add("plane", x.diffuse((0.48, 0.45, 0.35)), size=3.6)
    parent = bpy.data.objects.new("Parent", None)
    s.collection.objects.link(parent)
    parent.location = (-0.55, 0.25, 0)
    cube = x.add("cube", x.diffuse((0.2, 0.6, 0.9)), at=(0, 0, 0.55), turn=(0, 0, 0.3), size=1.1)
    cube.parent = parent
    other = bpy.data.objects.new("Instance", cube.data)
    other.location = (0.78, -0.26, 0.4)
    other.scale = (0.62, 0.62, 0.62)
    s.collection.objects.link(other)
    x.add_light("POINT", 165, at=(-1.2, -1.6, 3), shadow_soft_size=0.3)
    x.add("plane", x.emission((1, 0, 0)), at=(0, 0, 2), size=6).hide_render = True
    return s


def variant(s, case):
    key = case["feature"]
    lamp = next(o for o in s.objects if o.type == "LIGHT")
    floor = next(o for o in s.objects if o.name == "Plane")
    cube = s.objects["Cube"]
    if key.startswith("camera."):
        s.camera.data.type = key.split(".")[-1]
        if key == "camera.PERSP":
            s.camera.data.lens = 38
        if key == "camera.PANO":
            s.camera.data.panorama_type = case["props"]["panorama_type"]
    if key.startswith("light."):
        kind = key.split(".")[-1]
        lamp.data.type = kind
        lamp.data.energy = 2.5 if kind == "SUN" else 110
        if kind == "SPOT":
            lamp.data.spot_size = 1.35
            lamp.data.spot_blend = 0.45
        if kind == "AREA":
            lamp.data.size = 1.25
    if key.startswith("setting.render."):
        prop = key.split(".")[-1]
        setattr(s.render, prop, case["props"][prop])
    if key == "setting.layer.samples":
        s.view_layers[0].samples = case["props"]["samples"]
    if key == "setting.cycles.use_layer_samples":
        s.view_layers[0].samples = case["layer_samples"]
        s.cycles.use_layer_samples = case["props"]["use_layer_samples"]
    if key == "op.render.swap_dimensions":
        bpy.ops.render.swap_dimensions()
    if key == "setting.layer.use_pass_object_index":
        cube.pass_index = 17
    if key == "setting.layer.use_pass_material_index":
        cube.data.materials[0].pass_index = 13
    if key == "setting.cycles_layer.use_pass_shadow_catcher":
        floor.is_shadow_catcher = True
    if key == "setting.layer.use_pass_emit":
        cube.data.materials[0] = x.emission((0.4, 0.3, 0.15))
    if "glossy" in key:
        cube.data.materials[0] = x.mirror((0.85, 0.64, 0.48))
    if "transmission" in key:
        def clear(t, out):
            b = x.node(t, "ShaderNodeBsdfGlass", Color=(0.91, 0.75, 0.65, 1), Roughness=0.0, IOR=1.45)
            b.distribution = "GGX"
            t.links.new(b.outputs[0], out.inputs["Surface"])
        cube.data.materials[0] = x.new_material("clear", "diffuse 0 0 0", clear)
    if key.startswith(("setting.layer.use_pass_", "setting.cycles_layer.")):
        target = s.view_layers[0].cycles if key.startswith("setting.cycles_layer.") else s.view_layers[0]
        setattr(target, key.split(".")[-1], True)


def check(case, writer):
    import items
    import numpy as np
    import tempfile
    s = build()
    key = case["feature"]
    if key == "op.render.render":
        with tempfile.TemporaryDirectory() as folder:
            s.render.filepath = str(Path(folder) / "render.png")
            s.render.image_settings.file_format = "PNG"
            s.render.image_settings.color_depth = "8"
            bpy.ops.render.render(write_still=True)
            import OpenImageIO as oiio
            inp = oiio.ImageInput.open(s.render.filepath)
            out = inp.read_image(oiio.FLOAT)[::-1]
            inp.close()
            return {"Render Result": items.image(out.ravel().tolist(), out.shape[1], out.shape[0], 4, writer)}
    before, _ = x.render()
    variant(s, case)
    passes, _ = x.render()
    result = {n: items.image(a.ravel().tolist(), a.shape[1], a.shape[0], a.shape[2], writer) for n, a in passes.items()}
    changed = any(not np.array_equal(before.get(n), a) for n, a in passes.items())
    return {"out": result, "changed": changed}


if __name__ == "__main__":
    s = build()
    folder = HERE.parent / "fixtures/document"
    folder.mkdir(exist_ok=True)
    passes, _ = x.render()
    passes["Combined"].astype("<f4").tofile(folder / "cycles.f32")
    s.render.image_settings.media_type = "IMAGE"
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_depth = "8"
    bpy.data.images["Render Result"].save_render(str(folder / "cycles.png"))
