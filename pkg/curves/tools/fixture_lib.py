# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared by the scripts in this folder that write fixtures with the real Blender 5.3.1:

    blender --background --factory-startup --python pkg/curves/tools/NAME.py

A fixture is text. `case NAME` starts a case, then each line is `NAME TYPE COUNT VALUES..`, where TYPE
is f (32-bit float), i (integer) or s (text, one word). Floats have the nine digits that bring back the
same bits.
"""
import os
import random

import bpy
import numpy as np

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures")
TYPES = {"CATMULL_ROM": 0, "POLY": 1, "BEZIER": 2, "NURBS": 3}
HANDLES = {"FREE": 0, "AUTO": 1, "VECTOR": 2, "ALIGN": 3}


def num(x):
    x = float(np.float32(x))
    return "%d" % x if x == int(x) and abs(x) < 1e6 and not (x == 0 and np.signbit(x)) else "%.9g" % x


class Writer:
    def __init__(self, name):
        assert bpy.app.version == (5, 3, 1), "fixtures come from Blender 5.3.1"
        self.path = os.path.join(FIXTURES, name)
        self.lines = []

    def case(self, name):
        self.lines.append("case " + name)

    def f(self, name, values):
        v = np.asarray(values, dtype=np.float32).ravel()
        assert np.isfinite(v).all(), name
        self.lines.append(" ".join([name, "f", str(len(v))] + [num(x) for x in v]))

    def i(self, name, values):
        v = np.asarray(values).ravel()
        self.lines.append(" ".join([name, "i", str(len(v))] + [str(int(x)) for x in v]))

    def close(self):
        os.makedirs(FIXTURES, exist_ok=True)
        with open(self.path, "w") as out:
            out.write("\n".join(self.lines) + "\n")
        print("wrote", os.path.relpath(self.path), os.path.getsize(self.path), "bytes")


KEYS = {
    "FLOAT": ("value", 1, np.float32), "INT": ("value", 1, np.int32), "BOOLEAN": ("value", 1, bool),
    "INT8": ("value", 1, np.int8), "FLOAT2": ("vector", 2, np.float32), "FLOAT_VECTOR": ("vector", 3, np.float32),
    "FLOAT_COLOR": ("color", 4, np.float32), "BYTE_COLOR": ("color", 4, np.float32),
    "QUATERNION": ("value", 4, np.float32),
}


def get(data, name):
    """The values of an attribute, or None."""
    a = data.attributes.get(name)
    if a is None:
        return None
    key, width, dtype = KEYS[a.data_type]
    out = np.zeros(len(a.data) * width, dtype=dtype)
    a.data.foreach_get(key, out)
    return out


def put(data, name, kind, domain, values):
    a = data.attributes.get(name) or data.attributes.new(name, kind, domain)
    key, _, dtype = KEYS[a.data_type]
    a.data.foreach_set(key, np.asarray(values, dtype=dtype).ravel())


def positions(data):
    out = np.zeros(len(data.points) * 3, dtype=np.float32)
    data.position_data.foreach_get("vector", out)
    return out


def offsets(data):
    out = np.zeros(len(data.curves) + 1, dtype=np.int32)
    data.curve_offset_data.foreach_get("value", out)
    return out


def make_curves(specs, name="c"):
    """A curves object. A spec has type, points, and any of cyclic, res, left, right (handle positions),
    tl, tr (handle types), order, knots, weights, tilt, normal_mode, normal, and radius."""
    data = bpy.data.hair_curves.new(name)
    data.add_curves([len(s["points"]) for s in specs])
    for i, s in enumerate(specs):
        data.set_types(type=s["type"], indices=[i])
    data.position_data.foreach_set("vector", np.concatenate([np.asarray(s["points"], np.float32).ravel() for s in specs]))
    n = [len(s["points"]) for s in specs]

    def per_curve(key, attr, kind, default):
        if any(key in s for s in specs):
            put(data, attr, kind, "CURVE", [s.get(key, default) for s in specs])

    def per_point(key, attr, kind, default):
        if any(key in s for s in specs):
            rows = [np.asarray(s.get(key, [default] * k), np.float32).reshape(k, -1) for s, k in zip(specs, n)]
            put(data, attr, kind, "POINT", np.concatenate(rows))

    per_curve("cyclic", "cyclic", "BOOLEAN", False)
    per_curve("res", "resolution", "INT", 12)
    per_curve("order", "nurbs_order", "INT8", 4)
    per_curve("knots", "knots_mode", "INT8", 0)
    per_curve("normal_mode", "normal_mode", "INT8", 0)
    per_point("weights", "nurbs_weight", "FLOAT", 1.0)
    per_point("tilt", "tilt", "FLOAT", 0.0)
    per_point("radius", "radius", "FLOAT", 1.0)
    per_point("normal", "custom_normal", "FLOAT_VECTOR", (0, 0, 1))
    if any(s["type"] == "BEZIER" for s in specs):
        for s in specs:
            s.setdefault("tl", [1] * len(s["points"]))
            s.setdefault("tr", [1] * len(s["points"]))
        per_point("tl", "handle_type_left", "INT8", 1)
        per_point("tr", "handle_type_right", "INT8", 1)
        for key, attr in (("left", "handle_left"), ("right", "handle_right")):
            rows = [np.asarray(s.get(key, s["points"]), np.float32) for s in specs]
            put(data, attr, "FLOAT_VECTOR", "POINT", np.concatenate(rows))
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    return ob


CURVE_FIELDS = [
    ("curve_type", "types", "i"), ("cyclic", "cyclic", "i"), ("resolution", "resolution", "i"),
    ("nurbs_order", "order", "i"), ("knots_mode", "knots", "i"), ("normal_mode", "normal_mode", "i"),
    ("handle_type_left", "tl", "i"), ("handle_type_right", "tr", "i"), ("handle_left", "left", "f"),
    ("handle_right", "right", "f"), ("nurbs_weight", "weight", "f"), ("tilt", "tilt", "f"),
    ("radius", "radius", "f"), ("custom_normal", "normal", "f"),
]


def write_curves(w, data, prefix="", extra=(), *, mask_unused=True):
    """Mask uninitialized slots unless the source guarantees all handles and weights were filled."""
    kinds = get(data, "curve_type")
    kinds = np.zeros(len(data.curves), int) if kinds is None else kinds
    of_point = np.repeat(kinds, np.diff(offsets(data)))
    w.i(prefix + "offsets", offsets(data))
    w.f(prefix + "positions", positions(data))
    for attr, key, kind in CURVE_FIELDS + [(e, e, k) for e, k in extra]:
        v = get(data, attr)
        if v is not None:
            only = {"tl": 2, "tr": 2, "left": 2, "right": 2, "weight": 3}.get(key)
            if mask_unused and only is not None:
                v = np.where(np.repeat(of_point, len(v) // len(of_point)) == only, v, 0)
            (w.i if kind == "i" else w.f)(prefix + key, v)


class Tree:
    """A geometry nodes modifier on `ob`, built by hand."""

    def __init__(self, ob):
        self.ob = ob
        self.tree = bpy.data.node_groups.new("t", "GeometryNodeTree")
        self.tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        self.tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        self.input = self.tree.nodes.new("NodeGroupInput").outputs[0]
        self.output = self.tree.nodes.new("NodeGroupOutput").inputs[0]

    def node(self, kind, geometry=None, inputs=None, **props):
        n = self.tree.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        if geometry is not None:
            self.tree.links.new(geometry, next(i for i in n.inputs if i.type == "GEOMETRY"))
        for k, v in (inputs or {}).items():
            s = next(i for i in n.inputs if i.name == k and i.enabled) if isinstance(k, str) else n.inputs[k]
            if isinstance(v, bpy.types.NodeSocket):
                self.tree.links.new(v, s)
            else:
                s.default_value = v
        return n

    def field(self, name, kind="FLOAT"):
        """A named attribute as a field."""
        n = self.node("GeometryNodeInputNamedAttribute", inputs={"Name": name}, data_type=kind)
        return next(o for o in n.outputs if o.name == "Attribute" and o.enabled)

    def store(self, geometry, name, value, kind, domain="POINT"):
        return self.node("GeometryNodeStoreNamedAttribute", geometry, {"Name": name, "Value": value},
                         data_type=kind, domain=domain).outputs[0]

    def run(self, geometry):
        """The evaluated geometry set."""
        self.tree.links.new(geometry, self.output)
        for m in list(self.ob.modifiers):
            self.ob.modifiers.remove(m)
        self.ob.modifiers.new("n", "NODES").node_group = self.tree
        dg = bpy.context.evaluated_depsgraph_get()
        self.eval = self.ob.evaluated_get(dg)
        self.result = bpy.types.GeometrySet.from_evaluated_object(self.eval)
        return self.result


def spread(seed, n, scale=1.0):
    r = random.Random(seed)
    return [(round(i * 0.6 + r.uniform(-1, 1), 4) * scale, round(r.uniform(-1.5, 1.5), 4) * scale,
             round(r.uniform(-1, 1), 4) * scale) for i in range(n)]
