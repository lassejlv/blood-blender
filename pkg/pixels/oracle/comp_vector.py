# SPDX-License-Identifier: GPL-3.0-or-later
"""Vector Math, Combine and Separate XYZ, Vector Rotate, Get Vector Component, Radial Tiling, Map Range,
Clamp and Mix, for pkg/pixels/comp/vector_tests.blood."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base
import comp
import pxf
import sheet

c = sheet.Sheets()
arrays = [sheet.values(32, 12, seed) for seed in (11, 12, 13)]
pxf.save("comp/values_b_32x12", arrays[1])
pxf.save("comp/values_c_32x12", arrays[2])
a, b, d = [c.image(x) for x in arrays]
x, y, z = c.split(a)[:3]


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


VALUE = ("DOT_PRODUCT", "DISTANCE", "LENGTH")
ops = [e.identifier for e in c.node("ShaderNodeVectorMath").bl_rna.properties["operation"].enum_items]
for op in ops:
    ins = {"SCALE": (a, y), "REFRACT": (a, b, y)}.get(op, (a, b, d))
    n = c.node("ShaderNodeVectorMath", props={"operation": op})
    used = len([s for s in n.inputs if s.enabled])
    c.tree.nodes.remove(n)
    c.want_in("vector_value" if op in VALUE else "vector", op, node("ShaderNodeVectorMath", ins[:used], operation=op))
c.want_in("vector", "COMBINE", node("ShaderNodeCombineXYZ", (z, x), {2: 0.25}))
for t in ("AXIS_ANGLE", "X_AXIS", "Y_AXIS", "Z_AXIS", "EULER_XYZ"):
    for invert in (False, True):
        ins = {"AXIS_ANGLE": (a, b, d, x), "EULER_XYZ": (a, b, d)}.get(t, (a, b, x))
        c.want_in("vector", "ROTATE %s %d" % (t, invert), node("ShaderNodeVectorRotate", ins, rotation_type=t, invert=invert))
STEPS = ("LINEAR", "STEPPED", "SMOOTHSTEP", "SMOOTHERSTEP")
for step in STEPS:
    for clamp in (False, True):
        for kind, name in (("FLOAT_VECTOR", "vector"), ("FLOAT", "vector_value")):
            p = {"data_type": kind, "interpolation_type": step, "clamp": clamp}
            six = {5: (3, 2.5, 0) if kind == "FLOAT_VECTOR" else 3} if step == "STEPPED" else {}
            c.want_in(name, "RANGE %s %d" % (step, clamp), node("ShaderNodeMapRange", (a, b), six, **p))
            v = {3: 2, 4: -1.5} if kind == "FLOAT" else {3: (2, 0, 1), 4: (-1.5, 3, 1)}
            v.update(six)
            c.want_in(name, "RANGE down %s %d" % (step, clamp), node("ShaderNodeMapRange", (a, b, d), v, **p))
for clamp in (False, True):
    p = {"clamp_factor": clamp}
    c.want_in("vector", "MIX %d" % clamp, node("ShaderNodeMix", (y, a, b), data_type="VECTOR", **p))
    c.want_in("vector", "MIX non %d" % clamp,
              node("ShaderNodeMix", (d, a, b), data_type="VECTOR", factor_mode="NON_UNIFORM", **p))
    c.want_in("vector_value", "MIX %d" % clamp, node("ShaderNodeMix", (y, a, b), data_type="FLOAT", **p))
for i, axis in enumerate("XYZ"):
    c.want_in("vector_value", "SEPARATE " + axis, c.split(a)[i])
c.want_in("vector_value", "COMPONENT", node("FunctionNodeGetVectorComponent", (a, x)))
c.want_in("vector_value", "COMPONENT 1", node("FunctionNodeGetVectorComponent", (a,), {1: 1}))
c.want_in("vector_value", "CLAMP MINMAX", node("ShaderNodeClamp", (x, y, z), clamp_type="MINMAX"))
c.want_in("vector_value", "CLAMP RANGE", node("ShaderNodeClamp", (x, y, z), clamp_type="RANGE"))

OUT = ("Segment Coordinates", "Segment ID", "Segment Width", "Segment Rotation")
for normalize in (False, True):
    for sides, roundness in ((5, 0), (5, 1), (5, 0.4), (4.3, 0), (4.3, 1), (4.3, 0.4), (2, 0.5), (7.75, 0.9)):
        n = c.node("ShaderNodeRadialTiling", {"Sides": sides, "Roundness": roundness}, {"Vector": a}, {"normalize": normalize})
        for i, name in enumerate(OUT):
            if i == 0 or not normalize:
                c.want_in("radial" if i == 0 else "radial_value", "%s %g %g %d" % (name.split()[1], sides, roundness, normalize), n.outputs[name])
n = c.node("ShaderNodeRadialTiling", links={"Vector": a, "Sides": c.node("ShaderNodeMath", {1: 3}, {0: y}, {"operation": "ADD"}).outputs[0], "Roundness": z})
c.want_in("radial", "Coordinates images", n.outputs[0])
c.want_in("radial_value", "Width images", n.outputs[2])

photo = c.image(base.photo(48, 32))
noise = c.image(comp.noise(40, 30, 1))
wild = c.image(comp.noise(45, 31, 2, -1, 3))
DOMAINS = {"mix_factor_noise_b_wild": node("ShaderNodeMix", (noise, None, wild), {1: 0.75}, data_type="FLOAT"),
           "mix_factor_photo": node("ShaderNodeMix", (photo,), {1: 0.75, 2: -2}, data_type="FLOAT"),
           "mix_factor_photo_a_noise_b_wild": node("ShaderNodeMix", (photo, noise, wild), data_type="FLOAT")}
for name, out in DOMAINS.items():
    c.want("comp/" + name, out)
found = c.save()
for name in DOMAINS:
    pxf.save("comp/" + name, found["comp/" + name][..., :1])
