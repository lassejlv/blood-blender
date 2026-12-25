# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs a painting operator in the real Blender, which wants a 3D view with a size.

    blender -b --factory-startup -P oracle.py -- --record views.json    make the views again

A case names one of the views. Both sides read its matrices from views.json, and Blender refuses
to answer when its own are different.
"""
import array
import contextlib
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback

import bpy

HERE = Path(__file__).resolve().parent
VIEWS = {  # rotation, location, distance, perspective
    "front": ((0.7071067690849304, 0.7071067690849304, 0, 0), (0, 0, 0), 4, "ORTHO"),
    "top": ((1, 0, 0, 0), (0, 0, 0), 4, "ORTHO"),
    "corner": ((0.7123758792877197, 0.4410620927810669, 0.2873582541942596, 0.4641229212284088), (0, 0, 0), 4, "ORTHO"),
    "eye": ((0.7123758792877197, 0.4410620927810669, 0.2873582541942596, 0.4641229212284088), (0.1, -0.05, 0.02), 5, "PERSP"),
}


def run(case, w):
    """In the Blender that parity started, which has no window."""
    import items
    answer = window(["--case", json.dumps(case), json.dumps(sys.path[:4])])
    out = {}
    for name, item in answer["out"].items():
        for key in ("pixels", "values"):
            if key in item:
                item[key] = w.array(item[key])
        if item["kind"] == "mesh":
            for a in item["attributes"].values():
                a["data"] = w.array(a["data"], "f32" if any(isinstance(x, float) for x in a["data"][:1]) else "i32")
            for key in ("positions", "edges", "face_offsets", "corner_verts", "corner_edges"):
                item[key] = w.array(item[key], "f32" if key == "positions" else "i32")
        out[name] = item
    return {"out": out, "changed": answer["changed"]}


def window(args):
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "answer.json"
        command = [bpy.app.binary_path, "-t", "1", "--factory-startup", "--python-exit-code", "1", "-P", str(HERE / "oracle.py"), "--", *args, str(out)]
        if sys.platform == "linux":
            command = ["xvfb-run", "-a", "-s", "-screen 0 1280x1024x24 -dpi 96", *command]
        ran = subprocess.run(command, env={**os.environ, "XDG_RUNTIME_DIR": folder}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
        if not out.exists():
            raise RuntimeError(ran.stdout.decode(errors="replace")[-900:])
        return json.loads(out.read_text())


# --- inside the window --------------------------------------------------------------------------


def look(name):
    rv = bpy.context.region_data
    rotation, location, distance, perspective = VIEWS[name]
    rv.view_rotation, rv.view_location, rv.view_distance, rv.view_perspective = rotation, location, distance, perspective
    rv.update()
    region = bpy.context.region
    return {"width": region.width, "height": region.height, "view": [list(r) for r in rv.view_matrix], "window": [list(r) for r in rv.window_matrix],
            "clip_start": bpy.context.space_data.clip_start, "ortho": perspective == "ORTHO"}


def texel(x, y, alpha):
    """The picture that strokes start from: both sides make it."""
    return ((x * 7 + y * 3) % 256, (x * x + y * 5) % 256, (x ^ y) * 3 % 256, (x * 11 + y * 13) % 256 if alpha else 255)


def picture(name, spec):
    import numpy
    from mathutils import Color
    w, h = spec["size"]
    im = bpy.data.images.new(name, w, h, alpha=True, float_buffer=spec.get("float", False))
    a = numpy.empty((h, w, 4), numpy.float32)
    for y in range(h):
        for x in range(w):
            r, g, b, alpha = texel(x, y, spec.get("alpha", False))
            c = (r / 255, g / 255, b / 255, alpha / 255)
            if spec.get("float"):
                c = (*(v * c[3] for v in c[:3]), c[3])
            a[y, x] = c
    if "plain" in spec:
        a[:] = spec["plain"]
    im.pixels.foreach_set(a.ravel())
    return im


def pixels(im):
    import numpy
    a = numpy.empty(len(im.pixels), numpy.float32)
    im.pixels.foreach_get(a)
    return [float(x) for x in a]


# The settings of the port, and where Blender keeps them.
IMAGE_PAINT = {"use_occlude": "use_occlude", "use_backface_culling": "use_backface_culling", "use_normal_falloff": "use_normal_falloff",
               "normal_angle": "normal_angle", "seam_bleed": "seam_bleed", "dither": "dither", "use_cavity": "use_cavity",
               "use_clone_layer": "use_clone_layer", "use_stencil_layer": "use_stencil_layer", "invert_stencil": "invert_stencil", "clone_offset": "clone_offset", "tile_x": "tile_x", "tile_y": "tile_y", "canvas_mode": "mode"}
BRUSH = {"brush.size": "size", "brush.strength": "strength", "brush.color": "color", "secondary_color": "secondary_color", "brush.falloff": "curve_distance_falloff_preset",
         "blend": "blend", "use_accumulate": "use_accumulate", "use_alpha": "use_alpha", "weight": "weight", "blur_mode": "blur_mode", "sharp_threshold": "sharp_threshold",
         "gradient_fill_mode": "gradient_fill_mode", "fill_threshold": "fill_threshold", "blur_kernel_radius": "blur_kernel_radius",
         "use_antialiasing": "use_paint_antialiasing", "brush.pressure_strength": "use_pressure_strength", "brush.pressure_size": "use_pressure_size"}
TEXTURE = {"mapping": "map_mode", "angle": "angle", "offset": "offset", "scale": "scale"}
FALLOFF = {"LINEAR": "LIN", "INVERSE_SQUARE": "INVSQUARE"}


def set_brush(paint, brush, settings, made):
    for u in (paint.unified_paint_settings, brush):
        for name in ("use_unified_size", "use_unified_strength", "use_unified_color", "use_unified_weight"):
            if hasattr(u, name):
                setattr(u, name, False)
    brush.spacing = 10
    for name, value in {"brush.size": 70, "brush.strength": 0.5, "brush.falloff": "SMOOTH", "brush.color": (0, 0, 0), "secondary_color": (1, 1, 1), "blend": "MIX",
                        "use_accumulate": False, "use_alpha": True, "weight": 1.0, "blur_mode": "GAUSSIAN", "brush.pressure_strength": True,
                        "brush.pressure_size": False, **settings}.items():
        if name in BRUSH:
            setattr(brush, BRUSH[name], FALLOFF.get(value, value) if name == "brush.falloff" else value)
        elif name == "airbrush":
            brush.stroke_method = "AIRBRUSH" if value else "SPACE"
        elif name == "use_sharpen":
            brush.direction = "SHARPEN" if value else "SOFTEN"
        elif name == "use_gradient":
            brush.color_type = "GRADIENT" if value else "COLOR"
        elif name == "gradient":
            ramp = brush.gradient.elements
            while len(ramp) < len(value):
                ramp.new(0.5)
            for e, v in zip(ramp, value):
                e.position, e.color = v["position"], v["color"]
        elif name in ("texture", "mask_texture"):
            t = bpy.data.textures.new(name, "IMAGE")
            t.image = made[value["image"]]
            t.use_interpolation = value.get("use_interpolation", True)
            slot = brush.texture_slot if name == "texture" else brush.mask_texture_slot
            if name == "texture":
                brush.texture = t
            else:
                brush.mask_texture = t
            for k, v in value.items():
                if k in TEXTURE:
                    setattr(slot, "mask_map_mode" if name == "mask_texture" and k == "mapping" else TEXTURE[k], v)
            if "bias" in value:
                brush.texture_sample_bias = value["bias"]
        elif name in IMAGE_PAINT:
            setattr(paint, IMAGE_PAINT[name], value)
        elif name in ("canvas", "clone_image", "stencil_image"):
            setattr(paint, name, made[value])
        elif name == "clone_uv":
            bpy.context.object.data.uv_layer_clone = bpy.context.object.data.uv_layers[value]
        elif name == "stencil_uv":
            bpy.context.object.data.uv_layer_stencil = bpy.context.object.data.uv_layers[value]
        elif name != "tool":
            raise KeyError(name)
    for name, value in settings.get("stencil", {}).items():
        setattr(brush, name, value)


def local_brush(paint, mode):
    """A brush from Blender's own library cannot use a texture of this file."""
    bpy.data.brushes.new("Local", mode=mode).asset_mark()
    bpy.ops.brush.asset_activate(asset_library_type="LOCAL", relative_asset_identifier="Brush/Local")
    return paint.brush


def subject(case):
    import drivers
    import items
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    bpy.data.batch_remove(list(bpy.data.materials))
    ob = drivers.add_object("subject", items.make_mesh(case["mesh"]))
    if "matrix" in case:
        ob.matrix_world = drivers.matrix(case["matrix"])
    for axis in case.get("mirror", ""):
        setattr(ob.data, "use_mirror_" + axis, True)
    items.set_props(ob.data, case.get("mesh_props"))
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.context.view_layer.update()
    return ob


def samples(case, size):
    out = []
    for i, step in enumerate(case["stroke"]):
        x, y, pressure = (*step, 1.0)[:3]
        out.append(dict(name="", mouse=(x, y), mouse_event=(x, y), location=(0, 0, 0), pressure=pressure, time=i / 60, is_start=i == 0, size=size, x_tilt=0, y_tilt=0))
    return out


@contextlib.contextmanager
def image_editor(made, case):
    """The image editor in paint mode. Blender works out what it shows when it draws, so this does it instead:
    image_main_region_set_view2d, where View2D starts with the boxes tot, cur, vert, hor and mask of 16 bytes each, and
    SpaceImage has xof, yof and zoom at byte 10536 (DNA_view2d_types.h, DNA_space_types.h)."""
    from numpy import float32 as f
    v = case["image_view"]
    im = made[case["image"]]
    area = bpy.context.area
    area.type = "IMAGE_EDITOR"
    space = area.spaces.active
    space.image = im
    space.mode = "PAINT"
    region = next(r for r in area.regions if r.type == "WINDOW")
    offset = v.get("offset", (0, 0))
    (ctypes.c_float * 3).from_address(space.as_pointer() + 10536)[:] = [*offset, v["zoom"]]
    cur = []
    for size, pixels_, off in ((v["width"], im.size[0], offset[0]), (v["height"], im.size[1], offset[1])):
        zoom, part = f(v["zoom"]), f(pixels_)
        low = (f(size) - zoom * part) / f(2) - zoom * (f(off) + f(0.5) - f(1.1920929e-07) * f(10e3))
        a = -low / zoom
        cur += [a / part, (a + f(size) / zoom) / part]
    at = region.view2d.as_pointer()
    (ctypes.c_float * 4).from_address(at + 16)[:] = cur
    (ctypes.c_int * 4).from_address(at + 64)[:] = (0, v["width"], 0, v["height"])
    brush = bpy.context.tool_settings.image_paint.brush
    if case["feature"] == "op.paint.sample_color" and (region.width, region.height) != (v["width"], v["height"]):
        raise RuntimeError(f"this draws the editor, which is {region.width} by {region.height}")
    with bpy.context.temp_override(area=area, region=region):
        bpy.ops.wm.tool_set_by_id(name="builtin.brush", space_type="IMAGE_EDITOR")
        if bpy.context.tool_settings.image_paint.brush != brush:
            raise RuntimeError("the image editor took another brush")
        yield


def image(case):
    """A stroke of texture paint. The answer is every canvas."""
    ob = subject(case)
    made = {n: picture(n, spec) for n, spec in case["images"].items()}
    names = {n: {k: v for k, v in enumerate([m] if isinstance(m, str) else m)} for n, m in case.get("materials", {}).items()}
    for n, list_ in names.items():
        ma = bpy.data.materials.new(n)
        ma.use_nodes = True
        for i in list_.values():
            node = ma.node_tree.nodes.new("ShaderNodeTexImage")
            node.image = made[i]
        ob.data.materials.append(ma)
        ma.node_tree.nodes.active = [n for n in ma.node_tree.nodes if n.type == "TEX_IMAGE"][case.get("active_slot", 0)]
        ma.paint_clone_slot = case.get("clone_slot", 0)
    settings = dict(case.get("settings", {}))
    bpy.ops.paint.texture_paint_toggle()
    paint = bpy.context.tool_settings.image_paint
    brush = local_brush(paint, "TEXTURE_PAINT")
    if "canvas" in settings:
        settings.setdefault("canvas_mode", "IMAGE")
    brush.image_brush_type = settings.get("tool", "DRAW")
    set_brush(paint, brush, settings, made)
    if "cursor" in case:
        bpy.context.scene.cursor.location = case["cursor"]
    before = {n: pixels(im) for n, im in made.items()}
    bpy.ops.ed.undo_push()
    size = settings.get("brush.size", 70) / 2
    if case["feature"] == "op.paint.sample_color":
        with image_editor(made, case) if "image_view" in case else contextlib.nullcontext():
            if bpy.ops.paint.sample_color(**case["props"]) != {"FINISHED"}:
                raise RuntimeError("cancelled")
        return {"out": {"color": {"kind": "values", "size": 3, "values": list(brush.color)}}, "changed": True}
    with image_editor(made, case) if "image_view" in case else contextlib.nullcontext():
        result = bpy.ops.paint.image_paint(stroke=samples(case, size), **case.get("props", {}))
    if result != {"FINISHED"}:
        raise RuntimeError(str(result))
    out = {}
    for n in case["read"]:
        im = made[n]
        out[n] = {"kind": "image", "width": im.size[0], "height": im.size[1], "channels": 4, "pixels": pixels(im)}
    return {"out": out, "changed": any(out[n]["pixels"] != before[n] for n in out)}


def project(case):
    """An image laid over the object, from the camera or from the view it was made in."""
    ob = subject(case)
    made = {n: picture(n, spec) for n, spec in case["images"].items()}
    cam = bpy.data.cameras.new("cam")
    for k, v in case.get("camera", {}).items():
        setattr(cam, k, v)
    eye = bpy.data.objects.new("cam", cam)
    bpy.context.scene.collection.objects.link(eye)
    eye.location, eye.rotation_euler = case["place"], case["turn"]
    bpy.context.scene.camera = eye
    if "from_view" in case:
        v = json.loads((HERE / "views.json").read_text())[case["from_view"]]
        made["S"]["view_data"] = array.array("f", [float(x) for m in (v["window"], v["view"]) for column in zip(*m) for x in column] + [v["clip_start"], 1000.0, float(v["ortho"])])
    bpy.ops.paint.texture_paint_toggle()
    paint = bpy.context.tool_settings.image_paint
    brush = local_brush(paint, "TEXTURE_PAINT")
    set_brush(paint, brush, {"canvas_mode": "IMAGE", **case.get("settings", {})}, made)
    bpy.context.view_layer.update()
    before = {n: pixels(im) for n, im in made.items()}
    bpy.ops.ed.undo_push()
    if bpy.ops.paint.project_image(**case["props"]) != {"FINISHED"}:
        raise RuntimeError("cancelled")
    out = {n: {"kind": "image", "width": made[n].size[0], "height": made[n].size[1], "channels": 4, "pixels": pixels(made[n])} for n in case["read"]}
    return {"out": out, "changed": any(out[n]["pixels"] != before[n] for n in out)}


def grab(case):
    """Moving the image to clone from, which only the image editor does."""
    made = {n: picture(n, {"size": [16, 16]}) for n in "AB"}
    ts = bpy.context.tool_settings
    subject(case)
    bpy.ops.paint.texture_paint_toggle()
    brush = local_brush(ts.image_paint, "TEXTURE_PAINT")
    brush.image_brush_type = "CLONE"
    ts.image_paint.clone_image = made["B"]
    area = bpy.context.area
    area.type = "IMAGE_EDITOR"
    area.spaces.active.image = made["A"]
    area.spaces.active.mode = "PAINT"
    region = next(r for r in area.regions if r.type == "WINDOW")
    with bpy.context.temp_override(area=area, region=region):
        bpy.ops.wm.tool_set_by_id(name="builtin.brush", space_type="IMAGE_EDITOR")
        for props in [*case["before"], case["props"]]:
            bpy.ops.paint.grab_clone(**props)
    return {"out": {"offset": {"kind": "values", "size": 2, "values": list(ts.image_paint.clone_offset)}}, "changed": True}


def toggle(case):
    """A mode operator, there and back."""
    subject(case)
    module, name = case["feature"].split(".")[1:]
    modes = []
    for _ in range(2):
        getattr(getattr(bpy.ops, module), name)()
        modes.append(bpy.context.object.mode)
    return {"out": {"modes": {"kind": "text", "text": modes}, "colors": {"kind": "text", "text": [a.name for a in bpy.context.object.data.color_attributes]}}, "changed": True}


class Lists:
    """Arrays go to the other Blender as JSON."""

    def array(self, values, kind="f32"):
        return [float(x) if kind[0] == "f" else int(x) for x in values]


def dump(me):
    import items
    return items.mesh(me, Lists())


def slot(case):
    """Paint slots added one after another."""
    ob = subject(case)
    bpy.ops.sculpt.sculptmode_toggle() if case.get("mode") == "SCULPT" else bpy.ops.paint.texture_paint_toggle()
    for props in [*case["before"], case["props"]]:
        if bpy.ops.paint.add_texture_paint_slot(**props) != {"FINISHED"}:
            raise RuntimeError("cancelled")
    ma = ob.material_slots[0].material
    t = ma.node_tree
    text = lambda lines: {"kind": "text", "text": lines}
    out = {
        "material": text([ma.name, str(len(ob.data.materials)), str(ma.paint_active_slot)]),
        "nodes": text([f"{n.name} {n.bl_idname} {n.location.x:.0f} {n.location.y:.0f}" for n in t.nodes]),
        "links": text(sorted(f"{l.from_node.name}.{l.from_socket.identifier} > {l.to_node.name}.{l.to_socket.identifier}" for l in t.links)),
    }
    for im in [i for i in bpy.data.images if i.source == "GENERATED"]:
        out["image " + im.name] = text([im.colorspace_settings.name])
        out[im.name] = {"kind": "image", "width": im.size[0], "height": im.size[1], "channels": 4, "pixels": pixels(im)}
    if case.get("mode") == "SCULPT":
        bpy.ops.sculpt.sculptmode_toggle()
        out["mesh"] = dump(ob.data)
    return {"out": out, "changed": True}


def uvs(case):
    """The cube map of add_simple_uvs."""
    ob = subject(case)
    before = dump(ob.data)
    bpy.ops.paint.texture_paint_toggle()
    if bpy.ops.paint.add_simple_uvs() != {"FINISHED"}:
        raise RuntimeError("cancelled")
    after = dump(ob.data)
    return {"out": {"mesh": after}, "changed": after != before}


# --- vertex and weight paint ---

MODES = {"vertex": ("VERTEX_PAINT", "vertex_paint"), "weight": ("WEIGHT_PAINT", "weight_paint")}
MESH_BRUSH = {"use_frontface": "use_frontface", "falloff_shape": "falloff_shape"}
TOOL = {"use_auto_normalize": "use_auto_normalize", "use_lock_relative": "use_lock_relative", "use_multipaint": "use_multipaint"}


def pick(rule, n):
    """[m, r]: every index with i % m < r."""
    return [i % rule[0] < rule[1] for i in range(n)]


def dress(case, ob):
    """Colors, groups, selection and bones of a case, from the same small formulas that checks.blood has."""
    me = ob.data
    for n, spec in enumerate(case.get("colors", [])):
        a = me.color_attributes.new(spec.get("name", "Tint"), spec["type"], spec["domain"])
        for i, d in enumerate(a.data):
            c = [(i * 37 + n * 50) % 256, (i * 91 + 20) % 256, (i * 53) % 256, (i * 29) % 256 if spec.get("alpha") else 255]
            if spec["type"] == "BYTE_COLOR":
                d.color_srgb = [x / 255 for x in c]
            else:
                d.color = [x / 255 for x in c]
    if "colors" in case:
        me.color_attributes.active_color_index = 0
    for g, name in enumerate(case.get("groups", [])):
        group = ob.vertex_groups.new(name=name)
        for i in range(len(me.vertices)):
            if (i + g) % 4:
                group.add([i], ((i * 7 + g * 3) % 11) / 10, "REPLACE")
        group.lock_weight = name in case.get("locked", [])
    if case.get("groups"):
        ob.vertex_groups.active_index = case.get("active_group", 0)
    if "bones" in case:
        arm = bpy.data.armatures.new("rig")
        rig = bpy.data.objects.new("rig", arm)
        bpy.context.scene.collection.objects.link(rig)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        for i, name in enumerate(case["bones"]):
            b = arm.edit_bones.new(name)
            b.head, b.tail = case.get("bone_heads", {}).get(name, (i, 0, 0)), case.get("bone_tails", {}).get(name, (i, 0, 1))
        bpy.ops.object.mode_set(mode="POSE")
        for b in rig.pose.bones:
            b.select = b.name in case.get("selected_bones", [])
            b.bone.use_deform = b.name not in case.get("no_deform", [])
        ob.modifiers.new("Armature", "ARMATURE").object = rig
        if not case.get("posing"):
            bpy.ops.object.mode_set(mode="OBJECT")
        bpy.context.view_layer.objects.active = ob
    for name, on in (("verts", me.vertices), ("faces", me.polygons), ("edges", me.edges)):
        on.foreach_set("select", pick(case.get("select_" + name, [1, 1]), len(on)))
        if "hide_" + name in case:
            on.foreach_set("hide", pick(case["hide_" + name], len(on)))
    me.update()


def painted(ob, case):
    me = ob.data
    number = lambda size, xs: {"kind": "values", "size": size, "values": [float(x) for x in xs]}
    out = {}
    if case["mode"] == "vertex":
        a = me.color_attributes.active_color
        out["colors"] = number(4, [x for d in a.data for x in d.color]) if a else {"kind": "text", "text": ["none"]}
        out["names"] = {"kind": "text", "text": [f"{a.name} {a.domain} {a.data_type}" for a in me.color_attributes]}
    else:
        n = len(ob.vertex_groups)
        rows = [[-1.0] * max(n, 1) for _ in me.vertices]
        for v in me.vertices:
            for g in v.groups:
                rows[v.index][g.group] = g.weight
        out["weights"] = number(max(n, 1), [x for r in rows for x in r])
        out["names"] = {"kind": "text", "text": [f"{g.name} {g.lock_weight}" for g in ob.vertex_groups] + [str(ob.vertex_groups.active_index)]}
    if case.get("selection"):
        for name, on in (("verts", me.vertices), ("edges", me.edges), ("faces", me.polygons)):
            for flag in ("select", "hide"):
                out[f"{flag} {name}"] = number(1, [getattr(x, flag) for x in on])
    return out


def on_mesh(case):
    """An operator of vertex or weight paint: a stroke, or one that needs none."""
    ob = subject(case)
    dress(case, ob)
    mode, name = MODES[case["mode"]]
    ts = bpy.context.tool_settings
    bpy.ops.object.mode_set(mode=mode)
    if case.get("texture_mode"):
        bpy.ops.object.mode_set(mode="TEXTURE_PAINT")
    ob.data.use_paint_mask = case.get("mask") == "FACE"
    ob.data.use_paint_mask_vertex = case.get("mask") == "VERT"
    paint = getattr(ts, name)
    settings = dict(case.get("settings", {}))
    made = {n: picture(n, spec) for n, spec in case.get("images", {}).items()}
    if case.get("library"):
        # While Shift is held Blender paints with the kind and falloff of the brush before and the rest from
        # Blur, or crashes. Both are the same brush here.
        bpy.ops.brush.asset_activate(asset_library_type="ESSENTIALS", relative_asset_identifier=f"brushes/essentials_brushes-mesh_{case['mode']}.blend/Brush/Blur")
        brush = paint.brush
        paint.unified_paint_settings.use_unified_size = True
        paint.unified_paint_settings.size = settings["brush.size"]
    else:
        brush = local_brush(paint, mode)
        setattr(brush, "vertex_brush_type" if case["mode"] == "vertex" else "weight_brush_type", settings.pop("tool", "DRAW"))
    for k in list(settings):
        if k in MESH_BRUSH:
            setattr(brush, MESH_BRUSH[k], settings.pop(k))
        elif k in TOOL:
            setattr(ts, TOOL[k], settings.pop(k))
        elif k == "use_group_restrict":
            paint.use_group_restrict = settings.pop(k)
    if not case.get("library"):
        set_brush(paint, brush, settings, made)
    bpy.context.view_layer.update()
    before = painted(ob, case)
    bpy.ops.ed.undo_push()
    props = dict(case.get("props", {}))
    if "at" in case:
        props["stroke"] = [dict(name="", mouse=(0, 0), mouse_event=(0, 0), location=x[:3], pressure=(*x, 1.0)[3], time=i / 60, is_start=i == 0, size=35, x_tilt=0, y_tilt=0) for i, x in enumerate(case["at"])]
    elif "stroke" in case:
        props.update(stroke=samples(case, 35), override_location=True)
    module, op = case["feature"].split(".")[1:] if case["feature"].startswith("op.") else ("paint", name)
    how = []
    if "mouse" in case:
        region = bpy.context.region
        bpy.context.window.cursor_warp(region.x + case["mouse"][0], region.y + case["mouse"][1])
        how = ["INVOKE_DEFAULT"]
    result = getattr(getattr(bpy.ops, module), op)(*how, **props)
    if result != {"FINISHED"} and not case.get("cancels"):
        raise RuntimeError(str(result))
    after = painted(ob, case)
    if case.get("brush"):
        after["brush"] = {"kind": "values", "size": 1, "values": [brush.weight, *brush.color, *brush.secondary_color]}
        return {"out": after, "changed": True}
    return {"out": after, "changed": after != before}


def answer(args):
    context = bpy.context
    area = max((a for a in context.screen.areas if a.type == "VIEW_3D"), key=lambda a: a.width * a.height)
    region = next(r for r in area.regions if r.type == "WINDOW")
    with context.temp_override(window=context.window, area=area, region=region):
        if args[0] == "--record":
            return {n: look(n) for n in VIEWS}
        case = json.loads(args[1])
        sys.path[:0] = json.loads(args[2])
        view = json.loads((HERE / "views.json").read_text())[case["view"]]
        if look(case["view"]) != view:
            raise RuntimeError("the view is not the one in views.json; record them again")
        return globals()[case["kind"]](case)


if __name__ == "__main__":
    ARGS = sys.argv[sys.argv.index("--") + 1:]

    def tick():
        try:
            Path(ARGS[-1]).write_text(json.dumps(answer(ARGS[:-1]), indent=1 if ARGS[0] == "--record" else None))
        except BaseException:
            traceback.print_exc()
            sys.stdout.flush()
            os._exit(1)
        os._exit(0)

    if bpy.app.background:
        Path(ARGS[-1]).write_text(json.dumps(window(["--record"]), indent=1) + "\n")
    else:
        bpy.app.timers.register(tick, first_interval=0.4)
