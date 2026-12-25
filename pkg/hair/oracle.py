# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs an operator on hair curves in the real Blender.

A case has: objects, a list of
    {"name", "shape": a name in the file shapes, "attributes": {name: [domain, type, values]}, "data": {property: value},
     "active_attribute": name, "matrix": [16 numbers, row by row]}
meshes, a list of {"name", "verts", "faces", "uv": [a pair for each corner], "matrix"}; "surface" of an object names one.
paint, properties of the settings for drawn curves. mode (EDIT, SCULPT_CURVES or OBJECT), feature, props, times, and run, the operator when the feature does not name it. The first object is active, or the
one that active names, and all are selected.
With show, what the objects show is compared too. With forget_unused, handles count as zero on curves that are not Bezier curves, and weights on those that are not NURBS
curves; without a curve of that type they are left out. They mean nothing there, and after a change of type Blender has whatever was in memory.

A shape has sizes, positions, types (one for each curve) and attributes as above. An attribute whose values are a number, or
"even", "thirds" or "none", gets that number everywhere, or true at every second, third or no element.
"""
import json
import math

import bpy
import numpy

import drivers
import items

FIELD = {"FLOAT_VECTOR": "vector", "FLOAT2": "vector", "FLOAT_COLOR": "color", "BYTE_COLOR": "color"}


def spread(values, count):
    if isinstance(values, str):
        step = {"even": 2, "thirds": 3, "none": count + 1}[values]
        return [i % step == step - 1 for i in range(count)]
    return values if isinstance(values, list) else [values] * count


def set_attribute(cu, name, spec):
    domain, kind, values = spec
    a = cu.attributes.get(name) or cu.attributes.new(name, kind, domain)
    values = numpy.array(spread(values, len(a.data)))
    a.data.foreach_set(FIELD.get(kind, "value"), values.astype({"BOOLEAN": bool, "INT": numpy.int32, "INT8": numpy.int32}.get(kind, numpy.float32)).ravel())


def add(spec, shapes):
    shape = shapes[spec["shape"]]
    cu = bpy.data.hair_curves.new(spec["name"])
    fill(cu, shape, spec)
    if "surface" in spec:
        cu.surface = bpy.data.objects[spec["surface"]]
    if "active_attribute" in spec:
        cu.attributes.active = cu.attributes[spec["active_attribute"]]
    return show(spec, cu)


def fill(cu, shape, spec):
    cu.add_curves(shape["sizes"])
    cu.position_data.foreach_set("vector", numpy.array(shape["positions"], numpy.float32).ravel())
    for kind in sorted(set(shape.get("types", ()))):
        cu.set_types(type=kind, indices=[i for i, k in enumerate(shape["types"]) if k == kind])
    for name, a in {**shape.get("attributes", {}), **spec.get("attributes", {})}.items():
        set_attribute(cu, name, a)
    for key, value in spec.get("data", {}).items():
        setattr(cu, key, value)


def show(spec, data):
    ob = bpy.data.objects.new(spec["name"], data)
    bpy.context.collection.objects.link(ob)
    if "matrix" in spec:
        ob.matrix_world = drivers.matrix(spec["matrix"])
    return ob


def add_mesh(spec):
    me = bpy.data.meshes.new(spec["name"])
    me.from_pydata(spec["verts"], [], spec["faces"])
    if "uv" in spec:
        me.uv_layers.new(name="UVMap").uv.foreach_set("vector", numpy.array(spec["uv"], numpy.float32).ravel())
    return show(spec, me)


def state(ob, w, forget=False):
    names = {a.name for a in ob.data.attributes} - {"position"}
    unused = {"handle_left": 2, "handle_right": 2, "handle_type_left": 2, "handle_type_right": 2, "nurbs_weight": 3}
    for name in (names & set(unused) if forget else ()):
        data = ob.data.attributes[name].data
        kinds = ob.data.attributes.get("curve_type")
        if not kinds or unused[name] not in [k.value for k in kinds.data]:
            names.discard(name)
            continue
        for i, c in enumerate(ob.data.curves):
            if kinds.data[i].value != unused[name]:
                for i in range(c.first_point_index, c.first_point_index + c.points_length):
                    if hasattr(data[i], "vector"):
                        data[i].vector = (0, 0, 0)
                    else:
                        data[i].value = 0
    return items.curves(ob.data, w, names)


def everything(w, forget=False):
    obs = sorted((o for o in bpy.data.objects if o.type == "CURVES"), key=lambda o: o.name)
    lines, out = [], {}
    for ob in obs:
        lines.append("%s %s %s %s" % (ob.name, ob.data.name, ob.data.selection_domain, ob.mode))
        if ob.parent:
            on = ob.data.surface
            lines.append("%s on %s %s, child of %s, rest %s" % (ob.name, on.name, ob.data.surface_uv_map, ob.parent.name, str(on.add_rest_position_attribute).lower()))
            out[ob.name + " inverse"] = items.transforms([ob.matrix_parent_inverse], w)
        for m in ob.modifiers:
            tree = m.node_group
            lines.append("%s has %s: %s, %s, %d links" % (ob.name, m.name, tree.name, " ".join(sorted(n.bl_idname for n in tree.nodes)), len(tree.links)))
        if len(ob.data.curves):
            out[ob.name + " curves"] = state(ob, w, forget)
        else:
            lines.append(ob.name + " is empty")
        out[ob.name + " place"] = items.values([*ob.location, *ob.rotation_euler, *ob.scale], w, 3)
    out["scene"] = items.text(lines)
    return out


class Plain:
    """Takes the place of the writer where a state is only compared."""

    def array(self, values, kind="f32"):
        return numpy.asarray(values, numpy.float32).ravel().tolist()


def systems(w):
    """The particle systems of all objects, with their hairs."""
    lines, out = [], {}
    for ob in sorted(bpy.data.objects, key=lambda o: o.name):
        for m in ob.modifiers:
            if m.type != "PARTICLE_SYSTEM":
                continue
            p, s = m.particle_system, m.particle_system.settings
            lines.append("%s %s %s %s %s %d %d %d %s" % (ob.name, m.name, p.name, s.name, s.type, s.count, s.display_step, s.hair_step, s.render_type))
            if not p.is_edited:
                continue
            out[p.name + " sizes"] = items.values([len(x.hair_keys) for x in p.particles], w, 1)
            out[p.name + " keys"] = items.values([v for x in p.particles for k in x.hair_keys for v in (*k.co_local, k.time, k.weight)], w, 5)
    out["systems"] = items.text(lines)
    return out


def particles(case, w):
    """Curves to particle hair, or particle hair to curves. "grow" has the settings of a hair system on the first mesh,
    which is active then."""
    with open(case["shapes"]) as f:
        shapes = json.load(f)
    for spec in case.get("meshes", ()):
        add_mesh(spec)
    obs = [add(spec, shapes) for spec in case.get("objects", ())]
    bpy.ops.object.select_all(action="DESELECT")
    ground = bpy.data.objects[case["meshes"][0]["name"]]
    for left in list(bpy.data.particles):
        bpy.data.particles.remove(left)
    with drivers.window_override():
        if "grow" in case:
            bpy.context.view_layer.objects.active = ground
            bpy.ops.object.particle_system_add()
            for key, value in {"type": "HAIR", **case["grow"]}.items():
                setattr(ground.particle_systems[0].settings, key, value)
        for ob in obs:
            ob.select_set(True)
            bpy.context.view_layer.objects.active = obs[0]
        for op in case["ops"]:
            if op.endswith("from_particle_system"):
                bpy.context.view_layer.objects.active = ground
            bpy.context.view_layer.update()
            result = getattr(bpy.ops.curves, op)("EXEC_DEFAULT")
            if "FINISHED" not in result:
                raise RuntimeError("the operator answered %s" % sorted(result))
        bpy.context.view_layer.update()
        return {"out": {**everything(w), **systems(w)}, "changed": True}


def number(v):
    return " = %d" % math.floor(v * 1000 + 0.5)


def shown(v):
    if isinstance(v, str):
        return " = " + v
    if isinstance(v, (bool, int, float)):
        return number(v)
    return "" if v is None or isinstance(v, bpy.types.ID) or not hasattr(v, "__len__") else " = " + "".join(number(x) for x in v)


def groups():
    """Every node group, in lines of text."""
    lines = []
    for t in bpy.data.node_groups:
        for x in t.interface.items_tree:
            if x.item_type == "SOCKET":
                lines.append("%s %s %s %s%s" % (t.name, "takes" if x.in_out == "INPUT" else "gives", x.identifier, x.name, shown(getattr(x, "default_value", None)) if x.in_out == "INPUT" else ""))
        for k in t.links:
            lines.append("%s: %s/%s to %s/%s" % (t.name, k.from_node.name, k.from_socket.identifier, k.to_node.name, k.to_socket.identifier))
        for n in t.nodes:
            group = getattr(n, "node_tree", None)
            lines.append("%s has %s %s%s in %s%s" % (t.name, n.name, n.bl_idname, " " + group.name if group else "", n.parent.name if n.parent else "", ", muted" if n.mute else ""))
            for x in n.inputs:
                v = "" if x.is_linked else shown(getattr(x, "default_value", None))
                if v:
                    lines.append("%s: %s/%s%s" % (t.name, n.name, x.identifier, v))
    return sorted(lines)


def empty(case, w):
    """Adds empty hair to a mesh. With "hair", the name of a shape, the hair gets these curves, the ground bends, and what the
    hair shows then is compared, in the last of so many frames. "mode" is that of Hair Dynamics."""
    with open(case["shapes"]) as f:
        shapes = json.load(f)
    for t in list(bpy.data.node_groups):
        bpy.data.node_groups.remove(t)
    ground = add_mesh(case["meshes"][0])
    bpy.ops.object.select_all(action="DESELECT")
    with drivers.window_override():
        for _ in range(case.get("times", 1)):
            bpy.context.view_layer.objects.active = ground
            bpy.ops.object.curves_empty_hair_add()
        ob = bpy.context.object
        if "hair" not in case:
            lines = ["Ground has %s: %s" % (m.name, m.node_group.name) for m in ground.modifiers]
            return {"out": {"ground": items.text(lines), "groups": items.text(groups()), **everything(w)}, "changed": True}
        fill(ob.data, shapes[case["hair"]], {})
        bpy.ops.object.mode_set(mode="SCULPT_CURVES")
        bpy.ops.curves.snap_curves_to_surface()
        bpy.ops.object.mode_set(mode="OBJECT")
        if "mode" in case:
            ob.modifiers[0].properties.inputs["Socket_44"].value = case["mode"]
        bend = ground.modifiers.new("Bend", "SIMPLE_DEFORM")
        for key, value in case["bend"].items():
            setattr(bend, key, value)
        scene = bpy.context.scene
        for frame in range(1, case.get("frames", 1) + 1):
            scene.frame_set(frame)
        geometry = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).evaluated_geometry()
        return {"out": {"shown": items.curves(geometry.curves, w, ())}, "changed": True}


def run(case, w):
    with open(case["shapes"]) as f:
        shapes = json.load(f)
    bpy.ops.object.select_all(action="DESELECT")
    for spec in case.get("meshes", ()):
        add_mesh(spec)
    obs = [add(spec, shapes) for spec in case["objects"]]
    bpy.context.view_layer.objects.active = obs[0] if obs else None
    for ob in obs:
        ob.select_set(True)
    if "active" in case:
        bpy.context.view_layer.objects.active = bpy.data.objects[case["active"]]
        bpy.context.view_layer.objects.active.select_set(True)
    with drivers.window_override():
        mode = case.get("mode", "EDIT")
        if mode != "OBJECT" and obs:
            bpy.ops.object.mode_set(mode=mode)
        for key, value in case.get("paint", {}).items():
            setattr(bpy.context.scene.tool_settings.curve_paint_settings, key, value)
        before = everything(Plain())
        module, op = (case.get("run") or case["feature"][3:]).split(".")
        props = dict(case.get("props", {}))
        if op == "draw":
            props["stroke"] = [{**s, "name": "", "mouse_event": (0, 0), "time": 0, "is_start": i == 0, "size": 1, "x_tilt": 0, "y_tilt": 0} for i, s in enumerate(props["stroke"])]
        for _ in range(case.get("times", 1)):
            result = getattr(getattr(bpy.ops, module), op)("EXEC_DEFAULT", **props)
            if "FINISHED" not in result:
                raise RuntimeError("the operator answered %s" % sorted(result))
        changed = everything(Plain()) != before
        out = everything(w, case.get("forget_unused"))
        if case.get("show"):
            graph = bpy.context.evaluated_depsgraph_get()
            for ob in obs:
                shown = ob.evaluated_get(graph).evaluated_geometry()
                out[ob.name + " shown"] = items.curves(shown.curves, w, ())
        return {"out": out, "changed": changed}
