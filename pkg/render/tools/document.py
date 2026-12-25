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


def setting_scene(s, key):
    lamp = next(o for o in s.objects if o.type == "LIGHT")
    if "cull" in key or key == "setting.render.use_simplify":
        camera = "camera_cull" in key
        switch = "use_camera_cull" if camera else "use_distance_cull"
        cube = s.objects["Cube"]
        s.render.use_simplify = key != "setting.render.use_simplify"
        setattr(cube.cycles, switch, not key.startswith("setting.cycles_object."))
        setattr(s.cycles, switch, key != f"setting.cycles.{switch}")
        if camera:
            cube.location = (3.5, -0.25, 1.85)
            lamp.location = (3.8, 0.0, 3.3)
        elif key != "setting.cycles.distance_cull_margin":
            s.cycles.distance_cull_margin = 4.0
    if key in {"setting.layer.use_pass_vector", "op.render.shutter_curve_preset", "setting.render.motion_blur_position", "setting.render.motion_blur_shutter", "setting.layer.use_motion_blur",
               "setting.cycles_object.motion_steps", "setting.cycles_object.use_motion_blur", "setting.render.frame_map_old", "setting.render.frame_map_new"}:
        cube = s.objects["Cube"]
        for frame, x_pos in ((1, -0.71), (3, 0.71)):
            cube.location.x = x_pos
            cube.keyframe_insert("location", index=0, frame=frame)
        s.render.use_motion_blur = "frame_map" not in key and key != "setting.layer.use_pass_vector"
        s.render.motion_blur_shutter = 1.5
        s.frame_set(2)
    if key in {"node.ShaderNodeOutputAOV", "setting.layer.active_aov_index"}:
        layer = s.view_layers[0]
        for name, kind in (("Tint", "COLOR"), ("Gain", "VALUE")):
            aov = layer.aovs.add()
            aov.name = name
            aov.type = kind
        layer.active_aov_index = 0
    if key == "setting.layer.active_lightgroup_index":
        layer = s.view_layers[0]
        layer.lightgroups.add(name="Lamp")
        layer.lightgroups.add(name="Daylight")
        layer.active_lightgroup_index = 0
        lamp.lightgroup = "Lamp"
        s.world.lightgroup = "Daylight"
    if key in {"setting.render.use_border", "setting.render.use_crop_to_border"}:
        s.render.border_min_x, s.render.border_max_x = 0.19, 0.79
        s.render.border_min_y, s.render.border_max_y = 0.26, 0.84
        s.render.use_border = key.endswith("crop_to_border")
        s.view_layers[0].use_pass_normal = True
    if key in {"setting.cycles.sample_offset", "setting.cycles.sample_subset_length", "setting.cycles.use_sample_subset"}:
        s.cycles.use_sample_subset = not key.endswith("use_sample_subset")
        s.cycles.sample_subset_length = 5
    if key == "setting.cycles.use_animated_seed":
        s.frame_set(19, subframe=0.25)
    if key == "setting.layer.pass_alpha_threshold":
        s.objects["Cube"].data.materials[0] = x.cutout((0.2, 0.6, 0.9), 0.35)
        s.view_layers[0].use_pass_uv = True
        s.view_layers[0].use_pass_normal = True
    if "cryptomatte" in key:
        floor = s.objects["Plane"]
        floor.name = "Floor"
        floor.data.materials[0].name = "Floor"
        s.objects["Cube"].data.materials[0].name = "Paint"
        if key.endswith("depth"):
            s.view_layers[0].use_pass_cryptomatte_object = True
    if key.startswith("setting.cycles_world.") or key == "setting.cycles_light.is_portal":
        tree = s.world.node_tree
        background = next(n for n in tree.nodes if n.type == "BACKGROUND")
        gradient = tree.nodes.new("ShaderNodeTexGradient")
        tree.links.new(gradient.outputs["Color"], background.inputs["Color"])
        s.world.cycles.sampling_method = "MANUAL"
        s.world.cycles.sample_map_resolution = 64
    if key == "setting.cycles_light.is_portal":
        lamp.data.type = "AREA"
        lamp.data.size = 1.5
    if key == "setting.cycles.light_sampling_threshold":
        s.cycles.use_light_tree = False
    if key in {"setting.cycles.fast_gi_method", "setting.cycles.ao_bounces_render"}:
        s.cycles.use_fast_gi = True
    if key in {"setting.cycles.use_fast_gi", "setting.cycles.fast_gi_method", "setting.cycles.ao_bounces_render"}:
        s.world.light_settings.ao_factor = 0.65
        s.world.light_settings.distance = 0.85
    if key.startswith("setting.cycles.film_transparent_") or key == "setting.cycles.transmission_bounces":
        def glass(t, out):
            n = x.node(t, "ShaderNodeBsdfGlass", Color=(0.91, 0.75, 0.65, 1), Roughness=0.07, IOR=1.45)
            n.distribution = "GGX"
            t.links.new(n.outputs[0], out.inputs["Surface"])
        s.objects["Cube"].data.materials[0] = x.new_material("glass", "diffuse 0 0 0", glass)
        if "film_transparent" in key:
            s.objects["Plane"].hide_render = True
            s.render.film_transparent = True
            s.cycles.film_transparent_glass = key.endswith("roughness")
    if key == "setting.cycles.blur_glossy":
        s.objects["Cube"].data.materials[0] = x.mirror((0.85, 0.64, 0.48))


def variant(s, case):
    key = case["feature"]
    lamp = next(o for o in s.objects if o.type == "LIGHT")
    floor = s.objects["Floor" if "cryptomatte" in key else "Plane"]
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
        if prop in {"frame_map_new", "frame_map_old"}:
            s.frame_set(2)
    if key.startswith("setting.cycles_object."):
        prop = key.split(".")[-1]
        setattr(cube.cycles, prop, case["props"][prop])
    if key == "setting.layer.use_motion_blur":
        s.view_layers[0].use_motion_blur = case["props"]["use_motion_blur"]
    if key.startswith(("setting.cycles_light.", "setting.cycles_world.", "setting.cycles.")):
        group, prop = key.split(".")[1:]
        target = {"cycles": s, "cycles_light": lamp.data, "cycles_world": s.world}[group]
        setattr(target.cycles, prop, case["props"][prop])
    if key == "setting.layer.samples":
        s.view_layers[0].samples = case["props"]["samples"]
    if key == "setting.layer.active_lightgroup_index":
        layer = s.view_layers[0]
        layer.active_lightgroup_index = case["props"]["active_lightgroup_index"]
        lamp.lightgroup = layer.active_lightgroup.name
    if key in {"node.ShaderNodeOutputAOV", "setting.layer.active_aov_index"}:
        layer = s.view_layers[0]
        t = cube.data.materials[0].node_tree
        if key == "setting.layer.active_aov_index":
            layer.active_aov_index = case["props"]["active_aov_index"]
            names = [layer.active_aov.name]
        else:
            names = ["Tint", "Gain"]
        for name in names:
            aov = t.nodes.new("ShaderNodeOutputAOV")
            aov.aov_name = name
            aov.inputs["Color"].default_value = (0.13, 0.42, 0.86, 1.0)
            aov.inputs["Value"].default_value = 0.31
    if key in {"setting.layer.use_sky", "setting.layer.use_solid", "setting.layer.pass_alpha_threshold"}:
        prop = key.split(".")[-1]
        setattr(s.view_layers[0], prop, case["props"][prop])
    if key == "setting.layer.pass_cryptomatte_depth":
        s.view_layers[0].pass_cryptomatte_depth = case["props"]["pass_cryptomatte_depth"]
    if key == "setting.cycles.use_layer_samples":
        s.view_layers[0].samples = case["layer_samples"]
        s.cycles.use_layer_samples = case["props"]["use_layer_samples"]
    if key == "op.render.swap_dimensions":
        bpy.ops.render.swap_dimensions()
    if key == "op.render.shutter_curve_preset":
        bpy.ops.render.shutter_curve_preset(shape=case["props"]["shape"])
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
    setting_scene(s, key)
    before, _ = x.render()
    variant(s, case)
    passes, _ = x.render()
    result = {}
    for n, a in passes.items():
        if n.startswith("Crypto"):
            for slot in (0, 2):
                ids = np.ascontiguousarray(a[:, :, slot], dtype="<f4").view(np.uint8)
                result[f"{n}.id{slot // 2}"] = items.image(ids.ravel().tolist(), a.shape[1], a.shape[0], 4, writer)
            a = a[:, :, 1::2]
        result[n] = items.image(a.ravel().tolist(), a.shape[1], a.shape[0], a.shape[2], writer)
    changed = any(not np.array_equal(before.get(n), a) for n, a in passes.items())
    if key == "op.render.shutter_curve_preset":
        curve = s.render.motion_blur_shutter_curve
        curve.update()
        result["Shutter"] = items.values([curve.evaluate(curve.curves[0], i / 256) for i in range(257)], writer)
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
