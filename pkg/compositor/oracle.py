# SPDX-License-Identifier: GPL-3.0-or-later
"""Drivers for checks of the compositor.

`node`: one node of the compositor. An input that is a file of tools/parity/fixtures is an Image node, moved by
"transform" when the case has one. "image" is what an Image node reads. "points" are points of a curve, (curve, x, y), and "output_value" the value of
a node that is only an output. Every output goes to a File Output node, which keeps the size and place it has
and all four channels as floats.
"""
import os
import shutil
import sys

import bpy
import numpy as np
import OpenImageIO as oiio

import drivers
import items

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "pixels", "oracle"))
import comp
sys.path.pop(0)


def source(path, vary_alpha):
    data = items.read(path)
    a = np.array(data["pixels"], np.float32).reshape(data["height"], data["width"], 4)
    if vary_alpha:
        a[:, :, 3] = a[:, :, 1]
    return a


def movie_clip(directory, camera):
    path = os.path.join(directory, "clip.png")
    frame = bpy.data.images.new("clip", 40, 30)
    frame.filepath_raw, frame.file_format = path, "PNG"
    frame.save()
    clip = bpy.data.movieclips.load(path)
    for name, value in camera.items():
        setattr(clip.tracking.camera, name, value)
    return clip


def cryptomatte(c, node, image):
    h, w = image.shape[:2]
    if node.source == "RENDER":
        scene = c.scene
        scene.render.engine = "CYCLES"
        scene.cycles.samples = 1
        scene.cycles.use_denoising = False
        scene.cycles.pixel_filter_type = "BOX"
        scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = w, h, 100
        scene.camera.data.type, scene.camera.data.ortho_scale = "ORTHO", 2
        scene.camera.location.z = 3
        bpy.ops.mesh.primitive_plane_add(size=2, location=(-1, 0, 0))
        bpy.context.object.name = "Left"
        bpy.context.view_layer.use_pass_cryptomatte_object = True
        node.scene = scene
        node.matte_id = "Left"
    else:
        path = os.path.join(c.dir, "layers.exr")
        spec = oiio.ImageSpec(w, h, 4, oiio.FLOAT)
        spec.channelnames = ["ViewLayer.CryptoObject00." + ch for ch in "RGBA"]
        spec.attribute("cryptomatte/1234567/name", "ViewLayer.CryptoObject")
        spec.attribute("cryptomatte/1234567/hash", "MurmurHash3_32")
        spec.attribute("cryptomatte/1234567/conversion", "uint32_to_float32")
        spec.attribute("cryptomatte/1234567/manifest", "{}")
        layer = np.empty_like(image)
        layer[:, :, 0], layer[:, :, 1] = 1.75, image[:, :, 0]
        layer[:, :, 2], layer[:, :, 3] = 2.75, 1 - image[:, :, 0]
        buf = oiio.ImageBuf(spec)
        buf.set_pixels(oiio.ROI(), layer[::-1].copy())
        assert buf.write(path), buf.geterror()
        node.image = bpy.data.images.load(path)
        node.matte_id = "<1.75>"


def node(case, writer):
    kind = case["feature"].removeprefix("node.CompositorNode")
    scene = bpy.context.scene
    r = scene.render
    settings = {k: getattr(r, k) for k in (
        "engine", "compositor_device", "compositor_precision", "resolution_x", "resolution_y",
        "resolution_percentage", "fps", "fps_base", "use_multiview",
    )}
    cycles = {k: getattr(scene.cycles, k) for k in ("samples", "use_denoising", "pixel_filter_type")}
    crypto = bpy.context.view_layer.use_pass_cryptomatte_object
    c = comp.Cases()
    scene.camera = drivers.add_object("camera", bpy.data.cameras.new("camera"))
    r.resolution_x, r.resolution_y, r.resolution_percentage = 48, 36, 75
    r.fps, r.fps_base = 24, 1.001
    scene.frame_set(case.get("frame", 1))
    r.use_multiview = kind == "SwitchView"
    try:
        plain = {k: v for k, v in case.get("props", {}).items() if not isinstance(v, dict)}
        node = c.node("CompositorNode" + kind, props=plain)
        for name, parts in case.get("props", {}).items():
            if isinstance(parts, dict):
                for k, v in parts.items():
                    setattr(getattr(node, name), k, v)
        if "image" in case:
            node.image = bpy.data.images.load(case["image"]["file"])
            if case["image"].get("sequence"):
                node.image.source = "SEQUENCE"
            if "space" in case["image"]:
                node.image.colorspace_settings.name = case["image"]["space"]
        pictures = {}
        for name, value in case.get("inputs", {}).items():
            socket = next(s for s in node.inputs if s.identifier == name)
            if isinstance(value, str) and os.path.isabs(value):
                pictures[name] = source(value, case.get("vary_alpha", False))
                image = c.image(pictures[name])
                if "transform" in case:
                    image = c.node("CompositorNodeTransform", case["transform"], {"Image": image}).outputs[0]
                c.tree.links.new(image, socket)
                if kind in {"BoxMask", "EllipseMask", "Normalize"}:
                    gray = c.node("CompositorNodeRGBToBW", links={"Image": image})
                    c.want("input", gray.outputs[0], "RGBA")
            else:
                socket.default_value = value
        if "output_value" in case:
            node.outputs[0].default_value = case["output_value"]
        if "points" in case:
            m = node.curve if kind == "Time" else node.mapping
            for i, x, y in case["points"]:
                if kind == "HueCorrect":
                    m.curves[i].points[x].location[1] = y
                else:
                    m.curves[i].points.new(x, y).handle_type = "AUTO"
            m.update()
        if kind == "MovieDistortion":
            node.clip = movie_clip(c.dir, case["camera"])
        if kind == "CryptomatteV2":
            cryptomatte(c, node, pictures["Image"])
        for s in node.outputs:
            if not s.enabled:
                continue
            output = s
            # Only images are written, so one color goes through an image of one pixel.
            if not pictures and kind.startswith("Convert") or kind in {"ImageInfo", "Levels", "Normal", "RGB", "RelativeToPixel", "SceneTime", "Time"}:
                output = c.node("CompositorNodeBlankImage", {"Size": (1, 1)}, {"Color": s}).outputs[0]
            c.want(s.identifier, output, "RGBA")
        if r.use_multiview:
            c.file.format.views_format = "INDIVIDUAL"
            bpy.ops.render.render()
            found = {}
            for view in r.views:
                path, = [f for f in os.listdir(c.dir) if f.endswith(view.file_suffix + ".exr")]
                found[view.name] = oiio.ImageBuf(os.path.join(c.dir, path)).get_pixels(oiio.FLOAT)[::-1]
        else:
            found = c.run("", save=False)
        original = found.pop("input", next(iter(pictures.values()), None))
        out = {name: items.image(a, a.shape[1], a.shape[0], a.shape[2], writer) for name, a in found.items()}
        changed = any(not np.array_equal(a, original) for a in found.values())
        return {"out": out, "changed": changed}
    finally:
        for name, value in settings.items():
            setattr(r, name, value)
        for name, value in cycles.items():
            setattr(scene.cycles, name, value)
        bpy.context.view_layer.use_pass_cryptomatte_object = crypto
        scene.compositing_node_group = None
        shutil.rmtree(c.dir, ignore_errors=True)


def effects(case, writer):
    """Runs the operators of "steps" one after the other, and then the one that is checked, and tells which
    effects and node groups the scene has. An operator that Blender refuses leaves everything as it is."""
    scene = bpy.context.scene
    for e in list(scene.compositor_effects):
        scene.compositor_effects.remove(e)
    for t in [t for t in bpy.data.node_groups if t.bl_idname == "CompositorNodeTree"]:
        bpy.data.node_groups.remove(t)
    calls = case.get("steps", []) + [[case["feature"].removeprefix("op.scene."), case.get("props", {})]]
    lines = []
    for name, props in calls:
        if name.endswith("_asset") and "name" in props:
            group = bpy.data.node_groups.get(props["name"])
            props = {"session_uid": group.session_uid if group else 1}
        try:
            getattr(bpy.ops.scene, name)(**props)
        except RuntimeError:
            lines.append("refused " + name)
    for e in scene.compositor_effects:
        group = e.node_group.name if e.node_group else "-"
        lines.append("%s | %s | %s %s" % (e.name, group, e.is_active, e.show_node_group_selector))
    for t in sorted((t for t in bpy.data.node_groups if t.bl_idname == "CompositorNodeTree"), key=lambda t: t.name):
        lines.append("group %s: %s, %s" % (t.name, " ".join(sorted(n.bl_idname for n in t.nodes)), len(t.links)))
    return {"text": items.text(lines)}
