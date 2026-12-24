# SPDX-License-Identifier: GPL-3.0-or-later
"""Fluid domains for the parity score: `./oracle_fluid.py:domain` and `./oracle_fluid.py:field`.

A case has "domain" and "flows", "effectors": each {"mesh", "location", "rotation", "scale", "props", and for a
moving one "to": [x, y, z] and "until": the frame it gets there}. "frames" says how far to simulate,
"read" which frames to compare. `field` adds "body", a loose cloud of points that a fluid field pushes.
"""
import tempfile

import bpy
import numpy

import drivers  # run.py put the folder of these on the path
import items


def move(ob, spec):
    if "to" not in spec:
        return
    a = ob.location.copy()
    for co, frame in ((a, 1), (spec["to"], spec["until"])):
        ob.location = co
        ob.keyframe_insert("location", frame=frame)
    act = ob.animation_data.action
    for c in act.layers[0].strips[0].channelbags[0].fcurves:
        for k in c.keyframe_points:
            k.interpolation = "LINEAR"
    ob.location = a


def place(ob, spec):
    """Not as a matrix, which Blender would take apart and put together again with other last bits."""
    ob.location = spec.get("location", (0, 0, 0))
    ob.rotation_euler = spec.get("rotation", (0, 0, 0))
    ob.scale = spec.get("scale", (1, 1, 1))


def put(name, spec, kind):
    ob = drivers.add_object(name, items.make_mesh(spec["mesh"], name))
    place(ob, spec)
    move(ob, spec)
    m = ob.modifiers.new("Fluid", "FLUID")
    m.fluid_type = kind
    s = {"DOMAIN": m.domain_settings, "FLOW": m.flow_settings, "EFFECTOR": m.effector_settings}[kind]
    if kind == "DOMAIN":
        s.cache_directory = tempfile.mkdtemp()
        s.cache_type = "REPLAY"
    items.set_props(s, spec.get("props"))
    return ob


def scene(case):
    bpy.context.scene.frame_set(0)
    bpy.context.scene.render.fps = case.get("fps", 24)
    dom = put("domain", case["domain"], "DOMAIN")
    # What the feature under test is set to comes from "props"; the rest of the scene from the lists.
    for i, f in enumerate(case.get("flows", ())):
        put("flow %d" % i, merged(case, f, "physics.FLUID_FLOW", i), "FLOW")
    for i, f in enumerate(case.get("effectors", ())):
        put("effector %d" % i, merged(case, f, "physics.FLUID_EFFECTOR", i), "EFFECTOR")
    if case["feature"] == "physics.FLUID_DOMAIN":
        items.set_props(dom.modifiers[0].domain_settings, case.get("props"))
    return dom


def merged(case, spec, feature, i):
    if i or case["feature"] != feature:
        return spec
    return {**spec, "props": {**spec.get("props", {}), **case.get("props", {})}}


def grid(s, name, w, size=1):
    a = numpy.empty(len(getattr(s, name)), numpy.float32)
    getattr(s, name).foreach_get(a) if hasattr(getattr(s, name), "foreach_get") else a.__setitem__(slice(None), getattr(s, name)[:])
    return items.values(a, w, size)


def domain(case, w):
    ob = scene(case)
    out, smoke = {}, 0.0
    for f in range(1, case["frames"] + 1):
        bpy.context.scene.frame_set(f)
        if f not in case.get("read", [case["frames"]]):
            continue
        s = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).modifiers[0].domain_settings
        out["%d resolution" % f] = items.values(list(s.domain_resolution), w, 3, "i32")
        for name, size in (("density", 1), ("velocity", 3), ("heat", 1), ("flame", 1), ("color", 4)):
            out["%d %s" % (f, name)] = grid(s, name + "_grid", w, size)
        smoke += sum(s.density_grid) + sum(s.flame_grid) + sum(abs(x) for x in s.velocity_grid)
    return {"out": out, "changed": smoke > 0}


def field(case, w):
    """Soft body points without springs, goal or gravity: only the field moves them."""
    dom = scene(case)
    bpy.ops.object.effector_add(type="FLUID")
    e = bpy.context.object
    place(e, case)
    e.field.source_object = dom
    items.set_props(e.field, case.get("props"))
    ob = drivers.add_object("body", items.make_mesh(case["body"]["mesh"], "body"))
    place(ob, case["body"])
    s = ob.modifiers.new("soft", "SOFT_BODY").settings
    s.use_goal = s.use_edges = False
    s.effector_weights.gravity = 0
    out, first = {}, None
    for f in range(1, case["frames"] + 1):
        bpy.context.scene.frame_set(f)
        me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        a = numpy.empty(len(me.vertices) * 3, numpy.float32)
        me.vertices.foreach_get("co", a)
        first = a.copy() if first is None else first
        if f in case.get("read", [case["frames"]]):
            out["%d positions" % f] = items.values(a, w, 3)
    return {"out": out, "changed": bool(numpy.abs(a - first).max() > 1e-4)}
