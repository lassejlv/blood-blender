# SPDX-License-Identifier: GPL-3.0-or-later
"""Cloth and what it collides with, for the parity score: `./oracle_cloth.py:cloth`.

A case has
  mesh       the cloth, at the origin
  cloth      its settings (`ClothSettings`); with the feature physics.CLOTH, "props" goes over them
  collision  its collision settings (`ClothCollisionSettings`)
  groups     vertex groups by what they do (GROUPS below): a weight for each vertex, below 0 for none
  colliders  [{"mesh", "at": [x, y, z], "path": [[x, y, z] for each frame], "props"}]; with the feature
             physics.COLLISION, "props" of the case goes over those of the first one
  frames     how far to simulate, "read" the frames to compare
"""
import bpy
import numpy

import drivers  # run.py put the folder of these on the path
import items

GROUPS = {"pin": "vertex_group_mass", "structural": "vertex_group_structural_stiffness",
          "shear": "vertex_group_shear_stiffness", "bending": "vertex_group_bending", "shrink": "vertex_group_shrink",
          "internal": "vertex_group_intern", "pressure": "vertex_group_pressure"}
COLLISION_GROUPS = {"self": "vertex_group_self_collisions", "object": "vertex_group_object_collisions"}


def put_collider(i, spec, props):
    ob = drivers.add_object("collider %d" % i, items.make_mesh(spec["mesh"], "collider"))
    ob.location = spec.get("at", (0, 0, 0))
    for frame, co in enumerate(spec.get("path", ()), 1):
        ob.location = co
        ob.keyframe_insert("location", frame=frame)
    ob.modifiers.new("Collision", "COLLISION")
    items.set_props(ob.collision, spec.get("props"))
    items.set_props(ob.collision, props)


def simulate(case, colliders):
    ob = drivers.add_object("subject", items.make_mesh(case["mesh"]))
    over = case.get("props")
    for i, spec in enumerate(colliders):
        put_collider(i, spec, over if case["feature"] == "physics.COLLISION" and i == 0 else None)
    m = ob.modifiers.new("Cloth", "CLOTH")
    # Groups first: Blender locks the one for internal springs once the bending model is linear, and
    # still uses it.
    for name, weights in (case.get("groups") or {}).items():
        g = ob.vertex_groups.new(name=name)
        for v, weight in enumerate(weights):
            if weight >= 0:
                g.add([v], weight, "REPLACE")
        if name in GROUPS:
            setattr(m.settings, GROUPS[name], name)
        else:
            setattr(m.collision_settings, COLLISION_GROUPS[name], name)
    items.set_props(m.settings, case.get("cloth"))
    if case["feature"] == "physics.CLOTH":
        items.set_props(m.settings, over)
    items.set_props(m.collision_settings, case.get("collision"))
    for frame in range(1, case["frames"] + 1):  # The solver needs every frame, in order.
        bpy.context.scene.frame_set(frame)
        yield frame, drivers.evaluated(ob).data


def positions(me):
    a = numpy.empty(len(me.vertices) * 3, numpy.float32)
    me.vertices.foreach_get("co", a)
    return a


def cloth(case, w):
    colliders = case.get("colliders", [])
    out, plain = {}, None
    if case["feature"] == "physics.COLLISION":  # What the first collider changes is its own work.
        for _, me in simulate(case, colliders[1:]):
            plain = positions(me)
        drivers.clean()
    for frame, me in simulate(case, colliders):
        last = positions(me)
        if plain is None:
            plain = last
        if frame in case["read"]:
            out["frame %d" % frame] = items.mesh(me, w)
    return {"out": out, "changed": bool(numpy.abs(last - plain).max() > 1e-3)}
