# SPDX-License-Identifier: GPL-3.0-or-later
"""Drivers for checks of the compositor.

`node`: one node of the compositor. An input that is a file of tools/parity/fixtures is an Image node, moved by
"transform" when the case has one. "image" is what an Image node reads. "points" are points of a curve, (curve, x, y), and "output_value" the value of
a node that is only an output. Every output goes to a File Output node, which keeps the size and place it has
and all four channels as floats.
"""
import contextlib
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


def made_mask(spec, clip=None):
    """A mask of "layers", each with its own properties and "splines". A spline has properties and "points", and a
    point its properties, with a "track" that it follows. "keys" are shape keys: frames, and how far all points
    of all layers have moved there."""
    mask = bpy.data.masks.new("mask")
    # A point that gets a parent stays where it is at that frame.
    now = bpy.context.scene.frame_current
    bpy.context.scene.frame_set(1)
    for x in spec["layers"]:
        layer = mask.layers.new(name="")
        for k, v in x.items():
            if k != "splines":
                setattr(layer, k, v)
        for y in x["splines"]:
            spline = layer.splines.new()
            if len(y["points"]) > 1:
                spline.points.add(len(y["points"]) - 1)
            for k, v in y.items():
                if k != "points":
                    setattr(spline, k, v)
            for p, z in zip(spline.points, y["points"]):
                for k, v in z.items():
                    if k.endswith("_type"):
                        setattr(p, k, v)
                for k, v in z.items():
                    if k == "track":
                        p.parent.id, p.parent.type, p.parent.parent, p.parent.sub_parent = clip, v[0], v[1], v[2]
                    elif not k.endswith("_type"):
                        setattr(p, k, v)
    bpy.context.scene.frame_set(now)
    if "keys" in spec:
        scene, frame = bpy.context.scene, bpy.context.scene.frame_current
        points = [p for layer in mask.layers for s in layer.splines for p in s.points]
        before = [[tuple(getattr(p, k)) for k in ("handle_left", "co", "handle_right")] for p in points]
        with mask_editor(mask):
            for f, x, y in spec["keys"]:
                scene.frame_set(int(f))
                for p, at in zip(points, before):
                    for k, v in zip(("handle_left", "co", "handle_right"), at):
                        setattr(p, k, (v[0] + x, v[1] + y))
                for p in points:
                    p.select_control_point = True
                assert bpy.ops.mask.shape_key_insert() == {"FINISHED"}
        scene.frame_set(frame)
    mask.update_tag()
    return mask


def mask_editor(mask):
    window = bpy.context.window_manager.windows[0]
    area = window.screen.areas[0]
    area.type = "IMAGE_EDITOR"
    space = area.spaces.active
    space.mode, space.mask = "MASK", mask
    region = next(r for r in area.regions if r.type == "WINDOW")
    return bpy.context.temp_override(window=window, area=area, region=region, space_data=space)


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
        clip = tracked_clip(case["clip"]) if "clip" in case else None
        if clip and kind != "Mask":
            node.clip = clip
        if "mask" in case:
            node.mask = made_mask(case["mask"], clip)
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


def exr_file(path, name, writer):
    """The names and the numbers of the channels of an EXR file, part by part."""
    answer = {}
    f = oiio.ImageInput.open(path)
    parts, i = [], 0
    while f.seek_subimage(i, 0):
        a = f.read_image(i, 0, 0, 10000, oiio.FLOAT)
        order = sorted(range(len(f.spec().channelnames)), key=lambda k: f.spec().channelnames[k])
        parts += ["%d %s" % (i, f.spec().channelnames[k]) for k in order]
        answer["%s part %d" % (name, i)] = items.values(np.ascontiguousarray(np.moveaxis(a[:, :, order], 2, 0)).ravel(), writer)
        i += 1
    f.close()
    answer[name + " channels"] = items.text(parts)
    return answer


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
                answer.update(exr_file(path, name, writer))
        return answer
    finally:
        for k, v in old.items():
            setattr(r, k, v)
        scene.compositing_node_group = None
        shutil.rmtree(c.dir, ignore_errors=True)
        shutil.rmtree(out, ignore_errors=True)


def group(case, writer):
    """A group node with an image and "stops" for its two inputs. The group changes the exposure of the image and
    gives its brightness too, "depth" groups inside each other. "links" says which inputs are linked, and
    "mute" switches the group node off."""
    scene = bpy.context.scene
    c = comp.Cases()
    scene.camera = drivers.add_object("camera", bpy.data.cameras.new("camera"))
    old = [getattr(scene.render, k) for k in ("resolution_x", "resolution_y", "resolution_percentage")]
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 48, 36, 75
    try:
        inside = None
        for i in range(case.get("depth", 1)):
            tree = bpy.data.node_groups.new("inner", "CompositorNodeTree")
            tree.interface.new_socket("Image", in_out="INPUT", socket_type="NodeSocketColor").default_value = case.get("color", (0.5, 0.25, 0.75, 1))
            tree.interface.new_socket("Stops", in_out="INPUT", socket_type="NodeSocketFloat").default_value = 0.5
            tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
            tree.interface.new_socket("Gray", in_out="OUTPUT", socket_type="NodeSocketFloat")
            start, end = tree.nodes.new("NodeGroupInput"), tree.nodes.new("NodeGroupOutput")
            if inside:
                n = tree.nodes.new("CompositorNodeGroup")
                n.node_tree = inside
                gray = n.outputs[1]
            else:
                n = tree.nodes.new("CompositorNodeExposure")
                gray = tree.nodes.new("CompositorNodeRGBToBW")
                tree.links.new(n.outputs[0], gray.inputs[0])
                gray = gray.outputs[0]
            tree.links.new(start.outputs[0], n.inputs[0])
            tree.links.new(start.outputs[1], n.inputs[1])
            tree.links.new(n.outputs[0], end.inputs[0])
            tree.links.new(gray, end.inputs[1])
            inside = tree
        node = c.node("CompositorNodeGroup")
        node.node_tree = inside
        node.mute = case.get("mute", False)
        picture = source(case["image"], True)
        if "Image" in case["links"]:
            c.tree.links.new(c.image(picture), node.inputs[0])
        else:
            node.inputs[0].default_value = case.get("color", (0.5, 0.25, 0.75, 1))
        node.inputs[1].default_value = case["stops"]
        for name, output in zip(("Image", "Gray"), node.outputs):
            if "Image" not in case["links"] or node.mute and name == "Gray":
                output = c.node("CompositorNodeBlankImage", {"Size": (1, 1)}, {"Color": output}).outputs[0]
            c.want(name, output, "RGBA")
        found = c.run("", save=False)
        return {"out": {k: items.image(a, a.shape[1], a.shape[0], a.shape[2], writer) for k, a in found.items()},
                "changed": not np.array_equal(found["Image"], picture)}
    finally:
        for k, v in zip(("resolution_x", "resolution_y", "resolution_percentage"), old):
            setattr(scene.render, k, v)
        scene.compositing_node_group = None
        for t in [t for t in bpy.data.node_groups if t.name.startswith("inner")]:
            bpy.data.node_groups.remove(t)
        shutil.rmtree(c.dir, ignore_errors=True)


@contextlib.contextmanager
def glow(passes, second):
    """A scene for Cycles, with the switches of `passes` on. The left half is a plane that glows, three units away,
    and the right half is the world. `second` adds a view layer "World" that has no plane."""
    scene = bpy.context.scene
    r = scene.render
    scene.camera = drivers.add_object("camera", bpy.data.cameras.new("camera"))
    scene.camera.data.type, scene.camera.data.ortho_scale = "ORTHO", 2
    scene.camera.location.z = 3
    old = {k: getattr(r, k) for k in ("engine", "resolution_x", "resolution_y", "resolution_percentage")}
    cycles = {k: getattr(scene.cycles, k) for k in ("samples", "use_denoising", "pixel_filter_type")}
    view = bpy.context.view_layer
    switches = {k: getattr(view, k) for k in passes}
    world = scene.world
    r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage = "CYCLES", 32, 32, 100
    scene.cycles.samples, scene.cycles.use_denoising, scene.cycles.pixel_filter_type = 1, False, "BOX"
    other = None
    try:
        scene.world = bpy.data.worlds.new("glow")
        scene.world.use_nodes = True
        next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0.125, 0.0625, 0.5, 1)
        bpy.ops.mesh.primitive_plane_add(size=2, location=(-1, 0, 0))
        plane = bpy.context.object
        plane.pass_index = 5
        material = bpy.data.materials.new("glow")
        material.use_nodes = True
        nodes = material.node_tree.nodes
        nodes.clear()
        light, end = nodes.new("ShaderNodeEmission"), nodes.new("ShaderNodeOutputMaterial")
        light.inputs[0].default_value = (0.25, 0.5, 0.75, 1)
        material.node_tree.links.new(light.outputs[0], end.inputs[0])
        plane.data.materials.append(material)
        only = bpy.data.collections.new("plane")
        scene.collection.children.link(only)
        for o in list(plane.users_collection):
            o.objects.unlink(plane)
        only.objects.link(plane)
        if second:
            other = scene.view_layers.new("World")
            other.layer_collection.children["plane"].exclude = True
        for x in filter(None, (view, other)):
            for k in switches:
                setattr(x, k, True)
        yield scene
    finally:
        if other:
            scene.view_layers.remove(other)
        for k, v in switches.items():
            setattr(view, k, v)
        for k, v in old.items():
            setattr(r, k, v)
        for k, v in cycles.items():
            setattr(scene.cycles, k, v)
        scene.world = world
        for o in list(bpy.data.collections):
            if o.name == "plane":
                bpy.data.collections.remove(o)
        scene.compositing_node_group = None


def layers(case, writer):
    """What a Render Layers node gives of a render of `glow`."""
    with glow(case.get("passes", []), "layer" in case):
        c = comp.Cases()
        node = c.node("CompositorNodeRLayers")
        if "layer" in case:
            node.layer = case["layer"]
        names = [s.identifier for s in node.outputs if s.enabled]
        for s in node.outputs:
            if s.enabled:
                c.want(s.identifier, s, "RGBA")
        found = c.run("", save=False)
        out = {k: items.image(a, a.shape[1], a.shape[0], a.shape[2], writer) for k, a in found.items()}
        return {"out": {**out, "names": items.text(names)}, "changed": True}


def render_file(case, writer):
    """The file of a render of `glow` with the "props" of the output settings. "second" adds the second view layer,
    and "effect" a compositor effect that makes the picture twice as bright."""
    with glow(case.get("passes", []), case.get("second", False)) as scene:
        settings = scene.render.image_settings
        old = settings.media_type, settings.file_format, settings.color_mode, settings.color_depth, settings.exr_codec, settings.use_exr_interleave, settings.use_preview
        filepath = scene.render.filepath
        tree = None
        try:
            if case.get("effect"):
                tree = bpy.data.node_groups.new("double", "CompositorNodeTree")
                tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
                a, b, end = (tree.nodes.new(k) for k in ("CompositorNodeRLayers", "CompositorNodeExposure", "NodeGroupOutput"))
                b.inputs[1].default_value = 1
                tree.links.new(a.outputs[0], b.inputs[0])
                tree.links.new(b.outputs[0], end.inputs[0])
                scene.compositing_node_group = tree
            for k, v in case["props"].items():
                setattr(settings, k, v)
            with tempfile.TemporaryDirectory() as folder:
                scene.render.filepath = os.path.join(folder, "render.exr")
                bpy.ops.render.render(write_still=True)
                out = exr_file(scene.render.filepath, "render", writer)
                small = os.path.join(folder, "render.jpg")
                if os.path.exists(small):
                    out["preview"] = items.image_file(small, writer)
                return {"out": out, "changed": True}
        finally:
            settings.media_type, settings.file_format, settings.color_mode, settings.color_depth, settings.exr_codec, settings.use_exr_interleave, settings.use_preview = old
            scene.render.filepath = filepath
            if tree:
                bpy.data.node_groups.remove(tree)


def read_layers(case, writer):
    """What an Image node reads from a file with layers. Blender gives the pixels of such an image nowhere else."""
    scene = bpy.context.scene
    old = scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage
    scene.camera = drivers.add_object("camera", bpy.data.cameras.new("camera"))
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 36, 27, 100
    c = comp.Cases()
    try:
        node = c.node("CompositorNodeImage")
        node.image = bpy.data.images.load(case["file"])
        names = [s.identifier for s in node.outputs if s.enabled]
        for s in node.outputs:
            if s.enabled:
                c.want(s.identifier, s, "RGBA")
        found = c.run("", save=False)
        out = {k: items.image(a, a.shape[1], a.shape[0], a.shape[2], writer) for k, a in found.items()}
        return {"out": {**out, "names": items.text(names)}, "changed": True}
    finally:
        scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = old
        scene.compositing_node_group = None
        shutil.rmtree(c.dir, ignore_errors=True)


def viewer(case, writer):
    """What the Viewer shows when a node editor is open. A render does not run this node, so this needs a
    Blender with a window."""
    sys.path.insert(0, os.path.dirname(__file__))
    import window
    sys.path.pop(0)
    answer = window.run(case)
    a = np.array(answer["pixels"], np.float32)
    w, h = answer["size"]
    return {"out": {"image": items.image(a, w, h, 4, writer)}, "changed": bool(a.any())}
