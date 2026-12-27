# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs an operator on a whole scene in the real Blender and writes down everything it left behind.

A case names a scene of `scenes/`, the meshes the scene uses, and `fields.json`, which lists the
properties that are compared for each kind of data-block. The port reads the same files.

    scene      "./parity/scenes/yard.json"
    meshes     {"cube": "fixture:cube"}
    set        {"Cube": {"location": [1, 2, 3]}, "Scene/Scene": {..}}      after the scene is built
    layer      {"select": [..], "hide": [..], "active": "Cube", "collection": "A",
                "exclude": [..], "hide_collections": [..]}
    before     [["object.duplicate", {"linked": true}], ..]                 operators to run first
    context    {"collection": "@Collection/Far"}      what Blender takes from the panel an operator is in
    call       another operator than the feature, for features that are not operators
    props      the properties of the operator

In every value `"@Mesh/Cube"` is a data-block and `"#Collection/A"` its session uid.
"""
import re

import bpy
from mathutils import Matrix

import drivers
import items

KINDS = {
    "Scene": "scenes", "Collection": "collections", "Object": "objects", "Mesh": "meshes", "Curve": "curves", "Light": "lights",
    "Camera": "cameras", "Material": "materials", "World": "worlds", "NodeTree": "node_groups", "Armature": "armatures",
    "Lattice": "lattices", "MetaBall": "metaballs", "Speaker": "speakers", "LightProbe": "lightprobes", "Volume": "volumes",
    "PointCloud": "pointclouds", "Curves": "hair_curves", "GreasePencil": "grease_pencils", "Image": "images", "Action": "actions",
    "Library": "libraries",
}


def block(name):
    kind, _, rest = name.partition("/") if "/" in name else ("Object", "", name)
    return getattr(bpy.data, KINDS[kind])[rest]


def value(v):
    if isinstance(v, str) and v[:1] == "@":
        return block(v[1:])
    if isinstance(v, str) and v[:1] == "#":
        return block(v[1:]).session_uid
    return [value(x) for x in v] if isinstance(v, list) else v


def assign(owner, props):
    for path, v in (props or {}).items():
        if path.startswith('["'):
            owner[path[2:-2]] = value(v)
            continue
        at, _, last = path.rpartition(".")
        to = owner.path_resolve(at) if at else owner
        p = to.bl_rna.properties[last]
        v = value(v)
        if p.type == "ENUM" and p.is_enum_flag:
            v = set(v)
        if p.type == "FLOAT" and p.subtype == "MATRIX":
            v = Matrix(v)
        if isinstance(v, str) and p.type == "POINTER":
            v = getattr(bpy.data, KINDS[p.fixed_type.identifier])[v]
        setattr(to, last, v)


# --- building the scene -----------------------------------------------------------------------


def make_curve(spec):
    cu = drivers.make_curve({"splines": spec.get("splines", [])})
    cu.name = spec["name"]
    return cu


def make_data(spec, meshes):
    kind, name = spec["kind"], spec["name"]
    if kind == "Mesh":
        me = items.make_mesh(meshes[spec["mesh"]], name) if "mesh" in spec else bpy.data.meshes.new(name)
        return me
    if kind == "Curve":
        type = spec.get("type", "CURVE")
        return make_curve(spec) if type == "CURVE" else bpy.data.curves.new(name, type)
    if kind == "Light":
        return bpy.data.lights.new(name, spec.get("type", "POINT"))
    if kind == "LightProbe":
        return bpy.data.lightprobes.new(name, spec.get("type", "SPHERE"))
    if kind == "NodeTree":
        return bpy.data.node_groups.new(name, spec.get("type", "GeometryNodeTree"))
    if kind == "Image":
        return bpy.data.images.new(name, 4, 4)
    return getattr(bpy.data, KINDS[kind]).new(name)


def layer_collection(top, name):
    if top.collection.name == name:
        return top
    return next((found for c in top.children for found in [layer_collection(c, name)] if found), None)


def set_layer(spec):
    vl = bpy.context.view_layer
    for key, prop in (("exclude", "exclude"), ("hide_collections", "hide_viewport"), ("holdout", "holdout")):
        for name in spec.get(key, ()):
            setattr(layer_collection(vl.layer_collection, name), prop, True)
    vl.update()
    if "select" in spec:
        for o in vl.objects:
            o.select_set(False)
    for name in spec.get("hide", ()):
        bpy.data.objects[name].hide_set(True)
    for name in spec.get("select", ()):
        bpy.data.objects[name].select_set(True)
    if "active" in spec:
        vl.objects.active = bpy.data.objects[spec["active"]] if spec["active"] else None
    if "collection" in spec:
        vl.active_layer_collection = layer_collection(vl.layer_collection, spec["collection"])


def build(spec, meshes):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.edit.use_global_undo = False
    for s in spec.get("scenes", ()):
        if s["name"] not in bpy.data.scenes:
            bpy.data.scenes.new(s["name"])
    for d in spec.get("data", ()):
        made = make_data(d, meshes)
        assert made.name == d["name"], (made.name, d["name"])
        for m in d.get("materials", ()):
            made.materials.append(bpy.data.materials[m])
        assign(made, d.get("props"))
    objects = spec.get("objects", ())
    for o in objects:
        ob = bpy.data.objects.new(o["name"], block(o["data"]) if "data" in o else None)
        assert ob.name == o["name"]
    for c in spec.get("collections", ()):
        made = bpy.data.collections.new(c["name"])
        up = c.get("in", "Scene/Scene")
        if up:
            up = block(up)
            (up.collection if isinstance(up, bpy.types.Scene) else up).children.link(made)
        for o in c.get("objects", ()):
            made.objects.link(bpy.data.objects[o])
    for s in spec.get("scenes", ()):
        for o in s.get("objects", ()):
            bpy.data.scenes[s["name"]].collection.objects.link(bpy.data.objects[o])
    for o in objects:
        ob = bpy.data.objects[o["name"]]
        for g, members in o.get("groups", {}).items():
            group = ob.vertex_groups.new(name=g)
            for i, weight in enumerate(members):
                if weight:
                    group.add([i], weight, "REPLACE")
        for m in o.get("modifiers", ()):
            made = ob.modifiers.new(m["name"], m["type"])
            assign(made, m.get("props"))
        for c in o.get("constraints", ()):
            made = ob.constraints.new(c["type"])
            made.name = c["name"]
            assign(made, c.get("props"))
        assign(ob, o.get("props"))
    for c in spec.get("collections", ()):
        assign(bpy.data.collections[c["name"]], c.get("props"))
    for s in spec.get("scenes", ()):
        scene = bpy.data.scenes[s["name"]]
        assign(scene, s.get("props"))
        for l in s.get("layers", ()):
            layer = scene.view_layers.get(l["name"]) or scene.view_layers.new(l["name"])
            for n in l.get("aovs", ()):
                layer.aovs.add().name = n
            for n in l.get("lightgroups", ()):
                layer.lightgroups.add(name=n)
            assign(layer, l.get("props"))
        for m in s.get("markers", ()):
            made = scene.timeline_markers.new(m["name"], frame=m["frame"])
            made.select = m.get("select", False)
            if "camera" in m:
                made.camera = bpy.data.objects[m["camera"]]
    bpy.context.view_layer.update()
    set_layer(spec.get("layer", {}))


# --- reading it back --------------------------------------------------------------------------


def shown(x):
    if x is None:
        return "none"
    if isinstance(x, bpy.types.ID):
        return x.name
    if isinstance(x, set):
        return ",".join(sorted(x))
    return x


def flatten(x, out):
    if isinstance(x, (bool, int, float)):
        out.append(float(x))
    else:
        for y in x:
            flatten(y, out)
    return out


def read(owner, path):
    at, _, last = path.rpartition(".")
    to = owner.path_resolve(at) if at else owner
    return getattr(to, last)


def fields(out, w, name, owner, paths, lines):
    for path in paths:
        path, _, own = path.partition("|")  # "text.body|body": what Blender calls it comes second.
        x = shown(read(owner, own or path))
        if isinstance(x, str):
            lines.append("%s = %s" % (path, x))
        else:
            out["%s %s" % (name, path)] = items.values(flatten(x, []), w)


def plain(v):
    """A setting as text: numbers in hundred thousandths."""
    return str(round(v * 100000)) if isinstance(v, (int, float)) else str(v)


# The lists inside a data-block that are compared item by item, and the table of what is in an item.
PARTS = {"Armature": [("bones", "Bone"), ("collections_all", "BoneCollection")], "MetaBall": [("elements", "MetaElement")], "Lattice": [("points", "LatticePoint")]}


def parts(kind, b, name, w, out, lines, table):
    if kind == "Lattice" and b.is_editmode:
        return  # The points shown then are numbers from anywhere.
    for where, what in PARTS.get(kind, ()):
        for i, x in enumerate(getattr(b, where)):
            fields(out, w, "%s %s %d" % (name, what, i), x, table[what], lines)
            if what == "Bone":
                lines.append("in %s" % (x.parent.name if x.parent else ""))
            if what == "BoneCollection":
                lines.append("in %s: %s" % (x.parent.name if x.parent else "", ", ".join(o.name for o in x.bones)))
    if kind in {"Object", "Mesh"}:
        for key, v in sorted(b.items()):
            if isinstance(v, (int, float, str)):
                lines.append("custom %s = %s, else %s" % (key, plain(v), plain(b.id_properties_ui(key).as_dict().get("default", ""))))
    if kind == "Curves":
        lines.append("materials = " + ", ".join(shown(m) for m in b.materials))
        lines.append("lengths = " + " ".join(str(c.points_length) for c in b.curves))
        for a in sorted((a for a in b.attributes if a.name[0] != "."), key=lambda a: a.name):
            lines.append("attribute %s %s %s" % (a.name, a.data_type, a.domain))
            if len(a.data):
                out["%s attribute %s" % (name, a.name)] = items.values(flatten([shown(x.vector if a.data_type == "FLOAT_VECTOR" else x.value) for x in a.data], []), w)
    if kind == "NodeTree":
        for n in b.nodes:
            settings = ["%s=%s" % (k, getattr(n, k)) for k in ("data_type", "domain", "mode", "operation") if hasattr(n, k)]
            lines.append("node %s %s %s" % (n.name, n.bl_idname, " ".join(settings)))
            out["%s node %s location" % (name, n.name)] = items.values(list(n.location), w)
            for way in (n.inputs, n.outputs):
                lines += ["  %s %s %s hide %d, %s" % (x.name, x.identifier, x.type, x.hide, plain(getattr(x, "default_value", ""))) for x in way if x.identifier != "__extend__"]
        lines += ["link %s.%s to %s.%s" % (x.from_node.name, x.from_socket.identifier, x.to_node.name, x.to_socket.identifier) for x in b.links]
        lines += ["%s %s %s, %s" % (x.in_out, x.name, x.identifier, plain(getattr(x, "default_value", ""))) for x in b.interface.items_tree]
    if kind == "PointCloud":
        lines.append("materials = " + ", ".join(shown(m) for m in b.materials))
        for a in sorted((a for a in b.attributes if a.name[0] != "."), key=lambda a: a.name):
            lines.append("attribute %s %s" % (a.name, a.data_type))
        if len(b.points):
            out[name + " points"] = items.values([x for p in b.points for x in p.co], w)
    if kind == "Armature":
        lines.append("active collection = %d" % b.collections.active_index)


def splines(cu, name, w, out, lines, table):
    for i, s in enumerate(cu.splines):
        at = "%s spline %d" % (name, i)
        fields(out, w, at, s, table["Spline"], lines)
        for kind, points in (("BezierPoint", s.bezier_points), ("SplinePoint", s.points)):
            for path in table[kind]:
                all = [shown(read(p, path)) for p in points]
                if all and isinstance(all[0], str):
                    lines.append("%s %s = %s" % (i, path, " ".join(all)))
                elif all:
                    out["%s points %s" % (at, path)] = items.values(flatten(all, []), w)


def mesh_extra(me, name, w, out, lines):
    lines.append("materials = " + ", ".join(shown(m) for m in me.materials))
    user = next((o for o in bpy.data.objects if o.data == me), None)
    names = [g.name for g in user.vertex_groups] if user else []
    lines.append("groups = " + ", ".join(names))
    weights = [x for v in me.vertices for g in sorted(v.groups, key=lambda g: g.group) for x in (v.index, g.group, g.weight)]
    if weights:
        out[name + " weights"] = items.values(weights, w, 3)


def tree(top, vl, depth, lines):
    c = top.collection
    flags = [n for n in ("hide_select", "hide_viewport", "hide_render") if getattr(c, n)] if depth else []
    flags += ["layer." + n for n in ("exclude", "hide_viewport", "holdout", "indirect_only") if depth and getattr(top, n)]
    lines.append("%s%s [%s] %s" % ("  " * depth, c.name if depth else "Scene Collection", ", ".join(o.name for o in c.objects), " ".join(flags)))
    for child in top.children:
        tree(child, vl, depth + 1, lines)


NUMBER = re.compile(r"-?\d+\.\d+(?:e[-+]?\d+)?")


class Clipboard:
    """Stands in for the clipboard, which Blender does not have without a window."""

    clipboard = None

    @classmethod
    def attach(cls):
        from bl_operators import copy_global_transform as script
        paste = script.OBJECT_OT_paste_transform
        if not hasattr(paste, "read_text"):
            paste.read_text = paste.string_to_matrix
            paste.string_to_matrix = classmethod(lambda own, _: own.read_text((cls.clipboard or "").strip()))
            write = script._copy_matrix_to_clipboard
            script._copy_matrix_to_clipboard = lambda _, matrix: write(cls, matrix)


MISCOUNTED = set()  # Blocks of this case whose users Blender itself loses count of.


def state(w, table):
    vl = bpy.context.view_layer
    vl.update()
    out, doc = {}, []
    doc.append("scene %s, layer %s, mode %s" % (bpy.context.scene.name, vl.name, bpy.context.mode))
    for scene in sorted(bpy.data.scenes, key=lambda s: s.name):
        for layer in scene.view_layers:
            layer.update()
            doc.append("%s/%s: active %s, in %s" % (scene.name, layer.name, shown(layer.objects.active), layer.active_layer_collection.collection.name
                                                     if layer.active_layer_collection != layer.layer_collection else "Scene Collection"))
            tree(layer.layer_collection, layer, 0, doc)
            doc.append("  objects: " + ", ".join(o.name + ("*" if o.select_get(view_layer=layer) else "") + ("-" if o.hide_get(view_layer=layer) else "")
                                                  for o in layer.objects))
            if layer.aovs:
                doc.append("  aovs: %s, active %d" % (", ".join("%s %s" % (a.name, a.type) for a in layer.aovs), layer.active_aov_index))
            if layer.lightgroups:
                doc.append("  light groups: %s, active %d" % (", ".join(g.name for g in layer.lightgroups), layer.active_lightgroup_index))
        views = scene.render.views
        doc.append("  views: %s, active %d" % (", ".join("%s %s %s %s" % (v.name, v.file_suffix, v.camera_suffix, str(v.use).lower()) for v in views), views.active_index))
        for m in scene.timeline_markers:
            doc.append("  marker %s at %d%s%s" % (m.name, m.frame, " selected" if m.select else "", " camera " + m.camera.name if m.camera else ""))
        lines = []
        fields(out, w, "Scene " + scene.name, scene, table["Scene"], lines)
        out["Scene %s text" % scene.name] = items.text(lines)
    if Clipboard.clipboard:
        out["clipboard"] = items.values([float(n) for n in NUMBER.findall(Clipboard.clipboard)], w)
        doc.append("clipboard: " + NUMBER.sub("#", Clipboard.clipboard).replace("\n", "|"))
    doc.append("visible: " + ", ".join(o.name for o in vl.objects if o.visible_get()))
    out["document"] = items.text(doc)
    shows = {o for o in vl.objects if o.visible_get()}
    for kind, where in KINDS.items():
        blocks = sorted(getattr(bpy.data, where), key=lambda b: b.name) if kind in table and kind != "Scene" else []
        if kind == "Image":
            blocks = [b for b in blocks if b.type not in {"RENDER_RESULT", "COMPOSITING"}]
        if not blocks:
            continue
        out[kind] = items.text(["%s, %d users%s" % (b.name, b.users, ", fake" if b.use_fake_user else "") if b.name not in MISCOUNTED else b.name for b in blocks])
        for b in blocks:
            name, lines = "%s %s%s" % (kind, b.name, " of " + b.library.name if b.library and sum(o.name == b.name for o in blocks) > 1 else ""), []
            paths = [p for p in table[kind] if hasattr(b, p.split("|")[-1].split(".")[0])]
            fields(out, w, name, b, paths, lines)
            if kind == "Object":
                if b in shows:
                    out[name + " matrix_world"] = items.transforms([b.matrix_world], w)
                lines.append("slots = " + ", ".join("%s:%s" % (s.link, shown(s.material)) for s in b.material_slots))
                for m in b.modifiers:
                    lines.append("modifier %s %s" % (m.name, m.type))
                    fields(out, w, "%s modifier %s" % (name, m.name), m, table.get("modifier " + m.type, []), lines)
                    if m.type == "NODES" and m.node_group:
                        for x in m.node_group.interface.items_tree:
                            if x.in_out == "INPUT" and hasattr(x, "default_value"):
                                lines.append("input %s = %s" % (x.identifier, plain(getattr(m.properties.inputs, x.identifier).value)))
                for c in b.constraints:
                    lines.append("constraint %s %s" % (c.name, c.type))
                    fields(out, w, "%s constraint %s" % (name, c.name), c, table.get("constraint " + c.type, []), lines)
            parts(kind, b, name, w, out, lines, table)
            if kind == "Mesh":
                out[name] = items.mesh(b, w)
                mesh_extra(b, name, w, out, lines)
            if kind == "Curve":
                lines.append("materials = " + ", ".join(shown(m) for m in b.materials))
                splines(b, name, w, out, lines, table)
            out[name + " text"] = items.text(lines)
    return out


# --- the driver -------------------------------------------------------------------------------


def run(name, props):
    module, op = name.split(".")
    made = {}
    for k, v in props.items():
        v = value(v)
        if k == "matrix":
            v = Matrix(v)
        made[k] = set(v) if isinstance(v, list) and v and isinstance(v[0], str) else v
    return getattr(getattr(bpy.ops, module), op)("EXEC_DEFAULT", **made)


def scene(case, w):
    Clipboard.attach()
    Clipboard.clipboard = case.get("clipboard")
    MISCOUNTED.clear()
    MISCOUNTED.update(case.get("miscounted", ()))
    build(items.read(case["scene"]), case.get("meshes", {}))
    table = items.read(case["fields"])
    for name, props in case.get("set", {}).items():
        assign(block(name), props)
    set_layer(case.get("layer", {}))
    given = {k: value(v) for k, v in case.get("context", {}).items()}
    with drivers.window_override(case.get("editor", "VIEW_3D")), bpy.context.temp_override(**given):
        for name, props in case.get("before", ()):
            run(name, props)
        before = state(w, table)
        try:
            result = run(case.get("call") or case["feature"][3:], case.get("props", {}))
        except (RuntimeError, TypeError):
            if not case.get("refused"):
                raise
            result = {"REFUSED"}
        if case.get("refused", False) == ("FINISHED" in result):
            raise RuntimeError("the operator answered %s" % sorted(result))
    out = state(w, table)
    return {"out": out, "changed": out != before}
