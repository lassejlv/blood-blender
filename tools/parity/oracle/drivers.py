# SPDX-License-Identifier: GPL-3.0-or-later
"""How the real Blender runs one case of each kind of check.

A driver takes the case and a Writer and returns {"name": item}, or {"out": .., "changed": ..}
where "changed" says whether the feature did anything to its input. ../README.md lists what each
driver reads from a case.
"""
import math
import os
import warnings

import addon_utils
import bpy
import numpy
from mathutils import Matrix

import items


TOOL_SETTINGS = []  # (path of the owner, property, value), as Blender starts.
PAINTS = {"sculpt": "SCULPT", "vertex_paint": "VERTEX_PAINT", "weight_paint": "WEIGHT_PAINT", "image_paint": "TEXTURE_PAINT"}
# Blender 5.3.1 starts with the name of a weight brush that its library does not have, and then takes this one.
WEIGHT = "brushes/essentials_brushes-mesh_weight.blend/Brush/"
FALLBACK = {WEIGHT + "Paint": WEIGHT + "Add Weight"}


def start():
    warnings.filterwarnings("ignore", "'UnifiedPaintSettings", DeprecationWarning)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.edit.use_global_undo = False
    TOOL_SETTINGS[:] = tool_settings(bpy.context.scene.tool_settings, "tool_settings")


def curve_points(owner):
    """The points of a curve mapping or profile, or None for anything else."""
    if isinstance(owner, bpy.types.CurveMapping):
        return [[(tuple(p.location), p.handle_type) for p in c.points] for c in owner.curves]
    if isinstance(owner, bpy.types.CurveProfile):
        return [[(tuple(p.location), p.handle_type_1, p.handle_type_2) for p in owner.points]]
    return None


def tool_settings(owner, path):
    """Everything below owner that can be set, with what it is now."""
    out = []
    if (points := curve_points(owner)) is not None:
        out.append((path, "points", points))
    for p in owner.bl_rna.properties:
        name = p.identifier
        value = None if name == "rna_type" else getattr(owner, name)
        if p.type == "POINTER" and value is not None and not isinstance(value, bpy.types.ID):
            out += tool_settings(value, path + "." + name)
        elif p.type not in {"POINTER", "COLLECTION"} or (p.type == "POINTER" and not p.is_readonly):
            if name != "rna_type" and (not p.is_readonly or name == "relative_asset_identifier"):
                out.append((path, name, tuple(value) if getattr(p, "is_array", False) else value))
    return out


def set_curve_points(owner, wanted):
    profile = isinstance(owner, bpy.types.CurveProfile)
    for points, want in zip([owner.points] if profile else [c.points for c in owner.curves], wanted):
        while len(points) > max(2, len(want)):
            points.remove(points[1])
        while len(points) < len(want):
            points.add(0.5, 0.5) if profile else points.new(0.5, 0.5)
        for p, (at, *handles) in zip(points, want):
            p.location = at
            for name, handle in zip(("handle_type_1", "handle_type_2") if profile else ("handle_type",), handles):
                setattr(p, name, handle)
    owner.update()


def in_paint_mode(paint, asset=None):
    """Enters a paint mode with an object made for it. That makes the settings a new scene does not have yet,
    and only there can the brush that the mode starts with be changed."""
    ob = add_object("brush", items.make_mesh({"positions": [0, 0, 0, 1, 0, 0, 0, 1, 0], "face_offsets": [0, 3], "corner_verts": [0, 1, 2]}))
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode=PAINTS[paint])
    if asset:
        bpy.ops.brush.asset_activate(asset_library_type="ESSENTIALS", relative_asset_identifier=asset)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.data.batch_remove([ob, ob.data])


def resolve(scene, path):
    """What is at the path, or None: a scene has the settings of a mode only once it was used."""
    try:
        return scene.path_resolve(path)
    except ValueError:
        return None


def reset_tool_settings():
    """A case may leave a brush, a mask or a snapping mode behind, and the next one must not see it."""
    scene = bpy.context.scene
    owners, tagged = {}, {}
    for paint in {path.split(".")[1] for path, _, _ in TOOL_SETTINGS if "." in path} & PAINTS.keys():
        if getattr(scene.tool_settings, paint) is None:
            in_paint_mode(paint)
    for path, name, value in TOOL_SETTINGS:
        owner = owners.get(path) or owners.setdefault(path, resolve(scene, path))
        if name == "relative_asset_identifier":
            paint = path.split(".")[1]
            if paint in PAINTS and getattr(owner, name, None) not in (value, FALLBACK.get(value)):
                in_paint_mode(paint, FALLBACK.get(value, value))
        elif owner is None:
            continue
        elif name == "points":
            if curve_points(owner) != value:
                set_curve_points(owner, value)
        else:
            now = getattr(owner, name)
            if (tuple(now) if isinstance(value, tuple) else now) != value:
                setattr(owner, name, value)
                tagged[path] = owner
    for owner in tagged.values():
        if isinstance(owner, (bpy.types.CurveMapping, bpy.types.CurveProfile)):
            owner.update()
    # Entering a paint mode loads its brush from Blender's own library again.
    if len(bpy.data.brushes):
        bpy.data.batch_remove(list(bpy.data.brushes))


def clean():
    """An empty file, without the cost of loading one."""
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for name in ("objects", "meshes", "curves", "hair_curves", "pointclouds", "armatures", "materials", "node_groups",
                 "images", "textures", "actions", "lights", "cameras", "worlds", "lattices", "volumes", "collections",
                 "grease_pencils", "metaballs", "movieclips", "masks", "sounds", "palettes", "paint_curves"):
        data = getattr(bpy.data, name)
        if len(data):
            bpy.data.batch_remove(list(data))
    scene = bpy.context.scene
    scene.frame_set(1)
    scene.cursor.matrix = Matrix()
    reset_tool_settings()


def add_object(name, data):
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def matrix(rows):
    return Matrix([rows[i: i + 4] for i in range(0, 16, 4)])


def add_objects(case):
    """The other objects of a case: {"name": {"mesh": .., "matrix": [16], "props": {}}}"""
    out = {}
    for name, spec in (case.get("objects") or {}).items():
        data = items.make_mesh(spec["mesh"], name) if "mesh" in spec else None
        if "curve" in spec:
            data = make_curve(spec["curve"])
        out[name] = add_object(name, data)
        if "matrix" in spec:
            out[name].matrix_world = matrix(spec["matrix"])
        items.set_props(out[name], spec.get("props"), out)
    return out


def evaluated(ob):
    return ob.evaluated_get(bpy.context.evaluated_depsgraph_get())


def same(a, b):
    """Two meshes with the same shape: then the feature under test did nothing."""
    if (len(a.vertices), len(a.edges), len(a.polygons)) != (len(b.vertices), len(b.edges), len(b.polygons)):
        return False
    x, y = numpy.empty(len(a.vertices) * 3, numpy.float32), numpy.empty(len(a.vertices) * 3, numpy.float32)
    a.vertices.foreach_get("co", x)
    b.vertices.foreach_get("co", y)
    return bool((x == y).all()) and [t.name for t in a.attributes] == [t.name for t in b.attributes]


# --- modifiers --------------------------------------------------------------------------------


def modifier(case, w):
    kind = case["feature"].split(".", 1)[1]
    if kind in {"VOLUME_TO_MESH", "VOLUME_DISPLACE"}:  # These start from a mesh made into a volume.
        ob = add_object("subject", bpy.data.volumes.new("volume"))
        source = add_object("source", items.make_mesh(case["mesh"]))
        fill = ob.modifiers.new("fill", "MESH_TO_VOLUME")
        items.set_props(fill, {"object": source, **case.get("fill", {})})
        if kind == "VOLUME_TO_MESH":
            filled, ob = ob, add_object("mesh", bpy.data.meshes.new("mesh"))
    else:
        ob = add_object("subject", items.make_mesh(case["mesh"]))
    others = add_objects(case)
    if kind == "MESH_TO_VOLUME":
        others["mesh"] = ob
        ob = add_object("volume", bpy.data.volumes.new("volume"))
    for g, members in (case.get("groups") or {}).items():
        group = ob.vertex_groups.new(name=g)
        for i, weight in enumerate(members):
            if weight:
                group.add([i], weight, "REPLACE")
    m = ob.modifiers.new("m", kind)
    if kind == "MESH_TO_VOLUME":
        m.object = others["mesh"]
    if kind == "VOLUME_TO_MESH":
        m.object = filled
    items.set_props(m, case.get("props"), others)
    if "frame" in case:
        bpy.context.scene.frame_set(case["frame"])
    out = items.geometry(evaluated(ob), w, case.get("attributes"))
    changed = ob.type != "MESH" or "mesh" not in out or not same(ob.data, evaluated(ob).data)
    return {"out": out, "changed": changed}


# --- operators --------------------------------------------------------------------------------


def window_override(editor="VIEW_3D"):
    window = bpy.context.window_manager.windows[0]
    area = max(window.screen.areas, key=lambda a: a.width * a.height)
    if area.ui_type != editor:
        area.ui_type = editor
    region = next(r for r in area.regions if r.type == "WINDOW")
    return bpy.context.temp_override(window=window, area=area, region=region)


SELECT = (("verts", "vertices"), ("edges", "edges"), ("faces", "polygons"))


def operator(case, w):
    module, name = case["feature"].split(".")[1:]
    if "addon" in case:
        addon_utils.enable(case["addon"], default_set=True)
    ob = None
    others = add_objects(case)
    if "mesh" in case:
        ob = add_object("subject", items.make_mesh(case["mesh"]))
    elif "curve" in case:
        ob = add_object("subject", make_curve(case["curve"]))
    if ob is None and case.get("active"):
        ob = others[case["active"]]
    if ob:
        if "matrix" in case:
            ob.matrix_world = matrix(case["matrix"])
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
    for n in case.get("selected", ()):
        others[n].select_set(True)
    before = ob.data.copy() if ob and ob.type == "MESH" else None
    places = {n: o.matrix_world.copy() for n, o in others.items()}
    select = case.get("select")
    if select is not None and ob:
        for key, attr in SELECT:
            data = getattr(ob.data, attr)
            data.foreach_set("select", numpy.zeros(len(data), bool))
        for key, attr in SELECT:
            for i in select.get(key, ()):
                getattr(ob.data, attr)[i].select = True
    with window_override(case.get("editor", "VIEW_3D")):
        mode = case.get("mode", "OBJECT")
        if mode != "OBJECT":
            if mode == "EDIT" and select is not None:
                bpy.context.tool_settings.mesh_select_mode = [k in select for k, _ in SELECT] if any(
                    k in select for k, _ in SELECT) else [True, False, False]
            bpy.ops.object.mode_set(mode=mode)
        props = {k: set(v) if isinstance(v, list) and v and isinstance(v[0], str) else v
                 for k, v in (case.get("props") or {}).items()}
        result = getattr(getattr(bpy.ops, module), name)("EXEC_DEFAULT", **props)
        if bpy.context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
    if "FINISHED" not in result:
        raise RuntimeError("the operator answered %s" % sorted(result))
    bpy.context.view_layer.update()
    out = {}
    ob = ob or bpy.context.object
    read = case.get("read", ["mesh"])
    if "mesh" in read and ob and ob.type == "MESH":
        only = case.get("attributes")
        out["mesh"] = items.mesh(ob.data, w, only)
        if case.get("read_select"):
            for (key, attr), domain in zip(SELECT, ("point", "edge", "face")):
                a = numpy.empty(len(getattr(ob.data, attr)), bool)
                getattr(ob.data, attr).foreach_get("select", a)
                out["mesh"]["attributes"]["select_" + key] = {"domain": domain, "size": 1, "data": w.array(a, "u8")}
    if "objects" in read:
        for o in sorted(bpy.context.scene.objects, key=lambda o: o.name):
            out["matrix " + o.name] = items.transforms([o.matrix_world], w)
    changed = before is None or not same(before, ob.data) or bool(case.get("read_select"))
    if "objects" in read:
        changed = changed or any(others[n].matrix_world != m for n, m in places.items())
    return {"out": out, "changed": changed}


# --- constraints and animation ----------------------------------------------------------------


def constraint(case, w):
    """The world matrix of an object after its constraint, at each of the case's frames."""
    others = add_objects(case)
    ob = add_object("subject", None)
    ob.matrix_world = matrix(case["matrix"]) if "matrix" in case else Matrix()
    c = ob.constraints.new(case["feature"].split(".", 1)[1])
    items.set_props(c, case.get("props"), others)
    out = []
    for frame in case.get("frames", [1]):
        bpy.context.scene.frame_set(frame)
        out.append(evaluated(ob).matrix_world.copy())
    free = matrix(case["matrix"]) if "matrix" in case else Matrix()
    changed = any(abs(x - y) > 1e-6 for m in out for r, s in zip(m, free) for x, y in zip(r, s))
    return {"out": {"matrix": items.transforms(out, w)}, "changed": changed}


def fcurve(case, w):
    """An F-curve at many times: {"keys": [{"co": [f, v], "interpolation": ..}], "at": [..]}"""
    ob = add_object("subject", None)
    ob.animation_data_create()
    ob.animation_data.action = bpy.data.actions.new("a")
    curve = ob.animation_data.action.fcurve_ensure_for_datablock(ob, "location", index=0)
    curve.keyframe_points.add(len(case["keys"]))
    for p, k in zip(curve.keyframe_points, case["keys"]):
        p.co = k["co"]
        for n, v in k.items():
            if n != "co":
                setattr(p, n, v)
    curve.extrapolation = case.get("extrapolation", "CONSTANT")
    curve.update()
    plain = [curve.evaluate(t) for t in case["at"]]
    if case["feature"].startswith("fmodifier."):
        m = curve.modifiers.new(case["feature"].split(".", 1)[1])
        items.set_props(m, case.get("props"))
        curve.update()
    out = [curve.evaluate(t) for t in case["at"]]
    return {"out": {"values": items.values(out, w)}, "changed": out != plain or not case["feature"].startswith("fmodifier.")}


# --- curves -----------------------------------------------------------------------------------


def make_curve(spec):
    cu = bpy.data.curves.new("curve", "CURVE")
    cu.dimensions = "3D"
    items.set_props(cu, spec.get("props"))
    for s in spec["splines"]:
        sp = cu.splines.new(s.get("type", "BEZIER"))
        bezier = s.get("type", "BEZIER") == "BEZIER"
        pts = sp.bezier_points if bezier else sp.points
        pts.add(len(s["points"]) - 1)
        for p, q in zip(pts, s["points"]):
            for k in ("handle_left_type", "handle_right_type"):
                if k in q:
                    setattr(p, k, q[k])
            for k, v in q.items():
                if not k.endswith("_type"):
                    setattr(p, k, v)
        for k, v in s.items():
            if k not in {"type", "points"}:
                setattr(sp, k, v)
    return cu


def curve(case, w):
    """A curve object: its evaluated curve, and its surface when it has a bevel."""
    ob = add_object("subject", make_curve(case["curve"]))
    return items.geometry(evaluated(ob), w, case.get("attributes", []))


# --- nodes ------------------------------------------------------------------------------------

STORE = {  # Socket type: the type to store it as, and numbers per value.
    "NodeSocketFloat": ("FLOAT", 1), "NodeSocketInt": ("INT", 1), "NodeSocketBool": ("BOOLEAN", 1),
    "NodeSocketVector": ("FLOAT_VECTOR", 3), "NodeSocketColor": ("FLOAT_COLOR", 4),
    "NodeSocketRotation": ("QUATERNION", 4), "NodeSocketMatrix": ("FLOAT4X4", 16),
}
CHARS = "".join(chr(c) for c in range(32, 127))


def store_type(socket):
    return next((v for k, v in STORE.items() if socket.bl_idname.startswith(k)), None)


def make_node(tree, case):
    node = tree.nodes.new(case["feature"].split(".", 1)[1])
    items.set_props(node, case.get("props"))
    return node


def find_socket(sockets, name):
    """By identifier or by name. None when the node has it, but not in the mode it is in."""
    known = [s for s in sockets if s.identifier == name] or [s for s in sockets if s.name == name]
    found = [s for s in known if s.enabled]
    if known and not found:
        return None
    if not found:
        raise KeyError("no socket %r; there are %s" % (name, [s.identifier for s in sockets if s.enabled]))
    return found[0]


SOCKET_TYPE = {"NodeSocketFloat": "FLOAT", "NodeSocketInt": "INT", "NodeSocketBool": "BOOLEAN", "NodeSocketVector": "VECTOR",
               "NodeSocketColor": "RGBA", "NodeSocketRotation": "ROTATION", "NodeSocketMatrix": "MATRIX", "NodeSocketString": "STRING"}
GRID_TYPE = {"VECTOR": "VECTOR_FLOAT"}


def set_type(node, prop, socket):
    """Makes a helper node take what the socket gives. False when Blender has no way to read that."""
    kind = next((v for k, v in SOCKET_TYPE.items() if socket.bl_idname.startswith(k)), None)
    if kind is None:
        return False
    if node.bl_idname == "GeometryNodeStoreNamedGrid":
        kind = GRID_TYPE.get(kind, kind)
    setattr(node, prop, kind)
    return True


def is_samples(value, size):
    """Does the case give one value for each sample, or one value for all?"""
    return isinstance(value, list) and value and (isinstance(value[0], list) or size == 1)


def fill_inputs(tree, node, inputs, given):
    """Sets or links the inputs of a node. given collects those with a value for each sample."""
    links = tree.links
    for name, value in (inputs or {}).items():
        s = find_socket(node.inputs, name)
        if s is None:
            continue
        kind = store_type(s)
        if isinstance(value, dict) and "node" in value:  # Another node makes it: a grid, a list, a field.
            maker = tree.nodes.new(value["node"])
            items.set_props(maker, value.get("props"))
            fill_inputs(tree, maker, value.get("inputs"), given)
            ends = [o for o in maker.outputs if o.enabled]
            links.new(find_socket(ends, value["output"]) if "output" in value else ends[0], s)
            continue
        if s.bl_idname == "NodeSocketMatrix" and not isinstance(value[0], list):
            value = [value]
        if kind and is_samples(value, kind[1]):
            if kind[1] == 16:
                value = [[m[r * 4 + c] for c in range(4) for r in range(4)] for m in value]
            given[len(given)] = (s, kind, value)
        elif s.bl_idname == "NodeSocketGeometry":
            for v in value if isinstance(value, list) else [value]:
                info = tree.nodes.new("GeometryNodeObjectInfo")
                info.inputs["Object"].default_value = add_object("input", items.make_mesh(v))
                links.new(info.outputs["Geometry"], s)
        elif s.bl_idname == "NodeSocketRotation" and len(value) == 4:
            quat = tree.nodes.new("FunctionNodeQuaternionToRotation")
            for i, x in enumerate(value):
                quat.inputs[i].default_value = x
            links.new(quat.outputs[0], s)
        else:
            s.default_value = value


def geometry_node(case, w):
    """A node of a geometry tree, evaluated on one point for each sample.

    Inputs that are lists of values become point attributes, so one case can hold thousands of
    samples. Inputs named a mesh come in as geometry. Every output is read back: geometry as it
    is, values as an attribute of the points.
    """
    tree = bpy.data.node_groups.new("check", "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    links, node = tree.links, make_node(tree, case)
    given = {}
    fill_inputs(tree, node, case.get("inputs"), given)
    count = max([len(v[2]) for v in given.values()], default=1)
    outputs = [s for s in node.outputs if s.enabled and s.identifier != "__extend__"]
    if "outputs" in case:
        outputs = [s for s in (find_socket(node.outputs, n) for n in case["outputs"]) if s]
    shapes = [(s.identifier, s) for s in outputs if s.bl_idname == "NodeSocketGeometry"]
    fields, words, grids = [], [], []

    def sort_out(name, s):
        if store_type(s):
            fields.append((name, s))
        elif s.bl_idname == "NodeSocketString":
            words.append((name, s))

    for s in outputs:
        shape = s.inferred_structure_type
        if shape == "GRID":
            grids.append(s)
        elif shape == "LIST":  # Its length, and its first items one by one.
            length = tree.nodes.new("GeometryNodeListLength")
            if not set_type(length, "data_type", s):
                continue
            links.new(s, length.inputs[0])
            fields.append((s.identifier + " length", length.outputs[0]))
            for k in range(case.get("items", 8)):
                item = tree.nodes.new("GeometryNodeListGetItem")
                set_type(item, "socket_type", s)
                links.new(s, item.inputs["List"])
                item.inputs["Index"].default_value = k
                sort_out("%s %d" % (s.identifier, k), item.outputs[0])
        else:
            sort_out(s.identifier, s)
    # Text cannot be stored in an attribute, but the place of a letter in CHARS can. So with text to
    # read, every sample gets a point for each letter.
    letters = case.get("letters", 64) if words else 1
    me = bpy.data.meshes.new("samples")
    me.vertices.add(count * letters)
    ob = add_object("subject", me)
    me.attributes.new("letter", "INT", "POINT").data.foreach_set("value", numpy.tile(numpy.arange(letters), count))
    for i, (name, (s, (kind, size), value)) in enumerate(given.items()):
        a = me.attributes.new("in%d" % i, kind, "POINT")
        flat = numpy.asarray(value).ravel()
        flat = numpy.repeat(numpy.resize(flat, count * size).reshape(count, size), letters, axis=0).ravel()
        a.data.foreach_set(items.ATTRIBUTE[kind][0], flat.astype(bool) if kind == "BOOLEAN" else flat)
        read = tree.nodes.new("GeometryNodeInputNamedAttribute")
        read.data_type = kind
        read.inputs["Name"].default_value = "in%d" % i
        links.new(next(o for o in read.outputs if o.enabled), s)

    group_in, group_out = tree.nodes.new("NodeGroupInput"), tree.nodes.new("NodeGroupOutput")
    out = {}
    at = group_in.outputs[0]

    def keep(at, source, kind, name):
        put = tree.nodes.new("GeometryNodeStoreNamedAttribute")
        put.data_type = kind
        put.domain = "POINT"
        put.inputs["Name"].default_value = name
        links.new(at, put.inputs["Geometry"])
        links.new(source, next(i for i in put.inputs if i.name == "Value" and i.enabled))
        return put.outputs["Geometry"]

    for i, (_, s) in enumerate(fields):
        at = keep(at, s, store_type(s)[0], "out%d" % i)
    for i, (_, s) in enumerate(words):
        length = tree.nodes.new("FunctionNodeStringLength")
        links.new(s, length.inputs[0])
        at = keep(at, length.outputs[0], "INT", "length%d" % i)
        place = tree.nodes.new("GeometryNodeInputNamedAttribute")
        place.data_type = "INT"
        place.inputs["Name"].default_value = "letter"
        cut, find = tree.nodes.new("FunctionNodeSliceString"), tree.nodes.new("FunctionNodeFindInString")
        links.new(s, cut.inputs["String"])
        links.new(next(o for o in place.outputs if o.enabled), cut.inputs["Position"])
        cut.inputs["Length"].default_value = 1
        find.inputs["String"].default_value = CHARS
        links.new(cut.outputs[0], find.inputs["Search"])
        at = keep(at, find.outputs["First Found"], "INT", "text%d" % i)
    links.new(at, group_out.inputs[0])
    m = ob.modifiers.new("check", "NODES")
    m.node_group = tree
    result = evaluated(ob).data
    for i, (name, _) in enumerate(fields):
        a = result.attributes["out%d" % i]
        data, size, kind = items.attribute_array(a, len(a.data))
        out[name] = items.values(data.reshape(-1, letters, size)[:, 0], w, size, kind)
    for i, (name, _) in enumerate(words):
        lengths = [d.value for d in result.attributes["length%d" % i].data]
        places = [d.value for d in result.attributes["text%d" % i].data]
        rows = []
        for v in range(0, count * letters, letters):
            if lengths[v] > letters:
                raise ValueError("a text of %d letters: the case needs a larger \"letters\"" % lengths[v])
            rows.append("".join(CHARS[c] for c in places[v: v + lengths[v]]))
        out[name] = items.text(rows)
    for s in grids:
        put = tree.nodes.new("GeometryNodeStoreNamedGrid")
        set_type(put, "data_type", s)
        put.inputs["Name"].default_value = "out"
        links.new(s, put.inputs["Grid"])
        shapes.append((s.identifier, put.outputs[0]))
    for start, s in shapes:
        links.new(s, group_out.inputs[0])
        found = items.geometry(evaluated(ob), w, case.get("attributes"))
        for name, item in found.items():
            if start in {g.identifier for g in grids} and not name.startswith("grid "):
                continue
            out[start + " " + name] = item
    return out


def shader_node(case, w):
    """A node of a material, evaluated by Cycles: one face and one pixel for each sample."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    cy = scene.cycles
    cy.device, cy.samples, cy.use_denoising, cy.use_adaptive_sampling = "CPU", 1, False, False
    cy.pixel_filter_type, cy.sample_clamp_indirect = "BOX", 0
    cy.filter_width = 0.01
    material = bpy.data.materials.new("check")
    tree = material.node_tree
    tree.nodes.clear()
    node = make_node(tree, case)
    given, count = [], 1
    for name, value in (case.get("inputs") or {}).items():
        s = find_socket(node.inputs, name)
        if s is None:
            continue
        kind = store_type(s)
        if kind and is_samples(value, kind[1]):
            count = max(count, len(value))
            given.append((s, kind[1], value))
        else:
            s.default_value = value
    width = min(max(count, 4), 256)  # Blender renders no picture smaller than 4 by 4.
    height = max(4, (count + width - 1) // width)
    cells = width * height
    x, y = numpy.meshgrid(numpy.arange(width), numpy.arange(height))
    corners = numpy.stack([numpy.stack([x + i, y + j, numpy.zeros_like(x)], -1).reshape(-1, 3)
                           for i, j in ((0, 0), (1, 0), (1, 1), (0, 1))], 1).reshape(-1, 3)
    me = items.make_mesh({"positions": corners.ravel(), "face_offsets": numpy.arange(0, cells * 4 + 1, 4),
                          "corner_verts": numpy.arange(cells * 4)})
    ob = add_object("subject", me)
    me.materials.append(material)
    for i, (s, size, value) in enumerate(given):
        flat = numpy.zeros((cells, 3 if size > 1 else 1), numpy.float32)
        part = numpy.asarray(value, numpy.float32).reshape(len(value), -1)[:, :3]
        flat[:len(part)] = part
        a = me.attributes.new("in%d" % i, "FLOAT_VECTOR" if size > 1 else "FLOAT", "FACE")
        a.data.foreach_set("vector" if size > 1 else "value", flat.ravel())
        read = tree.nodes.new("ShaderNodeAttribute")
        read.attribute_name = "in%d" % i
        tree.links.new(read.outputs["Vector" if size > 1 else "Fac"], s)
    camera = bpy.data.cameras.new("c")
    camera.type, camera.ortho_scale = "ORTHO", max(width, height)
    scene.camera = add_object("c", camera)
    scene.camera.location = (width / 2, height / 2, 1)
    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = width, height, 100
    r.film_transparent = False
    if hasattr(r.image_settings, "media_type"):
        r.image_settings.media_type = "IMAGE"
    r.image_settings.file_format, r.image_settings.color_mode = "OPEN_EXR", "RGB"
    r.image_settings.color_depth, r.image_settings.exr_codec = "32", "ZIP"
    layer = scene.view_layers[0]
    for old in list(layer.aovs):
        layer.aovs.remove(old)
    out = {}
    for s in [s for s in node.outputs if s.enabled and (store_type(s) or s.bl_idname == "NodeSocketShader")
              and ("outputs" not in case or s.identifier in case["outputs"] or s.name in case["outputs"])]:
        end = tree.nodes.new("ShaderNodeOutputMaterial")
        size = 1 if store_type(s) and store_type(s)[1] == 1 else 3
        if s.bl_idname == "NodeSocketShader":
            tree.links.new(s, end.inputs["Surface"])
        else:
            # Light cannot be negative, so the value goes out in two renders of one sign each.
            glow = tree.nodes.new("ShaderNodeEmission")
            flip = tree.nodes.new("ShaderNodeVectorMath")
            flip.operation = "SCALE"
            tree.links.new(s, flip.inputs[0])
            tree.links.new(flip.outputs[0], glow.inputs["Color"])
            tree.links.new(glow.outputs[0], end.inputs["Surface"])
        parts = []
        for sign in (1.0,) if s.bl_idname == "NodeSocketShader" else (1.0, -1.0):
            if s.bl_idname != "NodeSocketShader":
                flip.inputs["Scale"].default_value = sign
            path = os.path.join(w.folder, "%s.exr" % w.case)
            r.filepath, r.use_file_extension = path, False
            bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(path)
            im.colorspace_settings.name = "Non-Color"
            a = numpy.empty(cells * im.channels, numpy.float32)
            im.pixels.foreach_get(a)
            parts.append(a.reshape(cells, im.channels)[:, :3].astype(numpy.float64))
            bpy.data.images.remove(im)
            os.remove(path)
        total = numpy.maximum(parts[0], 0) - (numpy.maximum(parts[1], 0) if len(parts) > 1 else 0)
        out[s.identifier] = items.values(total[:count, :size], w, size)
        tree.nodes.remove(end)
    return out


def image_spec(spec, w):
    """An input image: a file, or {"width", "height", "pixels": [r, g, b, a, ..]}."""
    folder = "."
    if isinstance(spec, str):
        if not spec.endswith(".json"):
            im = bpy.data.images.load(spec)
            im.colorspace_settings.name = "Non-Color"
            return im
        folder, spec = os.path.dirname(spec), items.read(spec)
    im = bpy.data.images.new("input", spec["width"], spec["height"], alpha=True, float_buffer=True)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(items.load_array(spec["pixels"], folder).astype(numpy.float32))
    im.update()
    return im


def compositor_node(case, w):
    """A node of the compositor, run on the CPU over the case's images."""
    scene = bpy.context.scene
    tree = bpy.data.node_groups.new("check", "CompositorNodeTree")
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    scene.compositing_node_group = tree
    node = make_node(tree, case)
    size = None
    for name, value in (case.get("inputs") or {}).items():
        s = find_socket(node.inputs, name)
        if s is None:
            continue
        if isinstance(value, (str, dict)) and s.bl_idname != "NodeSocketMenu":
            im = tree.nodes.new("CompositorNodeImage")
            im.image = image_spec(value, w)
            size = size or tuple(im.image.size)
            tree.links.new(im.outputs[0], s)
        else:
            s.default_value = value
    size = tuple(case.get("size", size or (64, 64)))
    r = scene.render
    r.engine, r.compositor_device, r.compositor_precision = "CYCLES", "CPU", "FULL"
    scene.cycles.samples = 1
    r.resolution_x, r.resolution_y, r.resolution_percentage = *size, 100
    r.use_compositing, r.use_sequencer = True, False
    if hasattr(r.image_settings, "media_type"):
        r.image_settings.media_type = "IMAGE"
    r.image_settings.file_format, r.image_settings.color_mode = "OPEN_EXR", "RGBA"
    r.image_settings.color_depth, r.image_settings.exr_codec = "32", "ZIP"
    camera = add_object("c", bpy.data.cameras.new("c"))
    scene.camera = camera
    end = tree.nodes.new("NodeGroupOutput")
    out = {}
    for s in [s for s in node.outputs if s.enabled and ("outputs" not in case or s.identifier in case["outputs"])]:
        tree.links.new(s, end.inputs[0])
        path = os.path.join(w.folder, "%s.exr" % w.case)
        r.filepath, r.use_file_extension = path, False
        bpy.ops.render.render(write_still=True)
        out[s.identifier] = items.image_file(path, w)
        os.remove(path)
    scene.compositing_node_group = None
    return out


def texture_node(case, w):
    """The old textures: a colour and an intensity at each of the case's points."""
    texture = bpy.data.textures.new("check", case["feature"].split(".", 1)[1])
    items.set_props(texture, case.get("props"))
    rows = [texture.evaluate(p) for p in case["at"]]
    return {"values": items.values([x for r in rows for x in r], w, 4)}


def node(case, w):
    tree = case.get("tree") or ("shader" if case["feature"].startswith("node.Shader") else
                                "compositor" if case["feature"].startswith("node.Compositor") else "geometry")
    return {"geometry": geometry_node, "shader": shader_node, "compositor": compositor_node}[tree](case, w)


# --- files ------------------------------------------------------------------------------------


def importer(case, w):
    """An import operator: the meshes it makes, each with its place."""
    module, name = case["feature"].split(".")[1:]
    with window_override():
        getattr(getattr(bpy.ops, module), name)(filepath=case["file"], **(case.get("props") or {}))
    bpy.context.view_layer.update()
    out = {}
    for ob in sorted(bpy.context.scene.objects, key=lambda o: o.name):
        out["matrix " + ob.name] = items.transforms([ob.matrix_world], w)
        if ob.type == "MESH":
            out["mesh " + ob.name] = items.mesh(ob.data, w, case.get("attributes"))
    return out


def exporter(case, w):
    """An export operator: the text it writes, or for a binary format the bytes."""
    module, name = case["feature"].split(".")[1:]
    ob = add_object("subject", items.make_mesh(case["mesh"]))
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    path = os.path.join(w.folder, "%s.%s" % (w.case, case["extension"]))
    with window_override():
        getattr(getattr(bpy.ops, module), name)(filepath=path, **(case.get("props") or {}))
    with open(path, "rb") as f:
        data = f.read()
    os.remove(path)
    if case.get("binary"):
        return {"file": items.values(numpy.frombuffer(data, numpy.uint8), w, 1, "u8")}
    skip = tuple(case.get("skip_lines", ()))
    return {"file": items.text([x for x in data.decode("utf-8").splitlines() if not (skip and x.startswith(skip))])}


def live(case, w):
    import live
    return live.live(case, w)


DRIVERS = {"live": live, "modifier": modifier, "operator": operator, "constraint": constraint, "fcurve": fcurve, "curve": curve,
           "node": node, "texture": texture_node, "import": importer, "export": exporter}
