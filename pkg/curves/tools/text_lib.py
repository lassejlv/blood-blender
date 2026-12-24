# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared by text.py and clicks.py: text objects with their settings in a fixture, and Blender's edit mode."""
import ctypes
import os
import struct
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fixture_lib import *
from mathutils import Matrix

FOLDER = os.path.join(FIXTURES, "fonts")
ALIGN_X = ["LEFT", "CENTER", "RIGHT", "JUSTIFY", "FLUSH"]
ALIGN_Y = ["TOP_BASELINE", "TOP", "CENTER", "BOTTOM_BASELINE", "BOTTOM"]
OVERFLOW = ["NONE", "SCALE", "TRUNCATE"]
SETTINGS = [("size", 1.0), ("shear", 0.0), ("small_caps_scale", 0.75), ("offset_x", 0.0), ("offset_y", 0.0),
            ("space_character", 1.0), ("space_word", 1.0), ("space_line", 1.0), ("underline_position", 0.0),
            ("underline_height", 0.05)]
FACES = ["font", "font_bold", "font_italic", "font_bold_italic"]
scene = bpy.context.scene.collection
builtin = bpy.data.curves.new("x", "FONT").font
materials = [bpy.data.materials.new("m%d" % i) for i in range(4)]
loaded = {"builtin": builtin}
w = None


def start(name):
    """The fixture that `make` writes to."""
    global w
    w = Writer(name)
    return w


def font(name):
    if name not in loaded:
        loaded[name] = bpy.data.fonts.load(os.path.join(FOLDER, name))
    return loaded[name]


def fnv(data):
    h = 0x811C9DC5
    for b in data:
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def bevel_points(s):
    """The evaluated points of a spline as `BKE_curve_bevelList_make` puts them: a cyclic Bezier spline starts
    at its last point."""
    if s.type == "POLY":
        return [v for p in s.points for v in p.co[:3]]
    f32, points, n = np.float32, s.bezier_points, s.resolution_u
    pairs = list(zip(points, points[1:]))
    if s.use_cyclic_u:
        pairs.insert(0, (points[-1], points[0]))
    out = []
    for a, b in pairs:
        axes = []
        for k in range(3):  # BKE_curve_forward_diff_bezier
            q0, q1, q2, q3 = (f32(v[k]) for v in (a.co, a.handle_right, b.handle_left, b.co))
            f = f32(n)
            t1 = f32(3) * (q1 - q0) / f
            f *= f
            t2 = f32(3) * (q0 - f32(2) * q1 + q2) / f
            f *= f32(n)
            t3 = (q3 - q0 + f32(3) * (q1 - q2)) / f
            q1, q2, q3 = t1 + t2 + t3, f32(2) * t2 + f32(6) * t3, f32(6) * t3
            row = []
            for _ in range(n):
                row.append(q0)
                q0, q1, q2 = q0 + q1, q1 + q2, q2 + q3
            axes.append(row)
        out += [v for p in zip(*axes) for v in p]
    if not s.use_cyclic_u:
        out += list(points[-1].co)
    return out


def make(name, body, fonts=("plain.ttf",), styles=None, boxes=None, align_x="LEFT", align_y="TOP_BASELINE",
         overflow="NONE", path=None, matrix=None, **settings):
    """A text object, and its settings as lines of the fixture. `styles` has (kern, material, flags) for each
    character, where the flags are 1 bold, 2 italic, 4 underlined and 8 small capitals."""
    cu = bpy.data.curves.new("t", "FONT")
    cu.body = body
    for m in materials:
        cu.materials.append(m)
    ob = bpy.data.objects.new("t", cu)
    scene.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    cu.align_x, cu.align_y, cu.overflow = align_x, align_y, overflow
    for face, f in zip(FACES, list(fonts) + [None] * 4):
        setattr(cu, face, font(f) if f else None)
    for key, v in settings.items():
        setattr(cu, key, v)
    for _ in range(len(boxes or [1]) - 1):
        bpy.ops.font.textbox_add()
    for tb, (x, y, width, height) in zip(cu.text_boxes, boxes or []):
        tb.x, tb.y, tb.width, tb.height = x, y, width, height
    for f, (kern, material, flags) in zip(cu.body_format, styles or []):
        f.kerning, f.material_index = kern, material
        f.use_bold, f.use_italic, f.use_underline, f.use_small_caps = (bool(flags & k) for k in (1, 2, 4, 8))
    if matrix:
        ob.matrix_world = matrix
    w.case(name)
    w.i("chars", [ord(c) for c in body])
    w.lines.append("fonts s 4 " + " ".join([f or "-" for f in (list(fonts) + [None] * 4)[:4]]))
    if styles:
        w.f("kern", [f.kerning for f in cu.body_format])
        w.i("material", [s[1] for s in styles])
        w.i("flags", [s[2] for s in styles])
    w.f("settings", [getattr(cu, k) for k, _ in SETTINGS])
    w.i("modes", [ALIGN_X.index(align_x), ALIGN_Y.index(align_y), OVERFLOW.index(overflow)])
    w.f("boxes", [v for tb in cu.text_boxes for v in (tb.x, tb.y, tb.width, tb.height)])
    if path:
        cu.follow_curve = path
        bpy.context.view_layer.update()
        w.f("path", bevel_points(path.data.splines[0]))
        w.i("cyclic", [path.data.splines[0].use_cyclic_u])
        w.f("curve_matrix", [v for c in path.matrix_world.to_3x3().transposed() for v in c])
        w.f("text_inverse", [v for c in ob.matrix_world.inverted().to_3x3().transposed() for v in c])
    return ob


def path(kind, points, cyclic, scale=(1, 1, 1), turn=0.0):
    cu = bpy.data.curves.new("p", "CURVE")
    cu.dimensions = "3D"
    s = cu.splines.new(kind)
    if kind == "BEZIER":
        s.bezier_points.add(len(points) - 1)
        for b, p in zip(s.bezier_points, points):
            b.co, b.handle_left_type, b.handle_right_type = p, "AUTO", "AUTO"
        s.resolution_u = 5
    else:
        s.points.add(len(points) - 1)
        for b, p in zip(s.points, points):
            b.co = (*p, 1)
    s.use_cyclic_u = cyclic
    ob = bpy.data.objects.new("p", cu)
    scene.objects.link(ob)
    ob.matrix_world = Matrix.Rotation(turn, 4, "Z") @ Matrix.Diagonal((*scale, 1))
    return ob


def offset_of(struct_name, member):
    file = os.path.join(tempfile.mkdtemp(), "x.blend")
    bpy.ops.wm.save_as_mainfile(filepath=file, compress=False, copy=True)
    d = open(file, "rb").read()
    at = d.index(b"SDNANAME") + 8

    def strings(at):
        n, = struct.unpack_from("<i", d, at)
        out, at = [], at + 4
        for _ in range(n):
            end = d.index(b"\0", at)
            out.append(d[at:end].decode())
            at = end + 1
        return out, at

    base = d.index(b"SDNANAME")
    names, at = strings(at)
    at = d.index(b"TYPE", at) + 4
    types, at = strings(at)
    at = d.index(b"TLEN", at) + 4
    sizes = struct.unpack_from("<%dH" % len(types), d, at)
    at = d.index(b"STRC", at) + 4
    count, = struct.unpack_from("<i", d, at)
    at += 4
    for _ in range(count):
        t, n = struct.unpack_from("<HH", d, at)
        at += 4
        where = 0
        for _ in range(n):
            mt, mn = struct.unpack_from("<HH", d, at)
            at += 4
            name = names[mn]
            if types[t] == struct_name and name.strip("*") == member:
                return where
            size = 8 if name[0] in "*(" else sizes[mt]
            for k in name.split("[")[1:]:
                size *= int(k[:-1])
            where += size
    raise KeyError(member)


EDITFONT = offset_of("Curve", "editfont")


class EditFont(ctypes.Structure):
    _fields_ = [("textbuf", ctypes.c_void_p), ("info", ctypes.c_void_p), ("font_size_eval", ctypes.c_float),
                ("textcurs", ctypes.c_float * 8), ("selboxes", ctypes.c_void_p), ("selboxes_len", ctypes.c_int),
                ("len", ctypes.c_int), ("pos", ctypes.c_int), ("selstart", ctypes.c_int), ("selend", ctypes.c_int),
                ("flag", ctypes.c_int)]


def edit_font(ob):
    """The `EditFont` of a text object in edit mode."""
    return EditFont.from_address(ctypes.c_void_p.from_address(ob.data.as_pointer() + EDITFONT).value)
