# SPDX-License-Identifier: GPL-3.0-or-later
"""Records driver expressions, driver variables and driven curves."""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from common import dump, flat
from curves_common import keys, modifier

random.seed(3)
u = random.uniform
scene = bpy.context.scene
scene.frame_set(7)


def add(name):
    ob = bpy.data.objects.new(name, None)
    scene.collection.objects.link(ob)
    return ob


VARS = ["a", "b", "zero", "neg"]
VALUES = [2.75, -0.6, 0.0, -3.0]
source = add("source")
for n, v in zip(VARS, VALUES):
    source[n] = v
driven = add("driven")
made = 0


def driver(kind="SCRIPTED"):
    global made
    made += 1
    name = "p%d" % made
    driven[name] = -12345.5
    fc = driven.driver_add('["%s"]' % name)
    fc.driver.type = kind
    return name, fc


FN1 = ["radians", "degrees", "abs", "fabs", "floor", "ceil", "trunc", "round", "int", "sin", "cos", "tan", "asin", "acos", "atan", "exp", "log", "sqrt", "clamp"]
FN2 = ["atan2", "pow", "fmod", "log"]
FN3 = ["lerp", "clamp", "smoothstep"]


def expr(d):
    r = random.random()
    if d == 0 or r < 0.12:
        return random.choice(VARS + VARS + ["frame", "pi", "True", "False", "0", "1", "2.5", ".5", "3.", "1e-1", "2E+1", "0.0", "00"])
    if r < 0.4:
        return "%s%s%s" % (expr(d - 1), random.choice(["+", "-", " * ", "/", "+", "*"]), expr(d - 1))
    if r < 0.5:
        return "(%s)" % expr(d - 1)
    if r < 0.55:
        return random.choice(["-", "+", "not "]) + "(%s)" % expr(d - 1)
    if r < 0.67:
        ops = ["<", ">", "<=", ">=", "==", "!="]
        s = "%s %s %s" % (expr(d - 1), random.choice(ops), expr(d - 1))
        return "(%s)" % (s if random.random() < 0.6 else "%s %s %s" % (s, random.choice(ops), expr(d - 1)))
    if r < 0.74:
        return "(%s %s %s)" % (expr(d - 1), random.choice(["and", "or"]), expr(d - 1))
    if r < 0.82:
        return "(%s if %s else %s)" % (expr(d - 1), expr(d - 1), expr(d - 1))
    if r < 0.88:
        return "%s(%s)" % (random.choice(["min", "max"]), ", ".join(expr(d - 1) for _ in range(random.randint(1, 4))))
    if r < 0.95:
        return "%s(%s)" % (random.choice(FN1), expr(d - 1))
    if r < 0.98:
        return "%s(%s, %s)" % (random.choice(FN2), expr(d - 1), expr(d - 1))
    return "%s(%s, %s, %s)" % (random.choice(FN3), expr(d - 1), expr(d - 1), expr(d - 1))


FIXED = [
    "", " ", "a", "a b", "a ** 2", "a % 2", "a // 2", "01", "1.5.2", "1e", "1e5", "0x10", "a.b", "a[0]", "noise.random()", "bogus", "sin",
    "sin()", "sin(a, b)", "log(8, 2)", "log(8, 1)", "log(1, 1)", "log(0)", "log(0, 2)", "log(2, 0)", "atan2(0, 0)", "min()", "min(a,)", "max(3)", "(a", "a)",
    "1 / zero", "0 / zero", "zero / zero", "sqrt(neg)", "sqrt(-1)", "acos(2)", "pow(0, -1)", "pow(-8, 1/3)", "fmod(5, 0)", "fmod(-7, 3)",
    "a if zero else b", "a if a else 1/zero", "1/zero if zero else 4", "a and 1/zero", "zero and 1/zero", "a or 1/zero",
    "0 < a < 3", "0 < a < 2 < 5", "3 > a > b > neg", "1 < 2 < 3 < 1/zero", "not a", "not zero == 1", "not not a", "- - a", "-+-a", "a - -b",
    "1 if a else 2 if b else 3", "(1 if zero else 2) if b else 3", "a if b else", "if a else b", "True + True", "None", "_x", "a_b", "frame", "frame*2",
    "smoothstep(0, 1, 0.3)", "smoothstep(1, 1, 0.3)", "smoothstep(1, 1, 1)", "clamp(5, 1, 3)", "clamp(5)", "clamp(1, 2)", "lerp(1, 3, a)", "round(2.5)", "round(-2.5)",
    "int(-2.7)", "exp(1000)", "exp(1000) - exp(1000)", "exp(1000) * 0", "sin(exp(1000))", "a = b", "a == b", "a != b", "a ! b", "a & b", "~a", "'a'", "a;b", "a\tb", "\ta\n+ b", "é",
    "1000000000000000000000", "0.1 + 0.2", "min(1, 2) + max(3, 4) * 2", "1 + 2 if a < b else 3 * 4", "a < b and b < a or 1", "1 == 1 == 1", "2 - 3 - 4", "2 / 3 / 4", "2 * -3",
]
cases = []
for i in range(len(FIXED) + 400):
    text = FIXED[i] if i < len(FIXED) else expr(random.randint(1, 4))
    if len(text) > 250:
        continue
    name, fc = driver()
    for n in VARS:
        v = fc.driver.variables.new()
        v.name = n
        v.targets[0].id = source
        v.targets[0].data_path = '["%s"]' % n
    fc.driver.expression = text
    cases.append((name, fc, text))
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
ev = driven.evaluated_get(dg)
out = []
for name, fc, text in cases:
    simple = fc.driver.is_simple_expression
    out.append({"text": text, "simple": simple, "value": ev[name] if simple else 0.0,
                "error": simple and not next(d for d in ev.animation_data.drivers if d.data_path == '["%s"]' % name).driver.is_valid})
dump("expressions.json", {"values": VALUES, "frame": 7.0, "cases": out})

ORDERS = ["XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX", "QUATERNION", "AXIS_ANGLE"]
TT = ["LOC_X", "LOC_Y", "LOC_Z", "ROT_X", "ROT_Y", "ROT_Z", "SCALE_X", "SCALE_Y", "SCALE_Z", "SCALE_AVG", "ROT_W"]
RM = ["AUTO", "XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX", "QUATERNION", "SWING_TWIST_X", "SWING_TWIST_Y", "SWING_TWIST_Z"]
obs = []
for i in range(8):
    ob = add("t%d" % i)
    ob.rotation_mode = ORDERS[i]
    ob.location = [u(-3, 3) for _ in range(3)]
    ob.rotation_euler = [u(-5, 5) for _ in range(3)]
    ob.rotation_quaternion = [u(-1, 1) for _ in range(4)]
    ob.rotation_axis_angle = [u(-3, 3) for _ in range(4)]
    ob.scale = [u(-2, 2) for _ in range(3)]
    if i % 3 == 2:
        ob.parent = obs[i - 1]
    obs.append(ob)
wanted = []
for i, ob in enumerate(obs):
    combos = [(t, "AUTO") for t in TT] + [(t, r) for t in ("ROT_X", "ROT_Y", "ROT_Z", "ROT_W") for r in RM[1:]]
    for t, r in combos:
        name, fc = driver("AVERAGE")
        v = fc.driver.variables.new()
        v.type = "TRANSFORMS"
        v.targets[0].id = ob
        v.targets[0].transform_type = t
        v.targets[0].rotation_mode = r
        wanted.append((name, "channel", ob, None, TT.index(t), RM.index(r)))
    other = obs[(i + 3) % 8]
    for kind in ("ROTATION_DIFF", "LOC_DIFF"):
        name, fc = driver("AVERAGE")
        v = fc.driver.variables.new()
        v.type = kind
        v.targets[0].id, v.targets[1].id = ob, other
        wanted.append((name, kind, ob, other, 0, 0))
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
ev = driven.evaluated_get(dg)
dump("driver_variables.json", [
    {"kind": kind, "a": flat(a.evaluated_get(dg).matrix_world), "b": flat(b.evaluated_get(dg).matrix_world) if b else [], "channel": t, "rotation": r,
     "euler": list(a.rotation_euler), "rotmode": (ORDERS.index(a.rotation_mode) + 1) if a.rotation_mode in ORDERS[:6] else 0, "value": ev[name]}
    for name, kind, a, b, t, r in wanted])

joins = []
for i in range(60):
    kind = ["AVERAGE", "SUM", "MIN", "MAX"][i % 4]
    name, fc = driver(kind)
    names = [random.choice(VARS) for _ in range(random.randint(0 if i < 8 else 1, 4))]
    for n in names:
        v = fc.driver.variables.new()
        v.targets[0].id = source
        v.targets[0].data_path = '["%s"]' % n
    while fc.modifiers and i % 3 == 0:
        fc.modifiers.remove(fc.modifiers[0])
    if i % 3 == 1:
        m = fc.modifiers[0] if fc.modifiers else fc.modifiers.new("GENERATOR")
        m.coefficients = (u(-2, 2), u(-2, 2))
        if i % 2:
            m.use_restricted_range = True
            m.frame_start, m.frame_end = u(-4, -1), u(0, 2)
    if i % 3 == 2:
        for x in (-4.0, 0.5, 3.0):
            fc.keyframe_points.insert(x, u(-5, 5))
        fc.extrapolation = random.choice(["CONSTANT", "LINEAR"])
    joins.append((name, fc, names))
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
ev = driven.evaluated_get(dg)
dump("driven_curves.json", [
    {"type": ["AVERAGE", "SCRIPTED", "SUM", "MIN", "MAX"].index(fc.driver.type), "values": [VALUES[VARS.index(n)] for n in names], "keys": keys(fc),
     "extend": 0 if fc.extrapolation == "CONSTANT" else 1, "smooth": fc.auto_smoothing == "CONT_ACCEL", "modifiers": [modifier(m) for m in fc.modifiers], "value": ev[name]}
    for name, fc, names in joins])
