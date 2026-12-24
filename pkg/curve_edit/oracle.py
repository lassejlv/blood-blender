# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs an operator on curves, surfaces, texts or metaballs in the real Blender.

A case has: objects, a list of
    {"name", "kind": "CURVE", "SURFACE", "FONT" or "META", "make": [[operator, props], ..], "splines": [..], "elements": [..],
     "text": {..}, "data": {property: value, or "@object"}, "matrix": [16 numbers, row by row], "slots" and "slot": how many materials and which is active, "active": [spline, point],
     "modifiers": [[type, props], ..]}
edit (whether they are in edit mode), before (operators that run first), feature, props, times, and show: whether the
evaluated geometry is compared too. view is the rotation of the view as w, x, y, z. Without a feature that is an operator only the geometry is compared.

A spline has type and points: for BEZIER [x, y, z], or nine numbers with both handles, for the others [x, y, z, w]. handles
is a type for each point or a pair of them, and tilt, weight and radius a number for each. select has a number for
each point: 1, or for BEZIER the sum of 1 for the left handle, 2 for the point and 4 for the right handle. hidden lists points.
like takes everything that is not given from the spline of that name in the file shapes. Anything else is a property
of the spline. A spline that make added is changed instead of being made.
"""
import ctypes
import json
import os

import bpy
import numpy
from mathutils import Quaternion

import drivers
import items

SPLINE = ("point_count_u", "point_count_v", "order_u", "order_v", "resolution_u", "resolution_v", "use_cyclic_u", "use_cyclic_v",
          "use_endpoint_u", "use_endpoint_v", "use_bezier_u", "use_bezier_v", "use_smooth", "hide", "material_index")
TYPES = ("POLY", "BEZIER", "NURBS")
HANDLES = ("FREE", "VECTOR", "ALIGNED", "AUTO")
FORMAT = ("use_bold", "use_italic", "use_underline", "use_small_caps", "material_index", "kerning")
DATA = ("use_path", "resolution_u", "resolution_v", "extrude", "bevel_depth", "use_auto_texspace")
ELEMENT = ("radius", "size_x", "size_y", "size_z", "stiffness", "use_negative", "select", "hide")
KINDS = ("BALL", "CAPSULE", "PLANE", "ELLIPSOID", "CUBE")


def private(cu, name):
    """A number that Python does not show, found by the ones beside it. DNA_curve_types.h: pathlen is followed by two
    shorts, an int, three floats, four shorts, actnu and actvert; and xof by yof, linewidth, pos, selstart and selend."""
    def find(prop, magic, kind):
        had = getattr(cu, prop)
        setattr(cu, prop, magic)
        raw = ctypes.string_at(cu.as_pointer(), 1000)
        at = raw.index(numpy.array([magic], kind).tobytes())
        setattr(cu, prop, had)
        return at
    if name == "actvert":
        at = find("path_duration", 987653, numpy.int32) + 36
    else:
        at = find("offset_x", 43.217, numpy.float32) + 12 + 4 * ("pos", "selstart", "selend").index(name)
    return ctypes.c_int32.from_address(cu.as_pointer() + at)


def call(name, props):
    module, op = name.split(".")
    return getattr(getattr(bpy.ops, module), op)("EXEC_DEFAULT", **props)


def set_spline(cu, i, spec):
    if i < len(cu.splines):
        s = cu.splines[i]
    else:
        s = cu.splines.new(spec["type"])
        n = len(spec["points"])
        (s.bezier_points if spec["type"] == "BEZIER" else s.points).add(n - 1)
    bezier = s.type == "BEZIER"
    points = s.bezier_points if bezier else s.points
    if "points" in spec:
        rows = numpy.array(spec["points"], numpy.float32)
        if bezier:
            if rows.shape[1] == 3:
                rows = numpy.concatenate((rows, rows, rows), 1)
            for k, name in enumerate(("handle_left", "co", "handle_right")):
                points.foreach_set(name, rows[:, k * 3:k * 3 + 3].ravel())
        else:
            points.foreach_set("co", rows.ravel())
    if "handles" in spec:
        for p, h in zip(points, spec["handles"]):
            pair = [h, h] if isinstance(h, str) else h
            p.handle_left_type, p.handle_right_type = pair
        if "points" in spec:
            for k, name in enumerate(("handle_left", "co", "handle_right")):
                points.foreach_set(name, rows[:, k * 3:k * 3 + 3].ravel())
    for key, name in (("tilt", "tilt"), ("weight", "weight_softbody"), ("radius", "radius")):
        if key in spec:
            points.foreach_set(name, spec[key])
    if "select" in spec:
        for p, on in zip(points, spec["select"]):
            if bezier:
                p.select_left_handle, p.select_control_point, p.select_right_handle = bool(on & 1), bool(on & 2), bool(on & 4)
            else:
                p.select = bool(on)
    for k in spec.get("hidden", ()):
        points[k].hide = True
    for key, value in spec.items():
        if key in SPLINE or key.endswith("_interpolation"):
            setattr(s, key, value)
    # Lets the handles go where their types want them.
    if bezier and len(points):
        points[0].co = points[0].co


def set_text(cu, spec):
    if "body" in spec:
        cu.body = spec["body"]
    for i, f in enumerate(spec.get("format", ())):
        for key, value in f.items():
            setattr(cu.body_format[i], key, value)
    for i, box in enumerate(spec.get("boxes", ())):
        while len(cu.text_boxes) <= i:
            with drivers.window_override():
                bpy.ops.font.textbox_add()
        for key, value in zip(("x", "y", "width", "height"), box):
            setattr(cu.text_boxes[i], key, value)
    if "active_box" in spec:
        cu.active_textbox = spec["active_box"]
    if "font" in spec:
        cu.font = bpy.data.fonts.load(spec["font"], check_existing=True)
    for key, value in spec.get("edit_format", {}).items():
        setattr(cu.edit_format, key, value)
    if "cursor" in spec:
        for name, value in zip(("pos", "selstart", "selend"), spec["cursor"]):
            private(cu, name).value = value


def add(spec):
    name, kind = spec["name"], spec["kind"]
    bpy.ops.object.select_all(action="DESELECT")
    if kind == "META":
        ob = drivers.add_object(name, bpy.data.metaballs.new(name))
    else:
        ob = drivers.add_object(name, bpy.data.curves.new(name, kind))
        if kind == "CURVE":
            ob.data.dimensions = "3D"
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    if "make" in spec:
        with drivers.window_override():
            bpy.ops.object.mode_set(mode="EDIT")
            for op, props in spec["make"]:
                call(op, props)
            bpy.ops.object.mode_set(mode="OBJECT")
    if "matrix" in spec:
        ob.matrix_world = drivers.matrix(spec["matrix"])
    for i, s in enumerate(spec.get("splines", ())):
        set_spline(ob.data, i, s)
    for e in spec.get("elements", ()):
        new = ob.data.elements.new(type=e.get("type", "BALL"))
        for key, value in e.items():
            if key != "type":
                setattr(new, key, value)
    for i in range(spec.get("slots", 0)):
        ob.data.materials.append(bpy.data.materials.new("Slot"))
        ob.active_material_index = spec["slot"]
    if "text" in spec:
        set_text(ob.data, spec["text"])
    if "active" in spec:
        s, p = spec["active"]
        ob.data.splines.active = ob.data.splines[s] if s >= 0 else None
        private(ob.data, "actvert").value = p
    return ob


def state(ob, w):
    out = {"matrix": items.transforms([ob.matrix_world], w)}
    data = ob.data
    if ob.type == "META":
        rows = [[KINDS.index(e.type), *e.co, *e.rotation, *(getattr(e, k) for k in ELEMENT)] for e in data.elements]
        out["elements"] = items.values([x for r in rows for x in r], w, 16)
        return out
    out["data"] = items.values([data.dimensions == "3D", *(getattr(data, k) for k in DATA),
                                # Python works the automatic one out while it reads, so it says nothing about the data.
                                *([0] * 6 if data.use_auto_texspace else [*data.texspace_location, *data.texspace_size])], w)
    if ob.type == "FONT":
        out["body"] = items.text(data.body.split("\n"))
        out["format"] = items.values([getattr(f, k) for f in [*data.body_format, data.edit_format] for k in FORMAT], w, 6)
        out["boxes"] = items.values([x for b in data.text_boxes for x in (b.x, b.y, b.width, b.height)], w, 4)
        out["cursor"] = items.values([private(data, k).value for k in ("pos", "selstart", "selend")] + [data.active_textbox, ob.active_material_index], w)
        out["fonts"] = items.text([file_name(getattr(data, k)) for k in ("font", "font_bold", "font_italic", "font_bold_italic")])
        return out
    out["splines"] = items.values([x for s in data.splines for x in (TYPES.index(s.type), *(getattr(s, k) for k in SPLINE))], w, 16)
    rows = [[*p.handle_left, *p.co, *p.handle_right, p.tilt, p.weight_softbody, p.radius, p.select_left_handle, p.select_control_point,
             p.select_right_handle, p.hide, HANDLES.index(p.handle_left_type), HANDLES.index(p.handle_right_type)]
            for s in data.splines for p in s.bezier_points]
    out["bezier"] = items.values([x for r in rows for x in r], w, 18)
    rows = [[*p.co, p.tilt, p.weight_softbody, p.radius, p.select, p.hide] for s in data.splines for p in s.points]
    out["points"] = items.values([x for r in rows for x in r], w, 9)
    active = data.splines.active
    out["active"] = items.values([next((i for i, s in enumerate(data.splines) if s == active), -1), private(data, "actvert").value], w)
    return out


def file_name(font):
    """Which file a font comes from, or nothing for the font in the program."""
    return "" if font is None or font.filepath == "<builtin>" else os.path.basename(font.filepath)


def everything(w):
    names = sorted(ob.name for ob in bpy.data.objects)
    active = bpy.context.view_layer.objects.active
    out = {"scene": items.text(["%s %s" % (n, bpy.data.objects[n].data.name if bpy.data.objects[n].data else "") for n in names] +
                               ["active " + (active.name if active else ""), "selected " + " ".join(sorted(o.name for o in bpy.context.selected_objects))] +
                               ["font %s %s" % (f.name, file_name(f)) for f in sorted(bpy.data.fonts, key=lambda f: f.name) if file_name(f)])}
    for name in names:
        for key, item in state(bpy.data.objects[name], w).items():
            out[name + " " + key] = item
    return out


class Plain:
    """Takes the place of the writer where a state is only compared."""

    def array(self, values, kind="f32"):
        return numpy.asarray(values, numpy.float32).ravel().tolist()


def prepare(case):
    """Makes the objects of a case, with the first one active, and all of its type selected."""
    if "shapes" in case:
        with open(case["shapes"]) as f:
            shapes = json.load(f)
        for spec in case["objects"]:
            for i, s in enumerate(spec.get("splines", ())):
                spec["splines"][i] = {**shapes.get(s.pop("like", ""), {}), **s}
    for font in [f for f in bpy.data.fonts if file_name(f)]:
        bpy.data.fonts.remove(font)
    obs = [add(spec) for spec in case.get("objects", ())]
    by_name = {ob.name: ob for ob in obs}
    for ob, spec in zip(obs, case.get("objects", ())):
        for key, value in spec.get("data", {}).items():
            setattr(ob.data, key, by_name[value[1:]] if isinstance(value, str) and value.startswith("@") else value)
        for kind, props in spec.get("modifiers", ()):
            items.set_props(ob.modifiers.new(kind, kind), props, by_name)
    bpy.ops.object.select_all(action="DESELECT")
    if obs:
        bpy.context.view_layer.objects.active = obs[0]
    for ob in obs:
        ob.select_set(ob.type == obs[0].type and not (case.get("edit") and "@" + ob.name in str(case)))


def run(case, w):
    prepare(case)
    feature = case["feature"]
    changed = True
    with drivers.window_override():
        # Without a window Blender crashes when it updates a view. DNA_view3d_types.h: RegionView3D starts with
        # winmat, viewmat and viewinv, 16 numbers each, column by column.
        numbers = (ctypes.c_float * 48).from_address(bpy.context.region_data.as_pointer())
        view = Quaternion(case.get("view", (1, 0, 0, 0))).to_matrix().to_4x4()
        numbers[16:32] = [x for column in view.transposed().col for x in column]
        numbers[32:48] = [x for column in view.col for x in column]
        if case.get("edit"):
            bpy.ops.object.mode_set(mode="EDIT")
        for op, props in case.get("before", ()):
            call(op, props)
        if feature.startswith("op."):
            before = everything(Plain())
            for _ in range(case.get("times", 1)):
                result = call(feature[3:], case.get("props", {}))
                if "FINISHED" not in result:
                    raise RuntimeError("the operator answered %s" % sorted(result))
            if case.get("edit"):
                now = bpy.context.view_layer.objects.active
                if now.mode == "EDIT":
                    bpy.ops.object.mode_set(mode="OBJECT")
            bpy.context.view_layer.update()
            out = everything(w)
            changed = everything(Plain()) != before
        else:
            out = {}
    if case.get("show"):
        for ob in sorted(bpy.data.objects, key=lambda o: o.name):
            geometry = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).evaluated_geometry()
            if geometry.mesh is not None:
                out[ob.name + " mesh"] = items.mesh(geometry.mesh, w)
            if geometry.curves is not None:
                out[ob.name + " curves"] = items.curves(geometry.curves, w)
    return {"out": out, "changed": changed}
