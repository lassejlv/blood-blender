# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs an operator on Grease Pencils in the real Blender.

A case has: objects, a list of {"name", "tree", "materials", "active", "matrix", "props", "layer_attributes"}, or
{"name", "empty": true} for an object without data. The first is active and selected.

tree is the name of one in the file shapes, or lists what is in the pencil from the bottom up: {"layer": name, "frames": [..], "masks": [[name, props], ..]} or
{"group": name, "inside": [..]}, with any property of the layer or group beside them. A frame has "at", "type", "select",
and either "like", the name of a drawing in the file shapes, or "same", the frame whose drawing it shares.

A drawing has "offsets", "positions", "attributes" and "types", the type of each curve when they are not all poly.
materials lists the properties of the Grease Pencil settings of each material. Also in a case: active, the layer or
group of the first object that is active; tools, the tool settings of the scene, and cursor; change, properties for its layers and groups by name; frame, mode, before
(operators that run first; one without a name changes active, matrix and frame of the first object), after (operators that show what this one did), feature, props, times and selected, the names of the other objects that are selected.

A case that draws has: brush, the name of one of Blender's brushes; settings, what is different about it, named as in
DrawBrush of draw/brush.blood; plane; view, the name of one in views.json; and line, the name of a recorded stroke in the
file shapes, whose points are x, y in pixels from the bottom left, pressure and seconds. fixtures/views.py makes the views.

A case for window.py has events: what the mouse and the keys do, each with a place on the picture. The first one starts the
operator. shape_curve is the curve for the thickness along shapes.

one_by_one makes a stroke of each step of the pointer. Blender looks for strokes where they were at its last update, as long as
they have as many points as then. In a window that is a moment ago, but in a recorded stroke it is the start, and the hard
eraser then cuts at the wrong places now and then. Nothing else tells the two apart for this eraser.
"""
import json

import bpy
import numpy

import drivers
import items

LAYER = ("opacity", "tint_factor", "radius_offset", "pass_index")
FLAGS = ("hide", "lock", "select", "use_onion_skinning", "use_masks")
LAYER_FLAGS = ("lock_frame", "use_lights", "use_viewlayer_masks", "ignore_locked_materials")
OWN = {"layer", "group", "frames", "masks", "inside"}


def set_all(owner, props):
    for key, value in props.items():
        setattr(owner, key, value)


def set_drawing(d, spec):
    offsets = spec["offsets"]
    if len(offsets) < 2:
        return
    d.add_strokes([b - a for a, b in zip(offsets, offsets[1:])])
    d.attributes["position"].data.foreach_set("vector", numpy.array(spec["positions"], numpy.float32))
    for kind in sorted(set(spec.get("types", ()))):
        d.set_types(type=kind, indices=[i for i, t in enumerate(spec["types"]) if t == kind])
    for name, a in spec.get("attributes", {}).items():
        if name in d.attributes:
            d.attributes.remove(d.attributes[name])
        items.add_attribute(d, name, a)
    d.tag_positions_changed()


def grow(gp, nodes, group, shapes, change):
    for n in nodes:
        rest = {k: v for k, v in n.items() if k not in OWN}
        rest.update(change.get(n.get("layer") or n["group"], {}))
        if "group" in n:
            g = gp.layer_groups.new(n["group"], parent_group=group)
            grow(gp, n["inside"], g, shapes, change)
            set_all(g, rest)
            continue
        layer = gp.layers.new(n["layer"], set_active=False, layer_group=group)
        for f in n.get("frames", ()):
            if "same" in f:
                frame = layer.frames.copy(f["same"], f["at"], instance_drawing=True)
            else:
                frame = layer.frames.new(f["at"])
                set_drawing(frame.drawing, shapes["drawings"][f["like"]] if "like" in f else {"offsets": [0]})
            frame.keyframe_type = f.get("type", "KEYFRAME")
            frame.select = f.get("select", False)
        set_all(layer, rest)


def mask(gp, nodes):
    for n in nodes:
        mask(gp, n.get("inside", ()))
        for name, props in n.get("masks", ()):
            layer = gp.layers[n["layer"]]
            layer.mask_layers.add(gp.layers[name])
            set_all(layer.mask_layers[-1], props)


def activate(gp, name):
    if name is None:
        gp.layers.active = None
    elif name in gp.layers:
        gp.layers.active = gp.layers[name]
    else:
        gp.layer_groups.active = gp.layer_groups[name]


def add(spec, shapes, change):
    if spec.get("empty"):
        return drivers.add_object(spec["name"], None)
    gp = bpy.data.grease_pencils.new(spec["name"])
    ob = drivers.add_object(spec["name"], gp)
    for i, props in enumerate(spec.get("materials", ())):
        m = bpy.data.materials.new("%s %d" % (spec["name"], i))
        bpy.data.materials.create_gpencil_data(m)
        set_all(m.grease_pencil, props)
        gp.materials.append(m)
    ob.active_material_index = spec.get("slot", 0)
    if "matrix" in spec:
        ob.matrix_world = drivers.matrix(spec["matrix"])
    tree = spec.get("tree", ())
    tree = shapes["trees"][tree] if isinstance(tree, str) else tree
    grow(gp, tree, None, shapes, change)
    mask(gp, tree)
    for name, a in spec.get("layer_attributes", {}).items():
        items.add_attribute(gp, name, a)
    activate(gp, spec.get("active"))
    set_all(gp, spec.get("props", {}))
    for g in spec.get("vertex_groups", ()):
        ob.vertex_groups.new(name=g["name"]).lock_weight = g.get("lock_weight", False)
        for layer in gp.layers:
            for f in layer.frames:
                n = len(f.drawing.attributes["position"].data)
                f.drawing.set_vertex_weights(g["name"], range(n), [weight(k, g.get("start", 0)) for k in range(n)], assign_mode="REPLACE")
    if "vertex_group" in spec:
        ob.vertex_groups.active_index = spec["vertex_group"]
    return ob


def weight(k, start):
    """The weights of a case: every point has another one."""
    return (k * 7 + start) % 11 / 10


def weights(ob, w):
    """The weights at the current frame, which Python can only read when nodes put them into an attribute."""
    out = {}
    for g in ob.vertex_groups:
        tree = bpy.data.node_groups.new("weights", "GeometryNodeTree")
        for way in ("INPUT", "OUTPUT"):
            tree.interface.new_socket("Geometry", in_out=way, socket_type="NodeSocketGeometry")
        start, end, read, store = (tree.nodes.new(n) for n in ("NodeGroupInput", "NodeGroupOutput", "GeometryNodeInputNamedAttribute", "GeometryNodeStoreNamedAttribute"))
        read.data_type = store.data_type = "FLOAT"
        store.domain = "POINT"
        read.inputs["Name"].default_value = g.name
        store.inputs["Name"].default_value = "my weights"
        for a, b in ((start.outputs[0], store.inputs["Geometry"]), (read.outputs[0], store.inputs["Value"]), (store.outputs[0], end.inputs[0])):
            tree.links.new(a, b)
        m = ob.modifiers.new("weights", "NODES")
        m.node_group = tree
        for layer in ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.layers:
            frame = layer.current_frame()
            a = frame and frame.drawing.attributes.get("my weights")
            if a:
                out["weights %s %s" % (layer.name, g.name)] = items.values([x.value for x in a.data], w)
        ob.modifiers.remove(m)
        bpy.data.node_groups.remove(tree)
    return out


def state(ob, w):
    gp = ob.data
    out = {"matrix": items.transforms([ob.matrix_world], w)}
    if ob.type != "GREASEPENCIL":
        return out
    lines, numbers, known = [], [], {}

    def walk(nodes, depth):
        for n in nodes:
            own = [f for f in FLAGS if getattr(n, f)]
            numbers.extend(n.channel_color)
            if isinstance(n, bpy.types.GreasePencilLayerGroup):
                lines.append("%sgroup %s %s %s %s" % ("  " * depth, n.name, n.color_tag, n.is_expanded, " ".join(own)))
                walk(n.children, depth + 1)
                continue
            own += [f for f in LAYER_FLAGS if getattr(n, f)]
            parent = n.parent.name if n.parent else ""
            lines.append("%slayer %s %s [%s] [%s] [%s] %s" % ("  " * depth, n.name, n.blend_mode, n.viewlayer_render, parent, n.parent_bone, " ".join(own)))
            for m in n.mask_layers:
                lines.append("%s  mask %s %s %s" % ("  " * depth, m.name, m.hide, m.invert))
            if len(n.mask_layers):
                lines.append("%s  active mask %d" % ("  " * depth, n.mask_layers.active_mask_index))
            numbers.extend(getattr(n, k) for k in LAYER)
            numbers.extend((*n.tint_color, *n.translation, *n.rotation, *n.scale))
            numbers.extend(x for row in n.matrix_parent_inverse for x in row)
            for f in n.frames:
                d = f.drawing
                if d is None:
                    lines.append("%s  end %d" % ("  " * depth, f.frame_number))
                    continue
                at = known.setdefault(d.as_pointer(), "%s %d" % (n.name, f.frame_number))
                lines.append("%s  frame %d %s %s %s" % ("  " * depth, f.frame_number, f.keyframe_type, f.select, at))
                if at == "%s %d" % (n.name, f.frame_number):
                    out["drawing " + at] = drawing(d, w)

    walk(gp.root_nodes, 0)
    active = gp.layers.active or gp.layer_groups.active
    lines.append("active " + (active.name if active else ""))
    lines.append("autolock %s" % gp.use_autolock_layers)
    out["tree"] = items.text(lines)
    out["numbers"] = items.values(numbers, w)
    for a in gp.attributes:
        if a.name.startswith("my "):
            data, size, _kind = items.attribute_array(a, len(a.data))
            out["attribute " + a.name] = items.values(data, w, size)
    slots = ["%s" % (m.name if m else "") for m in gp.materials]
    out["materials"] = items.text(["%d of %d" % (ob.active_material_index, len(slots))] + slots)
    out["groups"] = items.text([g.name for g in ob.vertex_groups])
    out.update(weights(ob, w))
    return out


def drawing(d, w):
    if len(d.curve_offsets) < 2:
        return {"kind": "curves", "offsets": w.array([0], "i32"), "positions": w.array([]), "attributes": items.attributes(d, w, {a.name for a in d.attributes})}
    offsets = numpy.empty(len(d.curve_offsets), numpy.int32)
    d.curve_offsets.foreach_get("value", offsets)
    at = d.attributes.get("position")
    # Blender leaves whatever was in memory in the handles of curves that are not Bézier curves, or have one point.
    kinds = numpy.zeros(len(offsets) - 1, numpy.int8)
    if "curve_type" in d.attributes:
        d.attributes["curve_type"].data.foreach_get("value", kinds)
    straight = numpy.repeat((kinds != 2) | (numpy.diff(offsets) == 1), numpy.diff(offsets))
    was = []
    for name, size in (("handle_left", 3), ("handle_right", 3), ("handle_type_left", 1), ("handle_type_right", 1)):
        a = d.attributes.get(name)
        if a and straight.any():
            field = "vector" if size == 3 else "value"
            values = numpy.empty(len(a.data) * size, numpy.float32 if size == 3 else numpy.int8)
            a.data.foreach_get(field, values)
            was.append((a.data, field, values.copy()))
            values[numpy.repeat(straight, size)] = 0
            a.data.foreach_set(field, values)
    # When a stroke was drawn is up to the clock.
    for name in ("delta_time", "init_time") if bpy.context.scene.get("draws") else ():
        if name in d.attributes:
            d.attributes[name].data.foreach_set("value", numpy.zeros(len(d.attributes[name].data), numpy.float32))
    out = {"kind": "curves", "offsets": w.array(offsets, "i32"),
            "positions": w.array(items.attribute_array(at, len(at.data))[0]),
            "attributes": items.attributes(d, w, {a.name for a in d.attributes})}
    for data, field, values in was:
        data.foreach_set(field, values)
    return out


SETTINGS = ("hide", "lock", "ghost", "pass_index", "mode", "stroke_style", "fill_style", "alignment_mode", "use_overlap_strokes",
            "use_stroke_holdout", "use_fill_holdout")


TOOLS = ("gpencil_selectmode_edit", "use_gpencil_select_mask_point", "use_gpencil_select_mask_stroke", "use_gpencil_select_mask_segment",
         "use_gpencil_vertex_select_mask_point", "use_gpencil_vertex_select_mask_stroke", "use_gpencil_vertex_select_mask_segment")


def everything(w):
    obs = sorted(bpy.data.objects, key=lambda o: o.name)
    active = bpy.context.view_layer.objects.active
    out = {"scene": items.text(["%s %s" % (o.name, o.type) for o in obs] + ["active " + (active.name if active else "")] +
                               ["selected " + " ".join(o.name for o in obs if o.select_get())])}
    looks = [m for m in sorted(bpy.data.materials, key=lambda m: m.name) if m.grease_pencil and not m.library]
    tools = bpy.context.scene.tool_settings
    out["tools"] = items.text(["%s %s" % (k, getattr(tools, k)) for k in TOOLS])
    out["cursor"] = items.values(bpy.context.scene.cursor.location, w, 3)
    out["looks"] = items.text(["%s %s" % (m.name, " ".join(str(getattr(m.grease_pencil, k)) for k in SETTINGS)) for m in looks])
    out["colours"] = items.values([x for m in looks for x in (*m.grease_pencil.color, *m.grease_pencil.fill_color)], w, 4)
    for ob in obs:
        for key, item in state(ob, w).items():
            out[ob.name + " " + key] = item
    return out


BRUSH = {"falloff": "curve_distance_falloff_preset", "size": "size", "unprojected_size": "unprojected_size", "strength": "strength", "spacing": "spacing", "color": "color", "weight": "weight",
         "use_pressure_size": "use_pressure_size", "use_pressure_strength": "use_pressure_strength"}
SETTING = {"smooth_factor": "pen_smooth_factor", "smooth_steps": "pen_smooth_steps", "subdivision_steps": "pen_subdivision_steps",
           "simplify_pixels": "simplify_pixel_threshold", "use_postprocess": "use_settings_postprocess", "eraser_strength_factor": "eraser_strength_factor",
           "auto_remove_fill_guides": "use_auto_remove_fill_guides", "use_keep_caps_eraser": "use_keep_caps_eraser", "use_cyclic": "use_cyclic_stroke"}
RANDOM = {"random_size": ("gs", "random_pressure", "radius"), "random_strength": ("gs", "random_strength", "strength"), "random_rotation": ("gs", "uv_random", "uv"),
          "random_hue": ("brush", "hue_jitter", "hue"), "random_saturation": ("brush", "saturation_jitter", "sat"), "random_value": ("brush", "value_jitter", "val")}
CURVE = {"size_curve": "curve_sensitivity", "strength_curve": "curve_strength", "jitter_curve": "curve_jitter"}


def put_curve(curve, value):
    points = curve.curves[0].points
    while len(points) > 2:
        points.remove(points[1])
    for _ in value[2:]:
        points.new(.5, .5)
    for p, at in zip(points, value):
        p.location = at
    curve.update()


def take_brush(case):
    """Makes a brush of Blender the active one, with the settings of the case."""
    kind = case.get("kind", "draw")
    done = bpy.ops.brush.asset_activate(asset_library_type="ESSENTIALS", relative_asset_identifier="brushes/essentials_brushes-gp_%s.blend/Brush/%s" % (kind, case["brush"]))
    assert done == {"FINISHED"}, done
    tools = bpy.context.scene.tool_settings
    brush = getattr(tools, {"draw": "gpencil_paint", "sculpt": "gpencil_sculpt_paint", "vertex": "gpencil_vertex_paint", "weight": "gpencil_weight_paint"}[kind]).brush
    if kind != "draw":
        for key in ("size", "strength", "color", "weight"):
            setattr(brush, "use_unified_" + key, False)
    assert brush.name == case["brush"], brush.name
    gs = brush.gpencil_settings
    for key, value in case.get("settings", {}).items():
        if key in CURVE:
            put_curve(getattr(gs, CURVE[key]), value)
        elif key == "use_color_jitter":
            brush.use_color_jitter = value
        elif key == "use_random":
            gs.use_settings_random = value
        elif key == "jitter":
            gs.pen_jitter = value
        elif key == "use_pressure_jitter":
            gs.use_jitter_pressure = value
        elif key in RANDOM:
            owner, amount, name = RANDOM[key]
            owner = gs if owner == "gs" else brush
            setattr(owner, amount, value["amount"])
            setattr(owner, "use_stroke_random_" + name, value.get("per_stroke", False))
            setattr(owner, "use_random_press_" + name, value.get("use_pressure", False))
        elif key == "falloff_curve":
            brush.curve_distance_falloff_preset = "CUSTOM"
            put_curve(brush.curve_distance_falloff, value)
        elif key == "subtract":
            brush.direction = "SUBTRACT" if value else "ADD"
        elif key == "use_scene_size":
            brush.use_locked_size = "SCENE" if value else "VIEW"
        elif key == "color_mode":
            tools.gpencil_paint.color_mode = value
        elif key == "show_transparent":
            gs.show_fill = not value
        elif key == "fill_inverted":
            gs.fill_direction = "INVERT" if value else "NORMAL"
        elif key == "use_flat_caps":
            gs.caps_type = "FLAT" if value else "ROUND"
        elif key in BRUSH:
            setattr(brush, BRUSH[key], value)
        else:
            setattr(gs, SETTING.get(key, key), value)
    return brush


def record(case, shapes):
    return [{"name": "", "mouse": p[:2], "mouse_event": p[:2], "pressure": p[2], "time": p[3], "size": 10, "location": (0, 0, 0), "x_tilt": 0, "y_tilt": 0, "is_start": i == 0}
            for i, p in enumerate(shapes["lines"][case["line"]])]


def open_view(case):
    """Opens the file with the view of a case, and makes sure that the port looks through the same one."""
    bpy.ops.wm.open_mainfile(filepath=case["blend"], load_ui=True)
    with drivers.window_override(), open(case["views"]) as f:
        rv, region, want = bpy.context.region_data, bpy.context.region, json.load(f)[case["view"]]
        got = [x for m in (rv.view_matrix, rv.window_matrix) for col in m.transposed() for x in col]
        assert (region.width, region.height) == (want["width"], want["height"]) and numpy.allclose(got, want["view"] + want["window"], atol=1e-7), "views.json is not of this Blender"


def draw(case, w):
    """Draws a recorded stroke."""
    return seen({**case, "feature": "op.grease_pencil.brush_stroke"}, w)


def seen(case, w):
    """Runs an operator that works on what is in view, in Draw Mode."""
    open_view(case)
    try:
        return run({"mode": "PAINT_GREASE_PENCIL", **case}, w)
    finally:
        # Other cases start from the settings of a new file, and from its view.
        drivers.start()


class Plain:
    """Takes the place of the writer where a state is only compared."""

    def array(self, values, kind="f32"):
        return numpy.asarray(values, numpy.float32).ravel().tolist()


def call(name, props):
    module, op = name.split(".")
    return getattr(getattr(bpy.ops, module), op)("EXEC_DEFAULT", **props)


def prepare(case, shapes):
    """Makes the objects and sets the tools."""
    # Blender moves the selection of the active object along when these change, so they come first.
    tools = bpy.context.scene.tool_settings
    tools.transform_pivot_point = "MEDIAN_POINT"
    bpy.context.scene.cursor.location = case.get("cursor", (0, 0, 0))
    for key in (*TOOLS, "use_grease_pencil_multi_frame_editing", "use_keyframe_insert_auto", "use_gpencil_draw_additive"):
        setattr(tools, key, False if key == "use_keyframe_insert_auto" else tools.bl_rna.properties[key].default)
    set_all(tools, case.get("tools", {}))
    obs = []
    for spec in case["objects"]:
        first = {} if obs else {"active": case["active"]} if "active" in case else {}
        obs.append(add({**spec, **first}, shapes, {} if obs else case.get("change", {})))
    bpy.context.view_layer.objects.active = obs[0]
    for ob in obs:
        ob.select_set(ob is obs[0] or ob.name in case.get("selected", ()))
    bpy.context.scene.frame_set(case.get("frame", 1))
    return obs


def enter(case, obs):
    """Goes to the mode of a case and does what comes before. In a 3D view."""
    if "mode" in case:
        bpy.ops.object.mode_set(mode=case["mode"])
    for op, props in case.get("before", ()):
        if op:
            call(op, props)
            continue
        if "copy" in props:
            had = obs[0].mode
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.grease_pencil.copy()
            bpy.ops.object.mode_set(mode=had)
        if "active" in props:
            activate(obs[0].data, props["active"])
        if "matrix" in props:
            obs[0].matrix_world = drivers.matrix(props["matrix"])
        if "frame" in props:
            bpy.context.scene.frame_set(props["frame"])
        bpy.context.view_layer.update()
    if "brush" in case:
        tools = bpy.context.scene.tool_settings
        bpy.context.scene["draws"] = True
        take_brush(case)
        tools.gpencil_sculpt.lock_axis = case.get("plane", "VIEW")
        for key in ("layer_active", "stroke", "layer_stroke", "material_stroke", "material_active"):
            setattr(tools.gpencil_sculpt, "use_automasking_" + key, case.get("mask", {}).get(key, False))
        tools.gpencil_sculpt.use_thickness_curve = "shape_curve" in case
        if "shape_curve" in case:
            put_curve(tools.gpencil_sculpt.thickness_primitive_curve, case["shape_curve"])


def leave(w):
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    return everything(w)


def run(case, w):
    with open(case["shapes"]) as f:
        shapes = json.load(f)
    obs = prepare(case, shapes)
    with drivers.window_override():
        enter(case, obs)
        props = dict(case.get("props", {}))
        for p in props.get("path", ()):
            p["name"] = ""
        if "line" in case:
            props["stroke"] = record(case, shapes)
        before = everything(Plain())
        for _ in range(case.get("times", 1)):
            strokes = [props["stroke"]] if "stroke" in props else [None]
            if case.get("one_by_one"):
                strokes = [[props["stroke"][0], p] for p in props["stroke"][1:]]
            for stroke in strokes:
                result = call(case["feature"][3:], {**props, "stroke": stroke} if stroke else props)
                bpy.context.view_layer.update()
            if "FINISHED" not in result:
                raise RuntimeError("the operator answered %s" % sorted(result))
        for op, props in case.get("after", ()):
            call(op, props)
        out = leave(w)
    return {"out": out, "changed": everything(Plain()) != before}
