# SPDX-License-Identifier: GPL-3.0-or-later
"""Maths, vector, colour, converter and curve nodes."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blender_ref import bpy, evaluate, np, save

rng = np.random.default_rng(7)


def ident(node, identifier):
    return next(i for i, s in enumerate(node.outputs) if s.identifier == identifier)


def ids(node, prop):
    return [e.identifier for e in getattr(bpy.types, node).bl_rna.properties[prop].enum_items]


def numbers(n):
    """Everyday values, whole numbers, zeros and a few large and tiny ones."""
    v = rng.uniform(-4, 4, n)
    k = rng.integers(0, 10, n)
    v = np.where(k == 0, 0, v)
    v = np.where(k == 1, np.round(v), v)
    v = np.where(k == 2, v * 100, v)
    v = np.where(k == 3, v * 0.01, v)
    v = np.where(k == 4, np.clip(v / 4, 0, 1), v)
    return v


def vectors(n):
    return np.stack([numbers(n) for _ in range(3)], 1)


def colors(n):
    c = rng.uniform(0, 1.3, (n, 3))
    k = rng.integers(0, 8, n)
    c[k == 0] = c[k == 0][:, :1]
    c[k == 1, 0] = 0
    c[k == 2, 1] = 1
    c[k == 3] = np.round(c[k == 3])
    c[k == 4] *= -0.3
    c[k == 5, 2] = c[k == 5, 1]
    return c


def batches(name, columns, builds, size=10):
    """Renders the builds a few at a time and saves inputs and all outputs in one table."""
    outs = []
    for i in range(0, len(builds), size):
        inputs, o = evaluate(columns, lambda b: [s for f in builds[i : i + size] for s in f(b)])
        outs.append(o)
    save(name, inputs, *outs)


N = 220
S = {"a": numbers(N), "b": numbers(N), "c": numbers(N)}
S["b"][::17] = S["a"][::17]
S["c"][::23] = S["b"][::23]


def math(op):
    return lambda b: [b.node("ShaderNodeMath", {"operation": op}, {"Value": "a", "Value_001": "b", "Value_002": "c"}).outputs[0]]


batches("math", S, [math(o) for o in ids("ShaderNodeMath", "operation")])

V = {"a": vectors(N), "b": vectors(N), "c": vectors(N), "s": numbers(N)}
V["b"][::19] = V["a"][::19]


def vector_math(op):
    def f(b):
        n = b.node("ShaderNodeVectorMath", {"operation": op}, {"Vector": "a", "Vector_001": "b", "Vector_002": "c", "Scale": "s"})
        return [n.outputs["Value" if op in ("DOT_PRODUCT", "DISTANCE", "LENGTH") else "Vector"]]

    return f


batches("vector_math", V, [vector_math(o) for o in ids("ShaderNodeVectorMath", "operation")])

I = {"a": rng.integers(-40, 40, N), "b": rng.integers(-9, 9, N), "c": rng.integers(-40, 40, N)}


def integer(op):
    return lambda b: [b.node("FunctionNodeIntegerMath", {"operation": op}, {"Value": "a", "Value_001": "b", "Value_002": "c"}).outputs[0]]


def boolean(op):
    inputs = {"Boolean": "a"} if op == "NOT" else {"Boolean": "a", "Boolean_001": "b"}
    return lambda b: [b.node("FunctionNodeBooleanMath", {"operation": op}, inputs).outputs[0]]


batches(
    "integer_math",
    I,
    [integer(o) for o in ids("FunctionNodeIntegerMath", "operation")]
    + [boolean(o) for o in ids("FunctionNodeBooleanMath", "operation")],
)

C = {"a": colors(N), "b": colors(N), "t": np.clip(rng.uniform(-0.2, 1.2, N), 0, 1)}


def mix(mode):
    def f(b):
        n = b.node(
            "ShaderNodeMix",
            {"data_type": "RGBA", "blend_type": mode, "clamp_factor": False, "clamp_result": False},
            {"Factor_Float": "t", "A_Color": "a", "B_Color": "b"},
        )
        return [n.outputs[ident(n, "Result_Color")]]

    return f


batches("mix_color", C, [mix(o) for o in ids("ShaderNodeMix", "blend_type")])

M = {"a": vectors(N), "b": vectors(N), "t": rng.uniform(-0.5, 1.5, N), "tv": rng.uniform(-0.5, 1.5, (N, 3))}
A = {"c": colors(N), "x": rng.uniform(-0.5, 1.5, N), "y": rng.uniform(0, 2, N), "z": rng.uniform(0, 2, N), "w": rng.uniform(0, 1, N)}


def color_nodes(b):
    out = [
        b.node("ShaderNodeHueSaturation", {}, {"Hue": "x", "Saturation": "y", "Value": "z", "Fac": "w", "Color": "c"}).outputs[0],
        b.node("ShaderNodeBrightContrast", {}, {"Color": "c", "Bright": "x", "Contrast": "y"}).outputs[0],
        b.node("ShaderNodeGamma", {}, {"Color": "c", "Gamma": "y"}).outputs[0],
        b.node("ShaderNodeInvert", {}, {"Fac": "w", "Color": "c"}).outputs[0],
        b.node("ShaderNodeRGBToBW", {}, {"Color": "c"}).outputs[0],
    ]
    for mode in ("RGB", "HSV", "HSL"):
        s = b.node("ShaderNodeSeparateColor", {"mode": mode}, {"Color": "c"})
        k = b.node("ShaderNodeCombineColor", {"mode": mode}, {"Red": "w", "Green": "y", "Blue": "z"})
        out += [s.outputs[0], s.outputs[1], s.outputs[2], k.outputs[0]]
    return out


batches("color_nodes", A, [color_nodes])


def mixes(b):
    out = []
    for props, inputs in (
        ({"data_type": "FLOAT"}, {"Factor_Float": "t", "A_Float": "t", "B_Float": 3.0}),
        ({"data_type": "VECTOR"}, {"Factor_Float": "t", "A_Vector": "a", "B_Vector": "b"}),
        ({"data_type": "VECTOR", "factor_mode": "NON_UNIFORM"}, {"Factor_Vector": "tv", "A_Vector": "a", "B_Vector": "b"}),
    ):
        n = b.node("ShaderNodeMix", dict(props, clamp_factor=False), inputs)
        out.append(n.outputs[ident(n, "Result_" + props["data_type"].capitalize())])
    return out


batches("mix_other", M, [mixes])

R = {"v": numbers(N), "a": numbers(N), "b": numbers(N), "c": numbers(N), "d": numbers(N), "s": rng.uniform(-1, 9, N)}
R["b"][::29] = R["a"][::29]
R3 = {"v": vectors(N), "a": vectors(N), "b": vectors(N), "c": vectors(N), "d": vectors(N), "s": rng.uniform(-1, 9, (N, 3))}


def ranges(b):
    out = []
    for kind in ids("ShaderNodeMapRange", "interpolation_type"):
        out.append(
            b.node(
                "ShaderNodeMapRange",
                {"interpolation_type": kind, "clamp": False},
                {"Value": "v", "From Min": "a", "From Max": "b", "To Min": "c", "To Max": "d", "Steps": "s"},
            ).outputs["Result"]
        )
    for kind in ("MINMAX", "RANGE"):
        out.append(b.node("ShaderNodeClamp", {"clamp_type": kind}, {"Value": "v", "Min": "a", "Max": "b"}).outputs[0])
    return out


batches("map_range", R, [ranges])


def ranges3(clamp):
    def f(b):
        return [
            b.node(
                "ShaderNodeMapRange",
                {"data_type": "FLOAT_VECTOR", "interpolation_type": kind, "clamp": clamp},
                {"Vector": "v", "From_Min_FLOAT3": "a", "From_Max_FLOAT3": "b", "To_Min_FLOAT3": "c", "To_Max_FLOAT3": "d", "Steps_FLOAT3": "s"},
            ).outputs["Vector"]
            for kind in ids("ShaderNodeMapRange", "interpolation_type")
        ]

    return f


batches("map_range_vector", R3, [ranges3(False), ranges3(True)], 1)

T = {"v": vectors(N), "l": vectors(N), "r": rng.uniform(-4, 4, (N, 3)), "s": vectors(N), "x": rng.normal(size=(N, 3)), "a": rng.uniform(-7, 7, N)}
T["x"][5] = 0


def rotations(b):
    out = []
    for kind in ids("ShaderNodeMapping", "vector_type"):
        inputs = {"Vector": "v", "Rotation": "r", "Scale": "s"}
        if kind in ("POINT", "TEXTURE"):
            inputs["Location"] = "l"
        out.append(b.node("ShaderNodeMapping", {"vector_type": kind}, inputs).outputs[0])
    return out


def rotate(invert):
    def f(b):
        out = []
        for kind in ids("ShaderNodeVectorRotate", "rotation_type"):
            inputs = {"Vector": "v", "Center": "l"}
            inputs.update({"Rotation": "r"} if kind == "EULER_XYZ" else {"Angle": "a"})
            if kind == "AXIS_ANGLE":
                inputs["Axis"] = "x"
            out.append(b.node("ShaderNodeVectorRotate", {"rotation_type": kind, "invert": invert}, inputs).outputs[0])
        return out

    return f


batches("rotations", T, [rotations, rotate(False), rotate(True)], 1)

# Curves and ramps: the sampled tables come from Blender as well.
X = {"c": rng.uniform(-0.6, 1.7, (N, 3)), "f": rng.uniform(0, 1, N)}


def shape(curve, seed):
    r = np.random.default_rng(seed)
    pts = curve.points
    pts[0].location = (0, r.uniform(0, 0.4))
    pts[1].location = (1, r.uniform(0.5, 1))
    for _ in range(3):
        pts.new(r.uniform(0.05, 0.95), r.uniform(0, 1))


for extend in ("EXTRAPOLATED", "HORIZONTAL"):
    tables = []

    def curves(b):
        out = []
        for idname, kinds in (("ShaderNodeRGBCurve", 4), ("ShaderNodeVectorCurve", 3), ("ShaderNodeFloatCurve", 1)):
            n = b.node(idname, {}, {"Fac" if idname != "ShaderNodeFloatCurve" else "Factor": "f", {"ShaderNodeRGBCurve": "Color", "ShaderNodeVectorCurve": "Vector"}.get(idname, "Value"): "c" if kinds > 1 else "f"})
            m = n.mapping
            m.extend = extend
            for i in range(kinds):
                shape(m.curves[i], i + kinds * 10)
            m.update()
            out.append(n.outputs[0])
            # blender/util.h curvemapping_color_to_array: RGB curves pass through the combined one.
            xs = np.array([p.location[0] for c in m.curves for p in c.points][: 5 * kinds])
            lo, hi = float(xs.min()), float(xs.max())
            t = np.linspace(0, 1, 257) * (hi - lo) + lo
            ev = lambda c, v: [m.evaluate(c, float(x)) for x in v]
            if kinds == 4:
                k = ev(m.curves[3], t)
                rows = [ev(m.curves[i], k) for i in range(3)]
            else:
                rows = [ev(m.curves[i], t) for i in range(kinds)]
            tables.extend(rows)
        return out

    inputs, o = evaluate(X, curves)
    save("curves_" + extend.lower(), inputs, o)
    save("curves_" + extend.lower() + "_tables", np.array(tables).T)

for mode in ("LINEAR", "CONSTANT", "EASE"):
    table = []

    def ramp(b):
        n = b.node("ShaderNodeValToRGB", {}, {"Fac": "t"})
        r = n.color_ramp
        r.interpolation = mode
        r.elements[0].color = (0.8, 0.1, 0.05, 0.3)
        r.elements[0].position = 0.1
        r.elements[1].color = (0.05, 0.2, 0.9, 1)
        e = r.elements.new(0.45)
        e.color = (0.1, 0.9, 0.3, 0.7)
        table.extend([r.evaluate(i / 256) for i in range(257)])
        return [n.outputs[0], n.outputs[1]]

    save("ramp_" + mode.lower(), *evaluate({"t": rng.uniform(-0.2, 1.2, N)}, ramp))
    save("ramp_" + mode.lower() + "_table", np.array(table))
