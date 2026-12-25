# SPDX-License-Identifier: GPL-3.0-or-later
"""Drivers for checks of geometry nodes that need more than one node.

`node`: what the driver `node` of tools/parity does, with every kind of geometry as input and a "frame".

`tree`: a case has "interface" {"in": [["Name", "NodeSocketFloat"], ..], "out": [..]}, "nodes" and
"links". They become a node group, and the group node is read as the driver `node` reads any other,
with the same "inputs" and "outputs".

    "nodes": [{"name": "set", "type": "GeometryNodeSetPosition", "props": {}, "inputs": {"Offset": [0, 0, 1]}}]
    "links": [["Group Input", "Geometry", "set", "Geometry"], ["set", "Geometry", "Group Output", "Geometry"]]

An input or a setting can be a data-block: {"data": "OBJECT", "name": "a"} makes it, or takes the one of that name.
A "FONT" can be named by a file, "./shapes/a.json" with {"font": [the bytes of a font file]}: evaluation does not
read from the disk, so this is how both sides get the same one.

A geometry can be more than a mesh. It is {"join": [..]} of any of these, or one of them:

    "fixture:cube", or any file with a mesh or one of the following
    {"points": [x, y, z, ..], "attributes": {"NAME": {"type": "INT", "domain": "point", "data": [..]}}}
    {"curves": [x, y, z, ..], "offsets": [0, 4, ..], "attributes": {}}
    {"layers": [{"name": "a", "strokes": [x, y, z, ..], "offsets": [0, 4, ..], "attributes": {}}, ..], "attributes": {}}
    {"instances": [geometry, ..], "handles": [0, 1, ..], "matrices": [[16 numbers, row by row], ..]}

"scene" is what is there before the nodes: {"objects": {"a": {"geometry": .., "props": {"location": [1, 2, 3]}},
"eye": {"camera": {"lens": 35}},
"rig": {"bones": [{"name": "b", "head": [0, 0, 0], "tail": [0, 0, 1], "roll": 0, "parent": "a", "connected": true, "props": {}, "pose": {"location": [1, 0, 0]}}]}},
"skin": {"geometry": .., "data": {..}, "modifiers": [{"type": "CAST", "props": {"factor": 1}}]}}, "collections": {"c": {"objects": ["a"], "children": [], "props": {}}},
"images": {"i": {"file": "./a.png"}, "g": {"props": {"generated_type": "UV_GRID"}}}, "sounds": {"s": {"file": "./a.wav"}}, "props": {"render.resolution_x": 640}}. A collection comes after those inside it.

`tool`: the group runs as a node tool instead, see there.

"errors": true says that a node reports an error, which otherwise stops the case; its outputs are compared as ever.

"inputs" and "props" are those of the group. What the group has no input for says which modes of the
nodes inside it the case goes through, for the score.

A property that is a collection of items takes a list of {"name", "socket_type"}; "paired_output" names
the node that ends a zone.
"""
import json
import os
import sys
import tempfile
import wave

import bpy

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../tools/parity/oracle"))
import drivers
import items


def add_items(collection, wanted):
    collection.clear()
    for w in wanted:
        kind = w.get("socket_type") or w.get("data_type")
        if kind:
            made = collection.new(kind, w["name"])
        elif "name" in w:
            made = collection.new(w["name"])
        else:
            made = collection.new()
        for k, v in w.items():
            if k not in {"name", "socket_type", "data_type", "identifier"}:
                setattr(made, k, v)


def data_block(kind, name):
    """The data-block of this kind and name, which is made when it is not there."""
    at = {"OBJECT": bpy.data.objects, "COLLECTION": bpy.data.collections, "MATERIAL": bpy.data.materials,
          "IMAGE": bpy.data.images, "FONT": bpy.data.fonts, "SOUND": bpy.data.sounds}[kind]
    if name in at:
        return at[name]
    if kind == "OBJECT":
        return at.new(name, None)
    if kind == "IMAGE":
        return at.new(name, 4, 4)
    if kind == "FONT" and name.startswith("/"):
        path = os.path.join(tempfile.mkdtemp(), "font")
        with open(name) as f, open(path, "wb") as g:
            g.write(bytes(json.load(f)["font"]))
        made = at.load(path)
        made.name = name
        return made
    if kind in {"FONT", "SOUND"}:  # Both come from files, and Blender ships some of each.
        folder = os.path.join(bpy.utils.system_resource("DATAFILES"), "fonts") if kind == "FONT" else tempfile.mkdtemp()
        if kind == "FONT":
            made = at.load(os.path.join(folder, sorted(f for f in os.listdir(folder) if f.startswith("Inter") or f.startswith("Noto"))[len(at)]))
        else:
            path = os.path.join(folder, "silence.wav")
            with wave.open(path, "wb") as f:
                f.setnchannels(1), f.setsampwidth(2), f.setframerate(8000), f.writeframes(bytes(160))
            made = at.load(path)
        made.name = name
        return made
    return at.new(name)


def pose_armature(ob, bones):
    """Gives an armature its bones, each after its parent, and poses them."""
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for w in bones:
        made = ob.data.edit_bones.new(w["name"])
        made.head, made.tail, made.roll = w["head"], w["tail"], w.get("roll", 0)
        if "parent" in w:
            made.parent = ob.data.edit_bones[w["parent"]]
            made.use_connect = w.get("connected", False)
    bpy.ops.object.mode_set(mode="OBJECT")
    for w in bones:
        items.set_props(ob.data.bones[w["name"]], w.get("props"))
        items.set_props(ob.pose.bones[w["name"]], w.get("pose"))


def make_scene(case):
    """The objects, collections and render settings of a case, before its nodes name them."""
    scene = bpy.context.scene
    spec = case.get("scene") or {}

    def put(owner, props):
        for path, value in props.items():
            *way, last = path.split(".")
            at = owner
            for step in way:
                at = getattr(at, step)
            if isinstance(value, dict):
                value = data_block(value["data"], value["name"])
            setattr(at, last, value)

    for name, w in (spec.get("images") or {}).items():
        made = bpy.data.images.load(w["file"]) if "file" in w else bpy.data.images.new(name, 4, 4, alpha=True)
        made.name = name
        put(made, w.get("props") or {})
    for name, w in (spec.get("sounds") or {}).items():
        made = bpy.data.sounds.load(w["file"])
        made.name = name
        put(made, w.get("props") or {})
    for name, w in (spec.get("objects") or {}).items():
        if "camera" in w:
            data = bpy.data.cameras.new(name)
        elif "bones" in w:
            data = bpy.data.armatures.new(name)
        else:
            data = make_data(described(w["geometry"]))
        drivers.add_object(name, data)
    for name, w in (spec.get("objects") or {}).items():
        put(bpy.data.objects[name], w.get("props") or {})
        put(bpy.data.objects[name].data, w.get("camera") or w.get("data") or {})
        for m in w.get("modifiers") or ():
            items.set_props(bpy.data.objects[name].modifiers.new(m["type"], m["type"]), m.get("props"))
        if "bones" in w:
            pose_armature(bpy.data.objects[name], w["bones"])
    for name, w in (spec.get("collections") or {}).items():
        made = bpy.data.collections.new(name)
        put(made, w.get("props") or {})
        for child in w.get("children", ()):
            made.children.link(bpy.data.collections[child])
        for ob in w.get("objects", ()):
            made.objects.link(bpy.data.objects[ob])
    put(scene, spec.get("props") or {})


def make_group(case):
    group = bpy.data.node_groups.new("group", "GeometryNodeTree")
    sides = case.get("interface") or {}
    for side, in_out in (("in", "INPUT"), ("out", "OUTPUT")):
        for name, kind, *domain in sides.get(side, ()):  # The domain is where the modifier stores an output.
            made = group.interface.new_socket(name, in_out=in_out, socket_type=kind)
            if domain:
                made.attribute_domain = domain[0]
    nodes = {"Group Input": group.nodes.new("NodeGroupInput"), "Group Output": group.nodes.new("NodeGroupOutput")}
    pairs, menus = [], []
    for spec in case["nodes"]:
        node = group.nodes.new(spec["type"])
        node.name = spec["name"]
        nodes[spec["name"]] = node
        node.mute = "mute" in spec
        for k, v in (spec.get("props") or {}).items():
            if k == "paired_output":
                pairs.append((node, v))
            elif node.bl_idname == "FunctionNodeInputMenu":
                menus.append((node, "value", v))
            elif isinstance(v, dict) and "data" in v:
                setattr(node, k, data_block(v["data"], v["name"]))
            elif node.bl_rna.properties[k].type == "COLLECTION":
                add_items(getattr(node, k), v)
            elif isinstance(v, dict) and "data" in v:
                setattr(node, k, data_block(v["data"], v["name"]))
            else:
                items.set_props(node, {k: v})
    for node, other in pairs:
        node.pair_with_output(nodes[other])
    for spec in case["nodes"]:
        for name, value in (spec.get("inputs") or {}).items():
            if isinstance(value, dict):
                value = data_block(value["data"], value["name"])
            s = drivers.find_socket(nodes[spec["name"]].inputs, name)
            if s.bl_idname == "NodeSocketMenu":
                menus.append((s, "default_value", value))
            else:
                s.default_value = value
    for a, out, b, into in case["links"]:
        group.links.new(drivers.find_socket(nodes[a].outputs, out), drivers.find_socket(nodes[b].inputs, into))
    if menus:  # What a menu can be is only known once it is linked to the node that has the items.
        group.interface_update(bpy.context)
        for owner, name, value in menus:
            setattr(owner, name, value)
    return group


def add_attributes(owner, spec):
    for name, a in (spec.get("attributes") or {}).items():
        if name in owner.attributes:  # A new mesh has everything selected.
            owner.attributes.remove(owner.attributes[name])
        items.add_attribute(owner, name, a)


def fill_strokes(owner, spec, key, add):
    offsets = spec["offsets"]
    add([b - a for a, b in zip(offsets, offsets[1:])])
    at = owner.attributes.get("position") or owner.attributes.new("position", "FLOAT_VECTOR", "POINT")
    at.data.foreach_set("vector", spec[key])
    kinds = (spec.get("attributes") or {}).get("curve_type")
    if kinds and hasattr(owner, "set_types"):  # Blender counts the curves of every type, and crashes when only the attribute says so.
        for i, kind in enumerate(kinds["data"]):
            owner.set_types(type=("CATMULL_ROM", "POLY", "BEZIER", "NURBS")[kind], indices=[i])
        spec = {**spec, "attributes": {k: v for k, v in spec["attributes"].items() if k != "curve_type"}}
    add_attributes(owner, spec)


def make_data(spec):
    """The data of an object that holds one kind of geometry."""
    if "mesh" in spec:
        data = items.make_mesh(spec["mesh"])
        add_attributes(data, spec)
    elif "points" in spec:
        data = bpy.data.pointclouds.new("points")
        data.resize(len(spec["points"]) // 3)
        data.attributes["position"].data.foreach_set("vector", spec["points"])
        add_attributes(data, spec)
    elif "curves" in spec:
        data = bpy.data.hair_curves.new("curves")
        fill_strokes(data, spec, "curves", data.add_curves)
    else:
        data = bpy.data.grease_pencils.new("pencil")
        for layer in spec["layers"]:
            drawing = data.layers.new(layer["name"]).frames.new(1).drawing
            fill_strokes(drawing, layer, "strokes", drawing.add_strokes)
        add_attributes(data, spec)
    for name in spec.get("materials", ()):
        data.materials.append(data_block("MATERIAL", name))
    return data


def described(spec):
    """What a file holds, which is a mesh or anything else described here."""
    if not isinstance(spec, str):
        return spec
    inner = items.read(spec)
    return {"mesh": spec} if "positions" in inner else inner


def geometry_socket(tree, spec, name="input"):
    """The output of nodes that make this geometry. Parts are named "input 0", "input 1" and so on."""
    spec = described(spec)
    if "join" in spec or "instances" in spec:
        join = tree.nodes.new("GeometryNodeJoinGeometry")
        parts = list(enumerate(spec.get("join") or spec["instances"]))
        for k, part in reversed(parts):  # The newest link comes first.
            out = geometry_socket(tree, part, "%s %d" % (name, k))
            if "instances" in spec:
                one = tree.nodes.new("GeometryNodeGeometryToInstance")
                tree.links.new(out, one.inputs[0])
                out = one.outputs[0]
            tree.links.new(out, join.inputs[0])
        if "join" in spec:
            return join.outputs[0]
        flat = [m[r * 4 + c] for m in spec["matrices"] for c in range(4) for r in range(4)]
        places = {"points": [0] * 3 * len(spec["handles"]), "attributes": {
            "which": {"type": "INT", "domain": "point", "data": spec["handles"]},
            "where": {"type": "FLOAT4X4", "domain": "point", "data": flat}}}
        put = tree.nodes.new("GeometryNodeInstanceOnPoints")
        tree.links.new(geometry_socket(tree, places), put.inputs["Points"])
        tree.links.new(join.outputs[0], put.inputs["Instance"])
        put.inputs["Pick Instance"].default_value = True
        place = tree.nodes.new("GeometryNodeSetInstanceTransform")
        for field, kind, socket in (("which", "INT", put.inputs["Instance Index"]), ("where", "FLOAT4X4", place.inputs["Transform"])):
            read = tree.nodes.new("GeometryNodeInputNamedAttribute")
            read.data_type = kind
            read.inputs["Name"].default_value = field
            tree.links.new(next(o for o in read.outputs if o.enabled), socket)
        tree.links.new(put.outputs[0], place.inputs[0])
        out = place.outputs[0]
        for used in ("which", "where"):
            forget = tree.nodes.new("GeometryNodeRemoveAttribute")
            forget.inputs["Name"].default_value = used
            tree.links.new(out, forget.inputs[0])
            out = forget.outputs[0]
        return out
    info = tree.nodes.new("GeometryNodeObjectInfo")
    info.inputs["Object"].default_value = drivers.add_object("input", make_data(spec))
    call = tree.nodes.new("GeometryNodeSetGeometryName")
    call.inputs["Name"].default_value = name
    tree.links.new(info.outputs["Geometry"], call.inputs[0])
    return call.outputs[0]


fill_plain_inputs = drivers.fill_inputs


def fill_inputs(tree, node, inputs, given):
    rest = {}
    for name, value in (inputs or {}).items():
        s = drivers.find_socket(node.inputs, name)
        if s is not None and s.bl_idname == "NodeSocketGeometry" and (isinstance(value, str) or isinstance(value, dict) and "node" not in value):
            tree.links.new(geometry_socket(tree, value), s)
        else:
            rest[name] = value
    fill_plain_inputs(tree, node, rest, given)


def tree(case, w):
    make_scene(case)
    group = make_group(case)
    old = items.set_props

    def set_props(owner, props, objects=None):
        if props == {"node_tree": "@"}:
            owner.node_tree = group
        else:
            old(owner, props, objects)

    items.set_props = set_props
    drivers.fill_inputs = fill_inputs
    try:
        # The other inputs only say which modes of the nodes inside the case goes through.
        have = {name for name, *_ in (case.get("interface") or {}).get("in", ())}
        case = {**case, "inputs": {k: v for k, v in (case.get("inputs") or {}).items() if k in have}}
        return drivers.geometry_node({**case, "feature": "node.GeometryNodeGroup", "props": {"node_tree": "@"}}, w)
    finally:
        items.set_props = old
        drivers.fill_inputs = fill_plain_inputs


def node(case, w):
    """The driver `node`, with the geometries described above."""
    drivers.fill_inputs = fill_inputs
    bpy.context.scene.frame_set(case.get("frame", 1))
    plain = items.set_props

    def set_props(owner, props, objects=None):
        for k, v in (props or {}).items():
            if owner.bl_rna.properties[k].type == "COLLECTION":
                add_items(getattr(owner, k), v)
            else:
                plain(owner, {k: v}, objects)

    items.set_props = set_props
    try:
        return drivers.node(case, w)
    finally:
        drivers.fill_inputs = fill_plain_inputs
        items.set_props = plain


def modifier(case, w):
    """The Geometry Nodes modifier with the group of the case on an object.

    "geometry" is what the object holds. "values" sets inputs of the group by name, {"attribute": "a"}
    for an attribute, and "store" gives the attributes that outputs become their names. "on" is an object of
    the "scene" to use in place of a new one.
    """
    make_scene(case)
    group = make_group(case)
    if "on" in case:
        ob = bpy.data.objects[case["on"]]
    else:
        ob = drivers.add_object("subject", make_data(described(case["geometry"])))
    m = ob.modifiers.new("m", "NODES")
    m.node_group = group
    items.set_props(m, case.get("props"))
    ids = {(s.in_out, s.name): s.identifier for s in group.interface.items_tree}
    for name, value in (case.get("values") or {}).items():
        s = getattr(m.properties.inputs, ids["INPUT", name])
        if isinstance(value, dict):
            s.type = "ATTRIBUTE"
            s.attribute_name = value["attribute"]
        else:
            s.value = value
    for name, attribute in (case.get("store") or {}).items():
        getattr(m.properties.outputs, ids["OUTPUT", name]).attribute_name = attribute
    out = items.geometry(drivers.evaluated(ob), w)
    changed = "mesh" not in out or ob.type != "MESH" or not drivers.same(ob.data, drivers.evaluated(ob).data)
    return {"out": out, "changed": changed}


def tool(case, w):
    """The group of the case as a node tool, run on an object that holds "geometry".

    "tool" has the "mode" and what the operator is told about the viewport, such as "cursor_position";
    "active" the active "VERT", "EDGE" and "FACE" by index; "object" properties of the object.
    """
    make_scene(case)
    group = make_group(case)
    group.is_tool, group.is_modifier = True, False
    for p in group.bl_rna.properties:
        if p.identifier.startswith(("is_type_", "is_mode_")):
            setattr(group, p.identifier, True)
    # A name of its own, because Blender keeps an operator that seems the same with the group it had.
    name = "checked_tool_%d" % group.session_uid
    group.node_tool_idname = "geometry." + name
    ob = drivers.add_object("subject", make_data(described(case["geometry"])))
    for k, v in (case.get("object") or {}).items():
        setattr(ob, k, v)
    bpy.context.view_layer.objects.active = ob
    bpy.context.view_layer.update()
    for other in bpy.context.view_layer.objects:
        other.select_set(other == ob)
    given = dict(case.get("tool") or {})
    mode = given.pop("mode", "OBJECT")
    if mode == "SCULPT":  # Its result goes through the undo of sculpting, which crashes without a step before it.
        bpy.context.preferences.edit.use_global_undo = True
        bpy.ops.ed.undo_push()
    if mode != "OBJECT":
        bpy.ops.object.mode_set(mode=mode)
    active = case.get("active") or {}
    if active:
        import bmesh
        bm = bmesh.from_edit_mesh(ob.data)
        for kind, all_of in (("FACE", bm.faces), ("EDGE", bm.edges), ("VERT", bm.verts)):
            if kind in active:
                all_of.ensure_lookup_table()
                all_of[active[kind]].select_set(True)
                bm.select_history.add(all_of[active[kind]])
                if kind == "FACE":
                    bm.faces.active = all_of[active[kind]]
    bpy.context.window_manager.register_node_group_operators()
    window = bpy.context.window_manager.windows[0]
    area = next(a for a in window.screen.areas if a.type == "VIEW_3D")
    # Outside object mode, the objects to change come from a viewport.
    with bpy.context.temp_override(window=window, area=area, region=next(r for r in area.regions if r.type == "WINDOW")):
        done = getattr(bpy.ops.geometry, name)(**given)
    if done != {"FINISHED"}:
        raise RuntimeError("the tool did not finish")
    if mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.preferences.edit.use_global_undo = False
    out = items.geometry(drivers.evaluated(ob), w)
    return {"out": out, "changed": True}


def told(value):
    """A setting as text, numbers to six digits."""
    if isinstance(value, (bool, int, str)):
        return str(value)
    if isinstance(value, float):
        return "%.6g" % value
    return " ".join("%.6g" % x for x in value) if hasattr(value, "__len__") else str(value)


def trees_as_text():
    """Every node group: its nodes, their settings that matter here, and its links."""
    out = []
    for t in sorted(bpy.data.node_groups, key=lambda t: t.name):
        out.append("group " + t.name)
        for n in sorted(t.nodes, key=lambda n: n.name):
            inside = getattr(n, "node_tree", None)
            out.append("node %s %s %s" % (n.name, n.bl_idname, inside.name if inside else ""))
        out += sorted("link %s:%s %s:%s" % (k.from_node.name, k.from_socket.name, k.to_node.name, k.to_socket.name) for k in t.links)
    return out


def operator(case, w):
    """An operator on the objects of "scene", or those objects as they are when the feature is not an operator.

    "active" and "selected" name objects, "mode" is that of the selected ones. "modifiers" gives objects Geometry
    Nodes modifiers with the group of the case: {"a": [{"name": "m", "values": {}}]}, "values" as in `modifier`.
    "props" may have {"input": "NAME"}, the identifier of an input of the group. "attributes" says which attributes
    count.
    """
    make_scene(case)
    group = make_group(case) if "nodes" in case else None
    ids = {(s.in_out, s.name): s.identifier for s in group.interface.items_tree} if group else {}
    layer = bpy.context.view_layer
    for ob in bpy.data.objects:
        if ob.data:
            ob.data.name = ob.name
    for name, stack in (case.get("modifiers") or {}).items():
        for spec in stack:
            m = bpy.data.objects[name].modifiers.new(spec["name"], "NODES")
            m.node_group = group
            for key, value in (spec.get("values") or {}).items():
                s = getattr(m.properties.inputs, ids["INPUT", key])
                if isinstance(value, dict):
                    s.type, s.attribute_name = "ATTRIBUTE", value["attribute"]
                else:
                    s.value = value
    for name, attribute in (case.get("active_attribute") or {}).items():
        at = bpy.data.objects[name].data.attributes
        at.active = at[attribute]
    layer.update()
    if case.get("active"):
        layer.objects.active = bpy.data.objects[case["active"]]
    for ob in layer.objects:
        ob.select_set(ob.name in case.get("selected", [case.get("active")]))
    props = {k: ids["INPUT", v["input"]] if isinstance(v, dict) else v for k, v in (case.get("props") or {}).items()}
    runs = case["feature"].startswith("op.")
    module, name = case["feature"].split(".")[1:] if runs else ("", "")
    with drivers.window_override():
        if case.get("mode"):
            bpy.ops.object.mode_set(mode=case["mode"])
        done = getattr(getattr(bpy.ops, module), name)("EXEC_DEFAULT", **props) if runs else {"FINISHED"}
        if done != {"FINISHED"}:
            raise RuntimeError("the operator answered %s" % sorted(done))
    layer.update()
    out, only = {}, case.get("attributes")
    for ob in sorted(bpy.context.scene.objects, key=lambda o: o.name):
        out["matrix " + ob.name] = items.transforms([ob.matrix_world], w)
        lines = [ob.data.name if ob.data else "", ob.mode, "selected" if ob.select_get() else "", "active" if ob == layer.objects.active else ""]
        for m in ob.modifiers:
            lines.append("modifier %s %s" % (m.name, m.node_group.name if m.node_group else ""))
            for s in m.node_group.interface.items_tree if m.node_group else ():
                p = getattr(m.properties.inputs, s.identifier, None) if s.in_out == "INPUT" else None
                if p is not None and hasattr(p, "value"):
                    by_name = getattr(p, "type", "VALUE") == "ATTRIBUTE"
                    lines.append("%s %s" % (s.name, "attribute " + p.attribute_name if by_name else told(p.value)))
        out["object " + ob.name] = items.text(lines)
        if ob.type == "POINTCLOUD":
            out["data " + ob.name] = items.points(ob.data, w, only)
        if len(ob.modifiers):
            for key, item in items.geometry(drivers.evaluated(ob), w, only).items():
                out["%s %s" % (ob.name, key)] = item
    if group:
        out["trees"] = items.text(trees_as_text())
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    return {"out": out, "changed": True}


def baked(case, w):
    """An object with the group of the case, whose Bake nodes and simulations are baked.

    "geometry" and "values" are as for `modifier`, "frames" is the range of the scene, "modifier" has settings of the
    modifier and "bakes" those of bakes by the name of their node. "before" and "after" are steps around the operator:
    ["frame", 5], ["value", "NAME", 2] or ["object.operator", {"node": "NAME"}]. The operator itself gets "props" and
    "node". "read" says at which frames the object is compared. Paths that start with @/ are in a folder of the case,
    and "saved" says that the file is saved there first. "bake_files" are the files of a bake; "files:" is their folder.
    """
    make_scene(case)
    folder = tempfile.mkdtemp()
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = case.get("frames", [1, 5])
    if case.get("saved"):
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, "scene.blend"))
    given = os.path.dirname(os.path.dirname(case["bake_files"][0])) if case.get("bake_files") else ""

    def real(v):
        return v.replace("@", folder, 1) if isinstance(v, str) and v.startswith("@/") else given if v == "files:" else v

    group = make_group(case)
    ob = drivers.add_object("subject", make_data(described(case["geometry"])))
    m = ob.modifiers.new("m", "NODES")
    m.node_group = group
    ids = {s.name: s.identifier for s in group.interface.items_tree if s.in_out == "INPUT"}
    for k, v in (case.get("modifier") or {}).items():
        setattr(m, k, real(v))
    bpy.context.view_layer.objects.active = ob
    bpy.context.view_layer.update()
    ob.select_set(True)
    for name, props in (case.get("bakes") or {}).items():
        b = next(b for b in m.bakes if b.node.name == name)
        for k, v in props.items():
            setattr(b, k, real(v))

    def go(step):
        if step[0] == "frame":
            scene.frame_set(int(step[1]), subframe=step[1] % 1)
        elif step[0] == "value":
            getattr(m.properties.inputs, ids[step[1]]).value = step[2]
            ob.update_tag()
            bpy.context.view_layer.update()
        else:
            props = dict(step[1])
            node = props.pop("node", None)
            if node:
                props.update(session_uid=ob.session_uid, modifier_name="m", bake_id=next(b.bake_id for b in m.bakes if b.node.name == node))
            module, name = step[0].split(".")
            done = getattr(getattr(bpy.ops, module), name)("EXEC_DEFAULT", **props)
            if done != {"FINISHED"}:
                raise RuntimeError("%s answered %s" % (step[0], sorted(done)))

    scene.frame_set(1)
    for k, v in (case.get("values") or {}).items():
        go(["value", k, v])
    for step in case.get("before", ()):
        go(step)
    go([case.get("call", case["feature"][3:]), dict(case.get("props") or {}, **({"node": case["node"]} if "node" in case else {}))])
    for step in case.get("after", ()):
        go(step)
    out = {"now": items.text([str(scene.frame_current)])}
    lines = ["%s" % m.bake_directory.replace(folder, "@")]
    for b in sorted(m.bakes, key=lambda b: b.node.name):
        lines.append("%s %s %s %s" % (b.node.name, b.bake_target, b.use_custom_path, b.directory.replace(folder, "@") if b.use_custom_path else ""))
    for b in m.bakes:  # Blender takes these numbers at random.
        lines = [line.replace(str(b.bake_id), "ID") for line in lines]
    out["bakes"] = items.text(lines)
    for frame in case["read"]:
        go(["frame", frame])
        for key, item in items.geometry(drivers.evaluated(ob), w).items():
            out["%s: %s" % (frame, key)] = item
    if case.get("saved"):
        drivers.start()
    return {"out": out, "changed": True}
