# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes the questions for the parity checks of this package, seeded random settings for every type:

    ~/blender/blender --background --factory-startup --python pkg/anim/parity/make.py
"""
import json
import os
import random
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "tools"))
import bpy
import numpy
from constraint_common import learn_defaults, settings, shuffle, u, vec
from mathutils import Euler, Matrix

random.seed(29)
RANGES = {
    "COPY_LOCATION": {}, "COPY_ROTATION": {}, "COPY_SCALE": {"power": (-1.5, 2.5)}, "COPY_TRANSFORMS": {},
    "LIMIT_DISTANCE": {"distance": (0.5, 6)}, "LIMIT_LOCATION": {"_x": (-2, 2), "_y": (-2, 2), "_z": (-2, 2)},
    "LIMIT_ROTATION": {"_x": (-3, 3), "_y": (-3, 3), "_z": (-3, 3)}, "LIMIT_SCALE": {"_x": (0.2, 2), "_y": (0.2, 2), "_z": (0.2, 2)},
    "MAINTAIN_VOLUME": {"volume": (0.2, 2)},
    "TRANSFORM": {"_rot": (-3, 3), "_scale": (0.2, 2), "_x": (-3, 3), "_y": (-3, 3), "_z": (-3, 3)},
    "DAMPED_TRACK": {}, "LOCKED_TRACK": {}, "TRACK_TO": {},
    "STRETCH_TO": {"rest_length": (0.5, 5), "bulge": (0.2, 2.5), "bulge_min": (0, 1), "bulge_max": (1, 2.5), "bulge_smooth": (0, 1)},
    "CHILD_OF": {}, "FLOOR": {"offset": (-2, 2)}, "PIVOT": {"offset": (-2, 2)},
    "FOLLOW_PATH": {"offset": (-60, 60), "offset_factor": (-0.4, 1.4)}, "CLAMP_TO": {},
}
COUNT = {"TRANSFORM": 90, "FOLLOW_PATH": 60, "LOCKED_TRACK": 60, "TRACK_TO": 60}
NO_TARGET = {"LIMIT_LOCATION", "LIMIT_ROTATION", "LIMIT_SCALE", "MAINTAIN_VOLUME"}
NOT_SET = {"set_inverse_pending", "head_tail", "use_bbone_shape", "use_legacy_behavior"}


def short(x):
    if isinstance(x, float):
        return float(numpy.format_float_positional(numpy.float32(x), unique=True))
    if isinstance(x, dict):
        return {k: short(v) for k, v in x.items()}
    return [short(v) for v in x] if isinstance(x, (list, tuple)) else x


def write(name, cases):
    with open(os.path.join(here, name), "w") as f:
        for c in cases:
            f.write(json.dumps(short(c), separators=(",", ":")) + "\n")
    print("wrote", name, len(cases))


def place(spread=3.0):
    m = Matrix.LocRotScale(vec(-spread, spread), Euler(vec(-3, 3)), vec(0.5, 1.7))
    return [x for row in m for x in row]


def curve():
    points = [{"co": vec(-2, 2) + [1.0], "tilt": u(-2, 2), "radius": u(0.3, 2)} for _ in range(random.randint(2, 7))]
    return {"props": {"twist_mode": random.choice(["MINIMUM", "Z_UP", "TANGENT"]), "twist_smooth": random.choice([0.0, 0.35]), "use_path": True,
                      "use_path_follow": True, "use_path_clamp": random.random() < 0.5, "path_duration": random.randint(20, 90), "eval_time": u(-20, 120)},
            "splines": [{"type": "POLY", "use_cyclic_u": len(points) > 2 and random.random() < 0.4, "resolution_u": 6, "points": points}]}


subject = bpy.data.objects.new("subject", None)
other = bpy.data.objects.new("space", None)
path = bpy.data.objects.new("path", bpy.data.curves.new("path", "CURVE"))
for ob in (subject, other, path):
    bpy.context.scene.collection.objects.link(ob)
learn_defaults(subject)


def constraints():
    for kind, ranges in RANGES.items():
        for _ in range(COUNT.get(kind, 40)):
            con = subject.constraints.new(kind)
            shuffle(con, ranges, NOT_SET)
            if kind in ("FOLLOW_PATH", "TRACK_TO", "LOCKED_TRACK"):
                one, two = {"FOLLOW_PATH": ("forward_axis", "up_axis"), "TRACK_TO": ("track_axis", "up_axis"), "LOCKED_TRACK": ("track_axis", "lock_axis")}[kind]
                items = [e.identifier for e in con.bl_rna.properties[two].enum_items]
                while getattr(con, one)[-1] == getattr(con, two)[-1]:
                    setattr(con, two, random.choice(items))
            curved = kind in ("FOLLOW_PATH", "CLAMP_TO")
            con.owner_space = random.choice(["WORLD", "LOCAL"] if curved else ["WORLD", "LOCAL", "CUSTOM"])
            con.influence = random.choice([1.0, u(0.2, 1)])
            case = {"feature": "constraint." + kind, "matrix": place(), "objects": {}, "props": {}}
            if kind not in NO_TARGET:
                case["objects"]["target"] = {"matrix": place()} | ({"curve": curve()} if curved else {})
                case["props"]["target"] = "@target"
                if not curved:
                    con.target = other
                    con.target_space = random.choice(["WORLD", "LOCAL", "CUSTOM"])
            if "CUSTOM" in (con.owner_space, con.target_space):
                case["objects"]["space"] = {"matrix": place()}
                case["props"]["space_object"] = "@space"
            if kind == "CHILD_OF":
                case["props"]["set_inverse_pending"] = False
            s = settings(con)
            case["props"] |= {k: v for k, v in s.items() if k not in ("type", "set")} | s["set"]
            yield case
            subject.constraints.remove(con)


def modifiers():
    subject.animation_data_create()
    subject.animation_data.action = bpy.data.actions.new("a")
    fc = subject.animation_data.action.fcurve_ensure_for_datablock(subject, "location", index=0)
    for kind in ("CYCLES", "ENVELOPE", "FNGENERATOR", "GENERATOR", "LIMITS", "NOISE", "SMOOTH", "STEPPED"):
        for n in range(24):
            keys, f = [], u(-5, 5)
            for _ in range(random.randint(2, 6)):
                keys.append({"co": [f, u(-3, 3)], "interpolation": random.choice(["LINEAR", "BEZIER", "SINE", "CUBIC"]),
                             "handle_left_type": "AUTO_CLAMPED", "handle_right_type": "AUTO_CLAMPED"})
                f += u(1, 9)
            props = {}
            m = fc.modifiers.new(kind)
            if n % 3 == 0 and kind not in ("CYCLES", "SMOOTH"):
                props = {"use_restricted_range": True, "frame_start": u(-8, 0), "frame_end": u(8, 20), "blend_in": u(0, 4), "blend_out": u(0, 4)}
            if n % 4 == 1:
                props |= {"use_influence": True, "influence": u(0.1, 1)}
            for p in m.bl_rna.properties:
                if p.identifier in bpy.types.FModifier.bl_rna.properties or p.is_readonly or p.type == "COLLECTION" or p.identifier == "coefficients":
                    continue
                if p.type == "BOOLEAN":
                    props[p.identifier] = random.random() < 0.5
                elif p.type == "ENUM":
                    props[p.identifier] = random.choice([e.identifier for e in p.enum_items])
                elif p.type == "INT":
                    props[p.identifier] = random.randint(1, 3)
                else:
                    props[p.identifier] = u(0.3, 2)
            case = {"feature": "fmodifier." + kind, "keys": keys, "extrapolation": random.choice(["CONSTANT", "LINEAR"]), "props": props}
            if kind == "GENERATOR":
                count = props["poly_order"] + 1 if props["mode"] == "POLYNOMIAL" else 2 * props["poly_order"]
                props["coefficients"] = vec(-1.5, 1.5, count)
            if kind == "ENVELOPE":
                props["default_min"] = -props["default_min"]
                case["points"] = [{"frame": x, "min": u(-3, 0), "max": u(0, 3)} for x in sorted(vec(-10, 30, random.randint(1, 4)))]
            if kind == "LIMITS":
                props |= {"min_x": u(-8, 4), "max_x": u(5, 20), "min_y": u(-2, 0), "max_y": u(0, 2)}
            if kind == "STEPPED":
                props |= {"frame_start": u(-8, 4), "frame_end": u(5, 20)}
            case["at"] = [u(-12, 40) for _ in range(24)] + [k["co"][0] for k in keys]
            yield case
            fc.modifiers.remove(m)


write("constraints.jsonl", list(constraints()))
write("modifiers.jsonl", list(modifiers()))
