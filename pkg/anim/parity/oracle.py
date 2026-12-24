# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender's answers for what the drivers of `tools/parity` have no way to ask."""
import bpy


def curve_samples(case, w):
    import drivers
    import items

    ob = drivers.add_object("subject", None)
    ob.animation_data_create().action = bpy.data.actions.new("Test")
    f = ob.animation_data.action.fcurve_ensure_for_datablock(ob, "location", index=0)
    props = case["props"]
    coords = case["coords"]
    f.keyframe_points.add(len(coords) // 2)
    for k, x, y in zip(f.keyframe_points, coords[::2], coords[1::2]):
        k.co = x, y
        k.interpolation = "LINEAR"
    f.update()
    before = [f.evaluate(t) for t in case["at"]]
    f.extrapolation = props.get("extrapolation", "CONSTANT")
    for k in f.keyframe_points:
        x, y = k.co
        k.handle_left_type = k.handle_right_type = "FREE"
        k.handle_left = x - 1, y - .25
        k.handle_right = x + 1.5, y + .375
        k.handle_left_type = k.handle_right_type = props.get("handle_type", "AUTO_CLAMPED")
        k.interpolation = props.get("interpolation", "BEZIER")
        k.easing = props.get("easing", "AUTO")
        k.back, k.amplitude, k.period = props.get("back", 1.70158), props.get("amplitude", .8), props.get("period", 4.1)
    f.update()
    points = [v for k in f.keyframe_points for xy in (k.handle_left, k.co, k.handle_right) for v in xy]
    values = [f.evaluate(t) for t in case["at"]]
    return {"changed": values != before,
            "out": {"points": items.values(points, w, 6), "values": items.values(values, w)}}


def curve_modifier(case, w):
    """A modifier of an F-curve, with the control points of an Envelope: {"points": [{"frame", "min", "max"}]}"""
    import drivers
    import items

    ob = drivers.add_object("subject", None)
    ob.animation_data_create()
    ob.animation_data.action = bpy.data.actions.new("a")
    curve = ob.animation_data.action.fcurve_ensure_for_datablock(ob, "location", index=0)
    curve.keyframe_points.add(len(case["keys"]))
    for p, k in zip(curve.keyframe_points, case["keys"]):
        for n, v in k.items():
            setattr(p, n, v)
    curve.extrapolation = case["extrapolation"]
    curve.update()
    plain = [curve.evaluate(t) for t in case["at"]]
    m = curve.modifiers.new(case["feature"].split(".", 1)[1])
    items.set_props(m, case["props"])
    for p in case.get("points", []):
        c = m.control_points.add(p["frame"])
        c.min, c.max = p["min"], p["max"]
    curve.update()
    out = [curve.evaluate(t) for t in case["at"]]
    return {"out": {"values": items.values(out, w)}, "changed": out != plain}
