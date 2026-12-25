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
import tempfile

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


def tracked_clip(spec):
    """The clip of a case: a "file" with "frame_start", "camera", "tracks" of the camera, "planes" and
    "stabilization". A track has "markers", each a frame, a place and whether it is muted, and says with
    "location" and "rotation" what it stabilizes. "pattern" and "search" are half the size of its areas."""
    clip = bpy.data.movieclips.load(spec["file"])
    clip.frame_start = 1
    tracking = clip.tracking
    for name, value in spec.get("camera", {}).items():
        setattr(tracking.camera, name, value)
    if "planes" in spec:
        for i in range(4):
            tracking.tracks.new(name="corner %d" % i, frame=1).markers[0].co = (0.2 + 0.6 * (i in (1, 2)), 0.2 + 0.6 * (i > 1))
        with editor(clip):
            for t in tracking.tracks:
                t.select = True
            for name in spec["planes"]:
                bpy.ops.clip.create_plane_track()
                tracking.plane_tracks[-1].name = name
        for name, markers in spec["planes"].items():
            plane = tracking.plane_tracks[name]
            for frame, corners in markers:
                if not plane.markers.find_frame(frame):
                    plane.markers.insert_frame(frame)
                plane.markers.find_frame(frame).corners = corners
            for frame in {m.frame for m in plane.markers} - {f for f, _ in markers}:
                plane.markers.delete_frame(frame)
        for t in list(tracking.tracks):
            t.select = False
    for name, x in spec.get("tracks", {}).items():
        t = tracking.tracks.new(name=name, frame=x["markers"][0][0])
        t.weight_stab = x.get("weight_stab", 1)
        t.offset = x.get("offset", (0, 0))
        for i, (frame, a, b, mute) in enumerate(x["markers"]):
            m = t.markers.insert_frame(frame, co=(a, b)) if i else t.markers[0]
            m.co = a, b
            m.mute = mute
            if "pattern" in x:
                (w, h), (sw, sh) = x["pattern"], x["search"]
                m.pattern_corners = [(-w, -h), (w, -h), (w, h), (-w, h)]
                m.search_min, m.search_max = (-sw, -sh), (sw, sh)
    if "stabilization" in spec:
        with editor(clip):
            for t in tracking.tracks:
                t.select = spec["tracks"].get(t.name, {}).get("location", False)
            bpy.ops.clip.stabilize_2d_add()
            for t in tracking.tracks:
                t.select = spec["tracks"].get(t.name, {}).get("rotation", False)
            if any(t.select for t in tracking.tracks):
                bpy.ops.clip.stabilize_2d_rotation_add()
        for name, value in spec["stabilization"].items():
            setattr(tracking.stabilization, name, value)
    clip.frame_start = spec.get("frame_start", 1)
    return clip


def editor(clip):
    window = bpy.context.window_manager.windows[0]
    area = window.screen.areas[0]
    area.type = "CLIP_EDITOR"
    space = area.spaces.active
    space.clip, space.mode = clip, "TRACKING"
    region = next(r for r in area.regions if r.type == "WINDOW")
    return bpy.context.temp_override(window=window, area=area, region=region, space_data=space)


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
        if "clip" in case:
            node.clip = tracked_clip(case["clip"])
        if kind == "CryptomatteV2":
            cryptomatte(c, node, pictures["Image"])
        for s in node.outputs:
            if not s.enabled:
                continue
            output = s
            # Only images are written, so one color goes through an image of one pixel.
            if not pictures and kind.startswith("Convert") or kind == "TrackPos" or s.name in {"Offset X", "Offset Y", "Scale", "Angle"} or kind in {"ImageInfo", "Levels", "Normal", "RGB", "RelativeToPixel", "SceneTime", "Time"}:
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


def files(case, writer):
    """What a File Output node writes. "items" are its inputs, by their number: a picture as "image", its
    "name", "type", "dimensions", and "format" when it has one of its own. An EXR file is told as the names and
    the numbers of its channels, any other as its pixels."""
    scene = bpy.context.scene
    r = scene.render
    c = comp.Cases()
    out = tempfile.mkdtemp(prefix="files-")
    old = {k: getattr(r, k) for k in ("resolution_x", "resolution_y", "resolution_percentage", "filepath")}
    r.resolution_x, r.resolution_y, r.resolution_percentage = 48, 36, 75
    scene.camera = drivers.add_object("camera", bpy.data.cameras.new("camera"))
    scene.frame_set(case.get("frame", 1))
    try:
        c.tree.nodes.remove(c.file)
        node = c.tree.nodes.new("CompositorNodeOutputFile")
        node.name = "Node"
        node.directory = out
        for name, value in case.get("props", {}).items():
            if isinstance(value, dict):
                for k, v in value.items():
                    setattr(getattr(node, name), k, v)
            else:
                setattr(node, name, value)
        for x in case["items"].values():
            item = node.file_output_items.new(x.get("type", "RGBA"), x.get("name", ""))
            if "dimensions" in x:
                item.vector_socket_dimensions = x["dimensions"]
            item.save_as_render = x.get("save_as_render", True)
            if "format" in x:
                item.override_node_format = True
                for k, v in x["format"].items():
                    setattr(item.format, k, v)
        for i, x in enumerate(case["items"].values()):
            c.tree.links.new(c.image(source(x["image"], False)), node.inputs[i])
        bpy.ops.render.render()
        answer = {"names": items.text(sorted("/out/" + os.path.relpath(os.path.join(a, n), out) for a, _, ns in os.walk(out) for n in ns))}
        for a, _, names in os.walk(out):
            for n in names:
                path = os.path.join(a, n)
                name = os.path.relpath(path, out)
                if not name.endswith(".exr"):
                    answer[name] = items.image_file(path, writer)
                    continue
                f = oiio.ImageInput.open(path)
                parts, i = [], 0
                while f.seek_subimage(i, 0):
                    a_ = f.read_image(i, 0, 0, 10000, oiio.FLOAT)
                    order = sorted(range(len(f.spec().channelnames)), key=lambda k: f.spec().channelnames[k])
                    parts += ["%d %s" % (i, f.spec().channelnames[k]) for k in order]
                    answer["%s part %d" % (name, i)] = items.values(np.ascontiguousarray(np.moveaxis(a_[:, :, order], 2, 0)).ravel(), writer)
                    i += 1
                f.close()
                answer[name + " channels"] = items.text(parts)
        return answer
    finally:
        for k, v in old.items():
            setattr(r, k, v)
        scene.compositing_node_group = None
        shutil.rmtree(c.dir, ignore_errors=True)
        shutil.rmtree(out, ignore_errors=True)
