# SPDX-License-Identifier: GPL-3.0-or-later
"""How the real Blender runs the checks of import and export.

`load` imports a file and tells everything about the document it makes: places, parents, collections,
geometry, materials with their nodes and links. `save` makes a scene of ../formats/testdata/scenes.py,
exports it and gives the files. parity.blood answers the same for the port.
"""
import os
import shutil
import struct
import sys

import bpy
import numpy

import items

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../formats/testdata"))
items.ATTRIBUTE["FLOAT4"] = ("vector", 4, "f32")
import dump  # noqa: E402
import scenes  # noqa: E402


def run(case, **more):
    module, name = case["feature"].split(".")[1:]
    props = dict(case.get("props") or {})
    if case.get("several"):
        props["directory"] = os.path.dirname(case["files"][0])
        props["files"] = [{"name": os.path.basename(x)} for x in case["files"]]
    getattr(getattr(bpy.ops, module), name)(**more, **props)


def prepare(case):
    """What both kinds of case can ask of the scene."""
    unit = case.get("unit")
    if unit:
        bpy.context.scene.unit_settings.scale_length = unit
    for name in case.get("materials", ()):
        m = bpy.data.materials.new(name)
        m.use_fake_user = True
        m.node_tree.nodes.clear()


def load(case, w):
    dump.clear()
    prepare(case)
    run(case, **({"filepath": case["file"]} if "file" in case else {}))
    out = state(w)
    if case.get("decoded"):
        for o in bpy.context.scene.objects:
            out["mesh " + o.name]["attributes"].pop("custom_normal")
            out["normals " + o.name] = items.values([x for n in o.data.corner_normals for x in n.vector], w, 3)
    return out


# --- what a document holds --------------------------------------------------------------------


def number(x):
    return "%.6g" % x


def state(w):
    bpy.context.view_layer.update()
    scene, layer = bpy.context.scene, bpy.context.view_layer
    out = {}
    objects = sorted(scene.objects, key=lambda o: o.name)
    active = layer.objects.active
    out["scene"] = items.text(
        ["active " + (active.name if active else "")] + ["selected " + o.name for o in objects if o.select_get()]
        + ["collection " + path for path in sorted(collection_path(c) for c in bpy.data.collections)])
    for o in objects:
        out["matrix " + o.name] = items.transforms([o.matrix_world], w)
        out["object " + o.name] = items.text(about(o))
        if o.type == "MESH":
            out["mesh " + o.name] = items.mesh(o.data, w)
            if len(o.vertex_groups):
                out["weights " + o.name] = items.values(
                    [x for v in o.data.vertices for g in v.groups for x in (v.index, g.group, g.weight)], w, 3)
        elif o.type == "CURVE":
            curve(o, out, w)
        elif o.type == "POINTCLOUD":
            out["points " + o.name] = items.points(o.data, w)
    for m in sorted(bpy.data.materials, key=lambda m: m.name):
        material(m, out, w)
    return out


def collection_path(c):
    return dump.collection_path(c)


def about(o):
    kind = "NONE" if o.type == "EMPTY" else o.type
    lines = ["type " + kind, "rotation " + o.rotation_mode, "hidden %d %d" % (o.hide_viewport, o.hide_render)]
    lines.append("data " + (o.data.name if o.data else ""))
    lines.append("parent %s %s %s" % (o.parent.name if o.parent else "-", o.parent_type if o.parent else "-", o.parent_bone or "-"))
    lines += ["in " + c.name for c in sorted(o.users_collection, key=lambda c: c.name) if c != bpy.context.scene.collection]
    lines += ["slot " + (m.name if m else "-") for m in getattr(o.data, "materials", ()) or ()]
    lines += ["group " + g.name for g in o.vertex_groups]
    if o.type == "MESH":
        uv, color = o.data.uv_layers.active, o.data.color_attributes.active_color
        lines.append("active %s, %s" % (uv.name if uv else "-", color.name if color else "-"))
    return lines


def curve(o, out, w):
    c = o.data
    lines = ["%s resolution %d %d fill %s" % (c.dimensions, c.resolution_u, c.render_resolution_u, c.fill_mode)]
    points = []
    for s in c.splines:
        n = len(s.bezier_points) if s.type == "BEZIER" else len(s.points)
        lines.append("%s %d cyclic %d order %d endpoint %d bezier %d material %d resolution %d" % (
            s.type, n, s.use_cyclic_u, s.order_u, s.use_endpoint_u, s.use_bezier_u, s.material_index, s.resolution_u))
        for p in s.bezier_points if s.type == "BEZIER" else ():
            points += [*p.co, *p.handle_left, *p.handle_right, p.radius, p.tilt]
            lines.append("  %s %s" % (p.handle_left_type, p.handle_right_type))
        for p in s.points if s.type != "BEZIER" else ():
            points += [*p.co, 0, 0, 0, 0, 0, p.radius, p.tilt]
    out["curve " + o.name] = items.text(lines)
    out["points " + o.name] = items.values([*points, c.bevel_depth, c.extrude], w)


SIZES = {"VALUE": 1, "INT": 1, "BOOLEAN": 1, "VECTOR": 3, "RGBA": 3}


def material(m, out, w):
    out["surface " + m.name] = items.values(
        [*m.diffuse_color, m.metallic, m.roughness, m.specular_intensity, m.use_backface_culling], w)
    if not m.node_tree:
        return
    nodes = list(m.node_tree.nodes)
    lines, numbers = [], []
    for n in nodes:
        lines.append("%s at %d %d" % (n.bl_idname, n.location.x, n.location.y))
        if n.bl_idname == "ShaderNodeTexImage":
            lines.append("  %s %s %s %s" % (n.image.filepath if n.image else "-", n.projection, n.extension, n.interpolation))
        for s in n.inputs:
            if s.type in SIZES:
                v = s.default_value
                numbers += list(v)[:SIZES[s.type]] if hasattr(v, "__len__") else [v]
    links = [(nodes.index(l.from_node), l.from_socket.identifier, nodes.index(l.to_node), l.to_socket.identifier)
             for l in m.node_tree.links]
    lines += ["%d %s to %d %s" % l for l in sorted(links)]
    out["nodes " + m.name] = items.text(lines)
    out["inputs " + m.name] = items.values(numbers, w)


# --- exporting --------------------------------------------------------------------------------


def save(case, w):
    dump.clear()
    prepare(case)
    getattr(scenes, case["make"])()
    tweak(case)
    folder = "/tmp/blood-parity-" + case["id"]
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    run(case, filepath=os.path.join(folder, "scene." + case["extension"]), check_existing=False)
    out = {}
    names = sorted(os.listdir(folder))
    out["files"] = items.text(names)
    for name in names:
        with open(os.path.join(folder, name), "rb") as f:
            told(name, f.read(), out, w)
    shutil.rmtree(folder)
    return out


def tweak(case):
    """Changes to the objects of the scene, the same as `tweak` of parity.blood makes."""
    for name, spec in (case.get("tweak") or {}).items():
        if spec.get("add"):
            scenes.link(name, None)
        o = bpy.data.objects[name]
        for key, v in (spec.get("set") or {}).items():
            if isinstance(v, str) and v.startswith("@"):
                v = bpy.data.collections.get(v[1:]) or bpy.data.objects[v[1:]]
            setattr(o, key, v)
        if "selected" in spec:
            o.select_set(spec["selected"])
        for key in ("hide_viewport", "hide_render"):
            if key in spec:
                setattr(o, key, spec[key])
        for m in spec.get("modifiers", ()):
            items.set_props(o.modifiers.new(m["type"].lower(), m["type"]), m.get("props"))
    if "deselect" in case:
        for o in bpy.context.scene.objects:
            o.select_set(o.name not in case["deselect"])
    bpy.context.view_layer.update()


def told(name, data, out, w):
    """Text as lines, a binary STL or PLY as its header and its numbers, an image as its bytes."""
    if name.endswith(".stl") and not data.startswith(b"solid"):
        count = struct.unpack_from("<I", data, 80)[0]
        rows = numpy.frombuffer(data, numpy.dtype([("at", "<f4", 12), ("tail", "<u2")]), count, 84)
        out["header " + name] = items.text([data[:80].rstrip(b"\0").decode(), str(count), str(len(data))])
        out["numbers " + name] = items.values(rows["at"], w, 3)
        out["tails " + name] = items.values(rows["tail"], w, 1, "i32")
    elif name.endswith(".ply") and b"format binary_little_endian" in data[:60]:
        end = data.index(b"end_header\n") + 11
        header = data[:end].decode().splitlines()
        out["header " + name] = items.text(header)
        out["numbers " + name] = items.values(ply_numbers(header, data, end), w)
    elif name.endswith(".png"):
        out["bytes " + name] = items.values(numpy.frombuffer(data, numpy.uint8), w, 1, "u8")
    else:
        out["file " + name] = items.text(data.decode("utf-8").splitlines())


PLY = {"float": "f", "double": "d", "uchar": "B", "char": "b", "ushort": "H", "short": "h", "uint": "I", "int": "i"}


def ply_numbers(header, data, at):
    elements = []
    for line in header:
        word = line.split()
        if word[0] == "element":
            elements.append((int(word[2]), []))
        elif word[0] == "property":
            elements[-1][1].append(word[1:4] if word[1] == "list" else word[1:2])  # A name can have spaces.
    out = []
    for count, properties in elements:
        for _ in range(count):
            for p in properties:
                n, kind = 1, PLY[p[-1]]
                if p[0] == "list":
                    n = struct.unpack_from("<" + PLY[p[1]], data, at)[0]
                    at += struct.calcsize(PLY[p[1]])
                    out.append(n)
                out += struct.unpack_from("<%d%s" % (n, kind), data, at)
                at += n * struct.calcsize(kind)
    return out
