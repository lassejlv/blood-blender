# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender's answers about multires. The modifier alone has no displacement, so this makes some with
the real operators first: `top` smooth levels, then every coordinate moved by up to `amount`.

A case has "mesh", "props" (of the modifier, or for operators also theirs), "top", "level" and "amount".
"""
import bpy
import drivers
import items
import numpy

OWN = {"mode", "apply_heuristic"}  # properties of the operators; the others are the modifier's


def coordinates(me):
    a = numpy.empty(len(me.vertices) * 3, numpy.float32)
    me.vertices.foreach_get("co", a)
    return a


def rough(co, amount, seed):
    i = numpy.repeat(numpy.arange(len(co) // 3, dtype=numpy.int64), 3)
    k = numpy.tile(numpy.arange(3, dtype=numpy.int64), len(co) // 3)
    n = ((i * 7919 + k * 104729 + seed * 1299709) % 2001) / 1000 - 1
    return co + n.astype(numpy.float32) * numpy.float32(amount)


def reshape(ob, amount, seed):
    me = bpy.data.meshes.new_from_object(drivers.evaluated(ob))
    me.vertices.foreach_set("co", rough(coordinates(me), amount, seed))
    source = drivers.add_object("source", me)
    bpy.context.view_layer.update()
    source.select_set(True)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    if bpy.ops.object.multires_reshape(modifier="m") != {"FINISHED"}:
        raise RuntimeError("Blender would not reshape")
    bpy.data.objects.remove(source)


def shape(ob, level, w):
    ob.modifiers["m"].levels = level
    return items.mesh(drivers.evaluated(ob).data, w)


def multires(case, w):
    props = case.get("props") or {}
    own = {k: v for k, v in props.items() if k in OWN}
    top, amount = case.get("top", 2), case.get("amount", 0.05)
    level = case.get("level", top)
    ob = drivers.add_object("subject", items.make_mesh(case["mesh"]))
    bpy.context.view_layer.objects.active = ob
    m = ob.modifiers.new("m", "MULTIRES")
    items.set_props(m, {k: v for k, v in props.items() if k not in OWN})
    kind = case["feature"].rsplit(".", 1)[1]
    if case.get("fresh"):
        bpy.ops.object.multires_subdivide(modifier="m", **own)
        return {"mesh": shape(ob, 1, w)}
    for _ in range(top):
        bpy.ops.object.multires_subdivide(modifier="m", mode="CATMULL_CLARK")
    m.levels = top
    reshape(ob, amount, 0)
    if kind == "multires_subdivide":
        bpy.ops.object.multires_subdivide(modifier="m", **own)
        return {"mesh": shape(ob, top + 1, w)}
    if kind == "multires_reshape":
        m.levels = level
        reshape(ob, amount, 1)
        return {"mesh": shape(ob, level, w), "top": shape(ob, top, w)}
    if kind == "multires_higher_levels_delete":
        m.levels = level
        bpy.ops.object.multires_higher_levels_delete(modifier="m")
        return {"levels": items.values([m.total_levels], w), "mesh": shape(ob, level, w)}
    if kind == "multires_base_apply":
        bpy.ops.object.multires_base_apply(modifier="m", **own)
        return {"base": items.mesh(ob.data, w), "mesh": shape(ob, top, w)}
    return {"mesh": shape(ob, level, w)}
