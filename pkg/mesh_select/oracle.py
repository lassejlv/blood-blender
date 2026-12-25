# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs a selection operator in edit mode in the real Blender.

A case has what the operator driver of tools/parity takes, and also: hide (as select), history (a
list of ["verts", index], oldest first), active_face, times (how often to run the operator, at most until it cancels), may_cancel
(true when the operator may refuse: then whether it finished is compared), normal_vector (that of the tool settings, compared too), cursor_at (its place), and
others: more objects in edit mode, each with mesh, select, hide, history, active_face, groups (name: [[vertex, weight]]),
materials (names, or null for an empty slot), mirror (a modifier: its axes, and whether it merges), active_attribute, active_color, active_uv and matrix. view and cursor are rotations as w, x, y, z.
"""
import ctypes

import bmesh
import bpy
import numpy
from mathutils import Quaternion

import drivers
import items

KINDS = ("verts", "edges", "faces")
DOMAINS = ("point", "edge", "face")


def add(name, spec):
    me = items.make_mesh(spec["mesh"], name)
    ob = drivers.add_object(name, me)
    if "matrix" in spec:
        ob.matrix_world = drivers.matrix(spec["matrix"])
    for key, elems in zip(KINDS, (me.vertices, me.edges, me.polygons)):
        elems.foreach_set("select", [False] * len(elems))
    for key, elems in zip(KINDS, (me.vertices, me.edges, me.polygons)):
        for i in spec.get("select", {}).get(key, ()):
            elems[i].select = True
        for i in spec.get("hide", {}).get(key, ()):
            elems[i].hide = True
    if "mirror" in spec:
        m = ob.modifiers.new("Mirror", "MIRROR")
        m.use_axis = spec["mirror"]["axes"]
        m.use_mirror_merge = spec["mirror"]["merge"]
    for group, weights in spec.get("groups", {}).items():
        g = ob.vertex_groups.new(name=group)
        for i, x in weights:
            g.add([i], x, "REPLACE")
    if "active_attribute" in spec:
        me.attributes.active = me.attributes[spec["active_attribute"]]
    if "active_color" in spec:
        me.color_attributes.active_color_name = spec["active_color"]
    if "active_uv" in spec:
        me.uv_layers.active = me.uv_layers[spec["active_uv"]]
    for m in spec.get("materials", ()):
        me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m) if m else None)
    ob.select_set(True)
    return ob


def state(ob):
    """Everything an operator that selects can change."""
    bm = bmesh.from_edit_mesh(ob.data)
    seqs = [bm.verts, bm.edges, bm.faces]
    for s in seqs:
        s.index_update()
    kind = {bmesh.types.BMVert: 0, bmesh.types.BMEdge: 1, bmesh.types.BMFace: 2}
    return {
        "select": [[e.select for e in s] for s in seqs], "hide": [[e.hide for e in s] for s in seqs],
        "history": [x for e in bm.select_history for x in (kind[type(e)], e.index)],
        "active": [bm.faces.active.index if bm.faces.active else -1],
        "co": [x for v in bm.verts for x in v.co],
        "numbers": [[e[layer] for e in s] for s in seqs for kind in (s.layers.float, s.layers.bool, s.layers.int) for layer in kind.values()],
        "corners": [x for f in bm.faces for l in f.loops for x in (l.vert.index, *(x for m in bm.loops.layers.uv.values() for x in l[m].uv),
                                                                  *(x for m in bm.loops.layers.float_color.values() for x in l[m]))],
        "marks": [[e.seam for e in bm.edges], [e.smooth for e in bm.edges], [f.smooth for f in bm.faces]],
    }


def corner_normals(ob):
    """The custom normals as they are stored, two numbers a corner. BMesh does not show them to scripts."""
    a = ob.data.attributes.get("custom_normal")
    if not a or a.data_type != "INT16_2D":
        return []
    out = [0] * (2 * len(a.data))
    a.data.foreach_get("value", out)
    return out


def run(case, w):
    specs = [case, *case.get("others", ())]
    obs = [add("subject" if i == 0 else "other %d" % i, s) for i, s in enumerate(specs)]
    bpy.context.view_layer.objects.active = obs[0]
    mode = [k in case["select"] for k in KINDS]
    module, name = case["feature"].split(".")[1:]
    scene = bpy.context.scene
    scene.cursor.rotation_mode = "QUATERNION"
    scene.cursor.rotation_quaternion = case.get("cursor", (1, 0, 0, 0))
    scene.cursor.location = case.get("cursor_at", (0, 0, 0))
    with drivers.window_override():
        if "view" in case:
            # Without a window Blender crashes when it updates a view. DNA_view3d_types.h: RegionView3D
            # starts with winmat, viewmat and viewinv, 16 numbers each, column by column.
            numbers = (ctypes.c_float * 48).from_address(bpy.context.region_data.as_pointer())
            numbers[16:32] = [x for column in Quaternion(case["view"]).inverted().to_matrix().to_4x4().col for x in column]
            numbers[32:48] = [x for column in Quaternion(case["view"]).to_matrix().to_4x4().col for x in column]
        settings = bpy.context.tool_settings
        settings.mesh_select_mode = mode
        settings.normal_vector = case.get("normal_vector", (0, 0, 0))
        stored = [corner_normals(ob) for ob in obs], list(settings.normal_vector)
        bpy.ops.object.mode_set(mode="EDIT")
        for ob, spec in zip(obs, specs):
            bm = bmesh.from_edit_mesh(ob.data)
            for s in (bm.verts, bm.edges, bm.faces):
                s.ensure_lookup_table()
            for key, i in spec.get("history", ()):
                bm.select_history.add(getattr(bm, key)[i])
            # A mesh made by a script starts with its first face active.
            bm.faces.active = bm.faces[spec["active_face"]] if "active_face" in spec else None
        before = [state(ob) for ob in obs], mode
        props = {k: set(v) if isinstance(v, list) and (not v or isinstance(v[0], str)) else v for k, v in case.get("props", {}).items()}
        for i in range(case.get("times", 1)):
            try:
                result = getattr(getattr(bpy.ops, module), name)("EXEC_DEFAULT", **props)
            except RuntimeError:
                # An operator that reports an error.
                if not case.get("may_cancel"):
                    raise
                result = {"CANCELLED"}
            if i and "CANCELLED" in result:
                break
            finished = "FINISHED" in result
            if not finished and not case.get("may_cancel"):
                raise RuntimeError("the operator answered %s" % sorted(result))
        after = [state(ob) for ob in obs], list(bpy.context.tool_settings.mesh_select_mode)
        bpy.ops.object.mode_set(mode="OBJECT")
        stored_after = [corner_normals(ob) for ob in obs], list(settings.normal_vector)
    out = {"mode": items.values(after[1], w, 3)}
    if "normal_vector" in case:
        out["normal vector"] = items.values(stored_after[1], w, 3)
    if case.get("may_cancel"):
        out["finished"] = items.values([finished], w)
    for ob, s in zip(obs, after[0]):
        out[ob.name] = items.mesh(ob.data, w, case.get("attributes", []))
        if "custom_normal" in out[ob.name]["attributes"] and corner_normals(ob):
            # As parts of the whole range, so that a hundredth of it is a hundredth of an angle.
            data = numpy.array(corner_normals(ob), numpy.float32) / numpy.float32(32767)
            out[ob.name]["attributes"]["custom_normal"] = {"domain": "corner", "size": 2, "data": w.array(data)}
        for flag in ("select", "hide"):
            for key, domain, on in zip(KINDS, DOMAINS, s[flag]):
                out[ob.name]["attributes"]["%s_%s" % (flag, key)] = {"domain": domain, "size": 1, "data": w.array(on, "u8")}
        out[ob.name + " history"] = items.values(s["history"], w, 2)
        out[ob.name + " active face"] = items.values(s["active"], w)
    return {"out": out, "changed": before != after or stored != stored_after}
