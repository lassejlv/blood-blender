# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs an operator on the attributes of a mesh in the real Blender, in object or edit mode.

A case has mesh, layers (attributes of the mesh file to have, in this order; "x=a_int" has a_int under
the name x), edit, select, hide, groups (names of vertex groups), active, active_color, render_color,
active_uv, render_uv, may_cancel and props. others are more objects with the same keys.
"""
import bmesh
import bpy
import numpy

import drivers
import items

KINDS = ("verts", "edges", "faces")


def add(name, spec):
    raw = items.read(spec["mesh"]) if isinstance(spec["mesh"], str) else spec["mesh"]
    me = items.make_mesh({k: v for k, v in raw.items() if k != "attributes"}, name)
    ob = drivers.add_object(name, me)
    for layer in spec["layers"]:
        to, _, source = layer.partition("=")
        a = raw["attributes"][source or to]
        if a["type"] in ("BYTE_COLOR", "FLOAT4"):
            new = me.attributes.new(to, a["type"], a["domain"].upper())
            byte = a["type"] == "BYTE_COLOR"
            new.data.foreach_set("color_srgb" if byte else "vector", [x / 255 if byte else x for x in a["data"]])
        else:
            items.add_attribute(me, to, a)
    elems = me.vertices, me.edges, me.polygons
    for e in elems:
        e.foreach_set("select", [False] * len(e))
    for key, e in zip(KINDS, elems):
        for i in spec.get("select", {}).get(key, ()):
            e[i].select = True
        for i in spec.get("hide", {}).get(key, ()):
            e[i].hide = True
    for group in spec.get("groups", ()):
        ob.vertex_groups.new(name=group)
    if spec.get("active"):
        me.attributes.active = me.attributes[spec["active"]]
    if spec.get("active_color"):
        me.color_attributes.active_color_name = spec["active_color"]
        me.color_attributes.render_color_index = [a.name for a in me.color_attributes].index(spec["render_color"])
    if spec.get("active_uv"):
        me.uv_layers[spec["active_uv"]].active = True
        me.uv_layers[spec["render_uv"]].active_render = True
    ob.select_set(True)
    return ob


def names(ob):
    me = ob.data
    uv = me.uv_layers.active
    # Without a rendered one it is the active one: the port has no name for "none of them".
    shown_uv = next((u.name for u in me.uv_layers if u.active_render), uv.name if uv else "")
    return ["active %s" % (me.attributes.active.name if me.attributes.active else ""),
            "color %s, rendered %s" % (me.color_attributes.active_color_name, me.color_attributes.default_color_name),
            "UV map %s, rendered %s" % (uv.name if uv else "", shown_uv)]


def shown(me):
    return [a for a in me.attributes if a.name != "position" and (not a.name.startswith(".") or a.name.startswith(".sculpt"))]


def values(a, w):
    if a.data_type == "STRING":
        return None
    if a.data_type in ("BYTE_COLOR", "FLOAT4"):
        byte = a.data_type == "BYTE_COLOR"
        data = numpy.empty(len(a.data) * 4, numpy.float32)
        a.data.foreach_get("color_srgb" if byte else "vector", data)
        return {"domain": a.domain.lower(), "size": 4, "data": w.array(numpy.rint(data * 255) if byte else data)}
    data, size, kind = items.attribute_array(a, len(a.data))
    return {"domain": a.domain.lower(), "size": size, "data": w.array(data, kind)}


def summary(ob, w):
    """What can change, as items: the names have to be asked for in the mode the operator ran in."""
    me = ob.data
    out = items.mesh(me, w, ())
    for a in shown(me):
        v = values(a, w)
        if v:
            out["attributes"][a.name] = v
    lines = sorted("%s: %s on %s" % (a.name, a.data_type, a.domain.lower()) for a in shown(me))
    groups = []
    for g in ob.vertex_groups:
        weight = [0.0] * len(me.vertices)
        for v in me.vertices:
            for x in v.groups:
                if x.group == g.index:
                    weight[v.index] = x.weight
        groups.append("group %s" % g.name)
        out["attributes"]["group %d" % g.index] = {"domain": "point", "size": 1, "data": w.array(weight)}
    if groups:
        groups.append("active group %d" % ob.vertex_groups.active_index)
    return out, lines, groups


class Plain:
    """Takes the place of a Writer when the numbers are only looked at."""

    def array(self, x, kind="f32"):
        return numpy.asarray(x, dtype=items.TYPES[kind]).tobytes()


def look(ob):
    return repr(summary(ob, Plain()))


def run(case, w):
    specs = [case, *case.get("others", ())]
    obs = [add("subject" if i == 0 else "other %d" % i, s) for i, s in enumerate(specs)]
    bpy.context.view_layer.objects.active = obs[0]
    module, name = case["feature"].split(".")[1:]
    with drivers.window_override():
        bpy.context.tool_settings.mesh_select_mode = [k in case.get("select", {"verts": []}) for k in KINDS]
        edit = case.get("edit", False)
        if edit:
            # Going through edit mode once first, so that the comparison sees only the operator.
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.object.mode_set(mode="OBJECT")
        before = [look(ob) for ob in obs]
        if edit:
            bpy.ops.object.mode_set(mode="EDIT")
        named = [names(ob) for ob in obs]
        try:
            result = getattr(getattr(bpy.ops, module), name)("EXEC_DEFAULT", **case.get("props", {}))
        except (RuntimeError, TypeError):
            # A TypeError is a domain that a mesh does not have.
            if not case.get("may_cancel"):
                raise
            result = {"CANCELLED"}
        if "FINISHED" not in result and not case.get("may_cancel"):
            raise RuntimeError("the operator answered %s" % sorted(result))
        after = [names(ob) for ob in obs]
        if edit:
            bpy.ops.object.mode_set(mode="OBJECT")
    out = {"finished": items.values(["FINISHED" in result], w)}
    for ob, own in zip(obs, after):
        mesh, lines, groups = summary(ob, w)
        out[ob.name] = mesh
        out[ob.name + " names"] = items.text(lines + own + groups)
    changed = named != after or before != [look(ob) for ob in obs]
    return {"out": out, "changed": changed}


def keyed(case, w):
    """Shape keys in edit mode. keys: each has a name, offsets (an attribute of the mesh file to add to the
    positions), relative (the number of a key) and lock. active: the number of the key to edit."""
    obs = []
    for i, spec in enumerate([case, *case.get("others", ())]):
        raw = items.read(spec["mesh"])
        me = items.make_mesh({k: v for k, v in raw.items() if k != "attributes"}, "mesh")
        ob = drivers.add_object("subject" if i == 0 else "other %d" % i, me)
        base = numpy.array(raw["positions"], numpy.float32)
        for key in spec["keys"]:
            block = ob.shape_key_add(name=key["name"], from_mix=False)
            offsets = raw["attributes"][key["offsets"]]["data"] if key.get("offsets") else [0] * len(base)
            block.points.foreach_set("co", base + numpy.array(offsets, numpy.float32))
            block.lock_shape = key.get("lock", False)
        for key in spec["keys"]:
            blocks = me.shape_keys.key_blocks
            blocks[key["name"]].relative_key = blocks[key.get("relative", 0)]
        if spec["keys"]:
            ob.active_shape_key_index = spec.get("active", 0)
        for e in (me.vertices, me.edges, me.polygons):
            e.foreach_set("select", [False] * len(e))
        for v in spec["select"]["verts"]:
            me.vertices[v].select = True
        ob.select_set(True)
        obs.append(ob)
    bpy.context.view_layer.objects.active = obs[0]

    def look():
        out = {}
        for ob in obs:
            bm = bmesh.from_edit_mesh(ob.data)
            out[ob.name + " shown"] = [x for v in bm.verts for x in v.co]
            for name, layer in bm.verts.layers.shape.items():
                out[ob.name + " " + name] = [x for v in bm.verts for x in v[layer]]
        return out

    with drivers.window_override():
        bpy.context.tool_settings.mesh_select_mode = (True, False, False)
        bpy.ops.object.mode_set(mode="EDIT")
        before = look()
        try:
            result = getattr(bpy.ops.mesh, case["feature"].split(".")[2])("EXEC_DEFAULT", **case.get("props", {}))
        except RuntimeError:
            result = {"CANCELLED"}
        after = look()
        bpy.ops.object.mode_set(mode="OBJECT")
    out = {k: items.values(v, w, 3) for k, v in after.items()}
    out["finished"] = items.values(["FINISHED" in result], w)
    return {"out": out, "changed": before != after}
