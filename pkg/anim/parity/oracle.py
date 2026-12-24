# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender's answers for what the drivers of `tools/parity` have no way to ask."""
import bpy


def driver_values(case, w):
    import drivers
    import items

    scene = bpy.context.scene
    scene.frame_start = case["frame_start"]
    obj, a, b = [drivers.add_object(name, None) for name in ("Subject", "Source", "Other")]
    a.location, a.rotation_euler, a.scale = case["source"], case["turn"], case["scale"]
    b.location, b.rotation_euler = case["other"], case["second_turn"]
    props = case["props"]
    driver = obj.driver_add("location", 0).driver
    driver.type = props["type"]
    x = driver.variables.new()
    x.name = "x"
    x.type = props["variable"]
    if x.type == "CONTEXT_PROP":
        x.targets[0].data_path = "frame_start"
    else:
        x.targets[0].id = a
        if x.type == "TRANSFORMS":
            x.targets[0].transform_type = props.get("transform", "LOC_X")
        elif x.type == "SINGLE_PROP":
            x.targets[0].data_path = "scale[1]"
        else:
            x.targets[1].id = b
    y = driver.variables.new()
    y.name = "y"
    y.type = "SINGLE_PROP"
    y.targets[0].id = b
    y.targets[0].data_path = "location[1]"
    if driver.type == "SCRIPTED":
        driver.expression = "sin(x) + y * 2 + frame / 8"
    values = []
    for t in case["at"]:
        scene.frame_set(t)
        values.append(drivers.evaluated(obj).location.x)
    return {"out": {"values": items.values(values, w)}, "changed": any(values)}


def nla_values(case, w):
    import drivers
    import items

    obj = drivers.add_object("Subject", None)
    ad = obj.animation_data_create()
    for i, name in enumerate(("base", "upper")):
        values = case[name]
        a = bpy.data.actions.new(name)
        ad.action = a
        for j, frame in enumerate((1, 9)):
            obj.location.x, obj.scale.y = values[j], values[j + 2]
            obj.keyframe_insert("location", index=0, frame=frame)
            obj.keyframe_insert("scale", index=1, frame=frame)
        ad.action = None
        strip = ad.nla_tracks.new().strips.new(name, 1 + 4 * i, a)
        strip.action_slot = a.slots[0]
        if not i:
            strip.repeat = 4
        else:
            strip.scale, strip.repeat = 1.5, 2
            strip.use_reverse = case.get("reverse", False)
            strip.blend_type = case["props"]["blend_type"]
            strip.extrapolation = case["props"]["extrapolation"]
            strip.blend_in, strip.blend_out = case.get("blend_in", 0), case.get("blend_out", 0)
    values = []
    for t in case["at"]:
        bpy.context.scene.frame_set(int(t), subframe=t % 1)
        ob = drivers.evaluated(obj)
        values.extend([ob.location.x, ob.scale.y])
    return {"out": {"values": items.values(values, w, 2)}, "changed": len(set(values[::2])) > 1}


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
