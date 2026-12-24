# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender's answers for what the drivers of `tools/parity` have no way to ask."""
import bpy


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
