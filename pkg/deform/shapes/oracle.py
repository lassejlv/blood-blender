# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender 5.3.1: read the complete KeyBlock list, meshes and lattice points after editing."""

import bpy
import drivers
import items
from mathutils import Vector


def activate(ob):
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)


def offsets(points, changes, field):
    for i, x, y, z in changes:
        setattr(points[i], field, getattr(points[i], field) + Vector((x, y, z)))


def weights(ob, members):
    if members:
        group = ob.vertex_groups.new(name="Mask")
        for i, weight in enumerate(members):
            if weight:
                group.add([i], weight, "REPLACE")


def add_keys(ob, case):
    specs = case.get("keys", {})
    if not specs.get("blocks"):
        return
    blocks = []
    for spec in specs["blocks"]:
        key = ob.shape_key_add(name=spec["name"], from_mix=False)
        blocks.append(key)
        for name, value in spec.items():
            if name not in {"name", "relative"}:
                setattr(key, name, value)
        key.value = spec.get("value", 0)
    for key, spec in zip(blocks, specs["blocks"]):
        key.relative_key = blocks[spec.get("relative", 0)]
    for i, *delta in case.get("deltas", []):
        offsets(blocks[i].data, [delta], "co")
    ob.active_shape_key_index = case.get("active", 0)
    ob.show_only_shape_key = case.get("show_only", False)
    ob.data.shape_keys.use_relative = specs.get("use_relative", True)
    ob.data.shape_keys.eval_time = specs.get("eval_time", 0)
    weights(ob, case.get("weights"))


def shape_state(ob):
    keys = ob.data.shape_keys
    blocks = list(keys.key_blocks) if keys else []
    return {
        "object": [ob.active_shape_key_index, ob.show_only_shape_key, len(blocks),
                   keys.use_relative if keys else True, keys.eval_time if keys else 0],
        "names": [item for k in blocks for item in (k.name, k.interpolation, k.vertex_group)],
        "settings": [v for k in blocks for v in (k.frame, k.value, k.select, blocks.index(k.relative_key),
                                                 k.mute, k.lock_shape, k.slider_min, k.slider_max)],
        "points": [v for k in blocks for p in k.data for v in p.co],
        "positions": [v for p in ob.data.vertices for v in p.co],
    }


def shapes(case, w):
    ob = drivers.add_object("Subject", items.make_mesh(case["mesh"]))
    activate(ob)
    op = case["feature"].split(".")[-1]
    other = None
    if "other" in case:
        other = drivers.add_object(case["other"], ob.data.copy())
        other.select_set(True)
        offsets(other.data.vertices, case.get("other_deltas", []), "co")
        other.data.update()
    add_keys(other if op == "shape_key_transfer" else ob, case)
    if case.get("duplicate"):
        bpy.ops.object.shape_key_copy()
    before = shape_state(ob)
    status = getattr(bpy.ops.object, op)(**case.get("props", {}))
    state = shape_state(ob)
    out = {"mesh": items.mesh(ob.data, w), "evaluated": items.mesh(drivers.evaluated(ob).data, w),
           "status": items.text(sorted(status)), "object": items.values(state["object"], w)}
    if state["names"]:
        out["names"] = items.text(state["names"])
        out["settings"] = items.values(state["settings"], w, 8)
        out["points"] = items.values(state["points"], w, 3)
    return {"out": out, "changed": before != state}


def lattice_state(lat):
    return {
        "grid": [lat.points_u, lat.points_v, lat.points_w, lat.use_outside],
        "settings": [lat.interpolation_type_u, lat.interpolation_type_v, lat.interpolation_type_w, lat.vertex_group],
        "rest": [x for p in lat.points for x in p.co],
        "points": [x for p in lat.points for x in p.co_deform],
        "selection": [p.select for p in lat.points],
        "softbody": [p.weight_softbody for p in lat.points],
        "weights": [sum(g.weight for g in p.groups) for p in lat.points],
    }


def lattice(case, w):
    lat = bpy.data.lattices.new("Cage")
    cage = drivers.add_object("Cage", lat)
    activate(cage)
    before = lattice_state(lat)
    props = dict(case.get("grid", {}))
    outside = props.pop("use_outside", False)
    items.set_props(lat, props)
    offsets(lat.points, case.get("offsets", []), "co_deform")
    for i in case.get("select", []):
        lat.points[i].select = True
    for i, goal in enumerate(case.get("softbody", [])):
        lat.points[i].weight_softbody = goal
    weights(cage, case.get("cage_weights"))
    lat.use_outside = outside
    feature = case["feature"]
    out = {}
    if feature.startswith("op."):
        before = lattice_state(lat)
        props = dict(case.get("props", {}))
        if isinstance(props.get("axis"), list):
            props["axis"] = set(props["axis"])
        if case.get("edit", True):
            bpy.ops.object.mode_set(mode="EDIT")
        status = getattr(bpy.ops.lattice, feature.split(".")[-1])(**props)
        bpy.ops.object.mode_set(mode="OBJECT")
        out["status"] = items.text(sorted(status))
    if feature == "modifier.LATTICE":
        cage.scale = case.get("scale", [1, 1, 1])
        cage.location = case.get("location", [0, 0, 0])
        ob = drivers.add_object("Subject", items.make_mesh(case["mesh"]))
        weights(ob, case.get("weights"))
        mod = ob.modifiers.new("Cage", "LATTICE")
        mod.object = cage
        items.set_props(mod, case.get("props", {}))
        result = drivers.evaluated(ob).data
        return {"out": {"mesh": items.mesh(result, w)}, "changed": not drivers.same(ob.data, result)}
    state = lattice_state(lat)
    for name, data in state.items():
        out[name] = items.text(data) if name == "settings" else items.values(data, w, 3 if name in {"rest", "points"} else 1)
    return {"out": out, "changed": before != state}
