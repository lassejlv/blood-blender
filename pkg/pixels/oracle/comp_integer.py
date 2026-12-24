# SPDX-License-Identifier: GPL-3.0-or-later
"""Float to Integer, Integer, Boolean and Bit Math, Compare, Random Value, Hash Value, the switches and
the implicit conversions, for pkg/pixels/comp/integer_tests.blood."""
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comp
import place
import pxf
import sheet

W, H = 24, 8


def wide():
    """Red: floats of every size, with NaN, infinities and what does not fit an i32. Green: whole numbers
    from -40 to 40. Blue: whole numbers that fit an i32, up to its ends. Alpha: small floats and zeros."""
    r = np.random.default_rng(21)
    a = np.zeros((H, W, 4))
    a[..., 0] = r.uniform(-1, 1, (H, W)) * 10.0 ** r.integers(0, 12, (H, W))
    a[..., 1] = r.integers(-40, 41, (H, W))
    a[..., 2] = np.round(r.uniform(-1, 1, (H, W)) * 10.0 ** r.integers(1, 9.32, (H, W)))
    a[..., 3] = r.uniform(-2, 2, (H, W)) * (r.integers(0, 4, (H, W)) > 0)
    edges = [np.nan, np.inf, -np.inf, 2.0**31, -(2.0**31), 2.0**31 - 128, -(2.0**31) - 256, 0.5, -0.5, 1.5, -1.5, 2.5, -2.5,
             0.49999997, -0.49999997, -0.0, 1e-40, 16777216, 16777217, 8388609, -8388609.5]
    a[0, :len(edges), 0] = edges
    a[0, 0, 1:] = 0
    a[1, :4, 2] = [2.0**31 - 128, -(2.0**31) + 128, 0, -1]
    return a.astype(np.float32)


class Both(sheet.Sheets, place.Place):
    run = comp.Cases.run

    def want_int(self, name, out):
        """All 32 bits of an Int: the low half and the high half as numbers."""
        low = self.node("FunctionNodeBitMath", {"B": 65535}, {"A": out}, {"operation": "AND"}).outputs[0]
        high = self.node("FunctionNodeBitMath", {"Shift": -16}, {"A": out}, {"operation": "SHIFT"}).outputs[0]
        self.want_in("integer", name, self.node("ShaderNodeCombineXYZ", links={"X": low, "Y": high}).outputs[0])


c = Both()


def node(kind, links, values=None, **props):
    """The first enabled output of a node whose inputs are linked by index, counting enabled ones only."""
    n = c.node(kind, props=props)
    ins = [s for s in n.inputs if s.enabled]
    for i, v in (values or {}).items():
        ins[i].default_value = v
    for i, s in enumerate(links):
        if s is not None:
            c.tree.links.new(s, ins[i])
    return next(s for s in n.outputs if s.enabled)


KINDS = {"Float": "NodeSocketFloat", "Float2": ("NodeSocketVector", 2), "Float3": "NodeSocketVector", "Float4": ("NodeSocketVector", 4),
         "Color": "NodeSocketColor", "Int": "NodeSocketInt", "Int2": ("NodeSocketIntVector3D", 2), "Bool": "NodeSocketBool"}
GROUPS = {}


def convert(out, kind):
    """The Implicit Conversion node. Its vectors always have three numbers: for two or four the value goes
    through the input of a group, which converts the same way."""
    name = KINDS[kind]
    if isinstance(name, str):
        n = c.node("NodeImplicitConversion", props={"socket_idname": name})
        c.tree.links.new(out, n.inputs[0])
        return n.outputs[0]
    if kind not in GROUPS:
        t = GROUPS[kind] = bpy.data.node_groups.new(kind, "CompositorNodeTree")
        for way in ("INPUT", "OUTPUT"):
            t.interface.new_socket("Value", in_out=way, socket_type=name[0]).dimensions = name[1]
        t.links.new(t.nodes.new("NodeGroupInput").outputs[0], t.nodes.new("NodeGroupOutput").inputs[0])
    n = c.tree.nodes.new("CompositorNodeGroup")
    n.node_tree = GROUPS[kind]
    c.tree.links.new(out, n.inputs[0])
    return n.outputs[0]


wides = wide()
pxf.save("comp/wide_24x8", wides)
valued = [sheet.values(W, H, s) for s in (31, 32)]
valued[1][:2] = valued[0][:2] + 0.0004
valued[1][2] = valued[0][2]
for i, v in enumerate(valued):
    pxf.save("comp/pair_%d_24x8" % i, v)
img = c.image(wides)
big, small, whole, tiny = c.split(img)[0], c.split(img)[1], c.split(img)[2], c.split(convert(img, "Color"))[0]
a, b = c.image(valued[0]), c.image(valued[1])
x, y, z = c.split(a)[:3]

for mode in ("ROUND", "FLOOR", "CEILING", "TRUNCATE"):
    c.want_int("to int " + mode, node("FunctionNodeFloatToInt", (big,), rounding_mode=mode))
    c.want_in("number", "to int " + mode, node("FunctionNodeFloatToInt", (big,), rounding_mode=mode), "FLOAT")
hashed = node("FunctionNodeHashValue", (big, small), data_type="FLOAT")
OPS = [e.identifier for e in c.node("FunctionNodeIntegerMath").bl_rna.properties["operation"].enum_items]
for op in OPS:
    c.want_int(op, node("FunctionNodeIntegerMath", {"MULTIPLY_ADD": (whole, small, whole)}.get(
        op, (whole,) if op in ("ABSOLUTE", "NEGATE", "SIGN") else (whole, small)), operation=op))
    if op not in ("ABSOLUTE", "NEGATE", "SIGN"):
        c.want_int(op + " small", node("FunctionNodeIntegerMath", (small, x), {2: 7} if op == "MULTIPLY_ADD" else None, operation=op))
        c.want_int(op + " hash", node("FunctionNodeIntegerMath", (hashed, whole), {2: -5} if op == "MULTIPLY_ADD" else None, operation=op))
for op in ("AND", "OR", "XOR", "NOT", "SHIFT", "ROTATE"):
    c.want_int("bit " + op, node("FunctionNodeBitMath", (hashed,) if op == "NOT" else (hashed, small), operation=op))
    c.want_int("bit whole " + op, node("FunctionNodeBitMath", (whole,) if op == "NOT" else (whole, small), operation=op))
c.want_int("bit SHIFT 32", node("FunctionNodeBitMath", (hashed, node("FunctionNodeIntegerMath", (small,), {1: 8}, operation="ADD")), operation="SHIFT"))
for op in ("AND", "OR", "NOT", "NAND", "NOR", "XNOR", "XOR", "IMPLY", "NIMPLY"):
    c.want_in("number", "bool " + op, node("FunctionNodeBooleanMath", (x,) if op == "NOT" else (x, y), operation=op), "FLOAT")
c.want_in("number", "bool hash", node("FunctionNodeBooleanMath", (hashed,), {1: True}, operation="AND"), "FLOAT")

ORDER = ("LESS_THAN", "LESS_EQUAL", "GREATER_THAN", "GREATER_EQUAL", "EQUAL", "NOT_EQUAL")


def compare(name, links, values=None, **props):
    c.want_in("number", "compare " + name, node("FunctionNodeCompare", links, values, **props), "FLOAT")


for op in ORDER:
    e = op in ORDER[4:]
    compare("FLOAT " + op, (x, y), {2: 0.001} if e else None, data_type="FLOAT", operation=op)
    compare("INT " + op, (x, y), data_type="INT", operation=op)
    compare("INT hash " + op, (hashed, whole), data_type="INT", operation=op)
    for mode in ("ELEMENT", "LENGTH", "AVERAGE", "DOT_PRODUCT", "DIRECTION"):
        three = {"DOT_PRODUCT": 0.9, "DIRECTION": 1.2}.get(mode)
        v = {2: three} if three else {}
        if e:
            v[3 if three else 2] = 0.3 if three else 0.001
        compare("VECTOR %s %s" % (mode, op), (a, b), v, data_type="VECTOR", mode=mode, operation=op)
        if three:
            compare("VECTOR %s %s images" % (mode, op), (a, b, x, y) if e else (a, b, x), data_type="VECTOR", mode=mode, operation=op)
for op in ("EQUAL", "NOT_EQUAL", "BRIGHTER", "DARKER"):
    compare("RGBA " + op, (a, b), {2: 0.001} if "EQUAL" in op else None, data_type="RGBA", operation=op)
compare("FLOAT EQUAL epsilon", (x, y, z), data_type="FLOAT", operation="EQUAL")
compare("FLOAT NOT_EQUAL nan", (big, big, x), data_type="FLOAT", operation="NOT_EQUAL")

c.want_in("number", "random FLOAT", node("FunctionNodeRandomValue", (None, None, whole, small), data_type="FLOAT"))
c.want_in("number", "random FLOAT range", node("FunctionNodeRandomValue", (x, y, hashed), {3: 5}, data_type="FLOAT"))
c.want_in("number", "random BOOLEAN", node("FunctionNodeRandomValue", (None, whole, small), {0: 0.5}, data_type="BOOLEAN"), "FLOAT")
c.want_in("number", "random BOOLEAN range", node("FunctionNodeRandomValue", (x, whole), {2: -3}, data_type="BOOLEAN"), "FLOAT")
c.want_int("random INT", node("FunctionNodeRandomValue", (None, None, whole, small), data_type="INT"))
c.want_int("random INT range", node("FunctionNodeRandomValue", (whole, small, hashed), {3: 5}, data_type="INT"))
c.want_int("random INT all", node("FunctionNodeRandomValue", (None, None, whole), {0: -(2**31), 1: 2**31 - 1}, data_type="INT"))
c.want_in("integer", "random VECTOR", node("FunctionNodeRandomValue", (None, None, whole, small), data_type="FLOAT_VECTOR"))
c.want_in("integer", "random VECTOR range", node("FunctionNodeRandomValue", (a, b, hashed), {3: 5}, data_type="FLOAT_VECTOR"))
for kind, image in (("FLOAT", x), ("INT", whole), ("VECTOR", a), ("RGBA", a)):
    c.want_int("hash " + kind, node("FunctionNodeHashValue", (image, small), data_type=kind))
    c.want_in("number", "hash " + kind, node("FunctionNodeHashValue", (image,), {1: 3}, data_type=kind), "FLOAT")

first = convert(img, "Color")
for source in KINDS:
    got = convert(big, "Float") if source == "Float" else convert(first, source)
    for kind in KINDS:
        c.want_in("convert", "%s %s" % (source, kind), convert(got, kind), "RGBA")

# Domains.
photo, wild, factor = [c.named(n) for n in ("photo", "wild", "factor")]


def moved(image, xx, yy, angle, scale):
    return c.node("CompositorNodeTransform", {"X": xx, "Y": yy, "Angle": math.radians(angle), "Scale": scale}, {"Image": image}).outputs[0]


tilted = moved(photo, 4.5, -2.6, 33, 1.4)


def alone(name, out):
    c.want(name, out, "RGBA")


for kind in KINDS:
    alone("convert_tilted_%s" % kind, convert(tilted, kind))
whole_moved = c.node("CompositorNodeTranslate", {"X": 3.5, "Y": -2.25}, {"Image": convert(factor, "Color")}).outputs[0]
alone("to_int_tilted", node("FunctionNodeFloatToInt", (tilted,), rounding_mode="FLOOR"))
ints = node("FunctionNodeIntegerMath", (convert(wild, "Int"),), {1: 1}, operation="ADD")
alone("int_onto_photo", node("FunctionNodeIntegerMath", (photo, ints), operation="SUBTRACT"))
alone("compare_epsilon", node("FunctionNodeCompare", (None, None, factor), {0: 0.5, 1: 1.5}, data_type="FLOAT", operation="EQUAL"))
alone("random_id", node("FunctionNodeRandomValue", (None, None, convert(wild, "Int"), photo), data_type="FLOAT"))
alone("random_seed", node("FunctionNodeRandomValue", (None, None, None, whole_moved), data_type="FLOAT"))


def switch(on, links, kind="RGBA", values=None):
    n = c.node("GeometryNodeSwitch", {0: on} if isinstance(on, bool) else None, {} if isinstance(on, bool) else {0: on}, {"input_type": kind})
    for i, s in enumerate(links):
        if s is not None:
            c.tree.links.new(s, n.inputs[1 + i])
    for i, v in (values or {}).items():
        n.inputs[1 + i].default_value = v
    return n.outputs[0]


one = node("ShaderNodeValue", ())
one.default_value = 0.25
minus = node("ShaderNodeValue", ())
minus.default_value = -0.25
alone("switch_off", switch(False, (photo, wild)))
alone("switch_on", switch(True, (photo, wild)))
alone("switch_tilted", switch(True, (photo, tilted)))
alone("switch_onto", c.onto(wild, switch(True, (photo, tilted))))
alone("switch_image", switch(photo, (photo, wild)))
alone("switch_float", switch(True, (photo, wild), "FLOAT"))
alone("switch_int", switch(one, (photo, wild), "INT"))
alone("switch_minus", switch(minus, (photo, wild), "VECTOR"))
c.value("switches", switch(True, (photo, None), "RGBA", {1: (0.1, 0.2, 0.3, 0.4)}))


def index_switch(index, links, kind="RGBA"):
    n = c.node("GeometryNodeIndexSwitch", props={"data_type": kind})
    n.index_switch_items.new()
    if isinstance(index, int):
        n.inputs[0].default_value = index
    else:
        c.tree.links.new(index, n.inputs[0])
    for i, s in enumerate(links):
        c.tree.links.new(s, n.inputs[1 + i])
    return n.outputs[0]


for i in (0, 1, 2):
    alone("index_%d" % i, index_switch(i, (photo, wild, factor)))
alone("index_image", index_switch(photo, (factor, wild, photo)))
two = node("ShaderNodeValue", ())
two.default_value = 1.9
alone("index_float", index_switch(two, (photo, wild, factor), "BOOLEAN"))
for kind in ("RGBA", "VECTOR", "INT"):
    for i in (-1, 3):
        c.value("switches", index_switch(i, (photo, wild, factor), kind))


def menu_switch(name, links, kind="RGBA"):
    n = c.node("GeometryNodeMenuSwitch", props={"data_type": kind})
    n.enum_items.new("C")
    for i, s in enumerate(links):
        c.tree.links.new(s, n.inputs[1 + i])
    n.inputs[0].default_value = name
    return n


for name in "ABC":
    n = menu_switch(name, (photo, wild, factor))
    alone("menu_" + name, n.outputs[0])
    for s in n.outputs[1:4]:
        c.value("menu", s)

TEXTS = ("blender", "Blender", "", "Bl\u00f8d og \u7a7a", "a rather longer text than fits in a small buffer")
for i, t in enumerate(TEXTS):
    s = c.node("FunctionNodeInputString", props={"string": t}).outputs[0]
    for op in ("EQUAL", "NOT_EQUAL"):
        c.value("text", node("FunctionNodeCompare", (s,), {1: "blender"}, data_type="STRING", operation=op))
    c.value("text", node("FunctionNodeHashValue", (s,), {1: i * 7 - 9}, data_type="STRING"))

domains = [n for n in c.names if "/" not in n and not n.startswith("value_")]
found = c.save()
for name in domains:
    pxf.save("comp_integer/" + name, found[name])
for name, rows in c.lists.items():
    pxf.save("comp_integer/" + name, np.concatenate([found[r] for r in rows]))
