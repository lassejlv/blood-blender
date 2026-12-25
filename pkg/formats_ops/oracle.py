# SPDX-License-Identifier: GPL-3.0-or-later
"""How the real Blender runs the checks of import and export.

`load` imports a file and tells everything about the document it makes: places, parents, collections,
geometry, materials with their nodes and links. `save` makes a scene of ../formats/testdata/scenes.py,
exports it and gives the files. parity.blood answers the same for the port.
"""
import base64
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import types
import urllib.parse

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
    op = getattr(getattr(bpy.ops, module), name)
    for p in op.get_rna_type().properties:
        if p.type == "ENUM" and p.is_enum_flag and p.identifier in props:
            props[p.identifier] = set(props[p.identifier])
    op(**more, **props)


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
    if case.get("rate") or case.get("nodes"):
        # Shape keys do not move before the frame changes.
        bpy.context.scene.frame_set(bpy.context.scene.frame_current)
    out = state(w, case.get("rig"), case.get("nodes"), case.get("frames", ()))
    if case.get("decoded"):
        for o in bpy.context.scene.objects:
            if o.type != "MESH" or "custom_normal" not in out["mesh " + o.name]["attributes"]:
                continue
            out["mesh " + o.name]["attributes"].pop("custom_normal")
            # Without faces there is nothing to say.
            if len(o.data.loops):
                out["normals " + o.name] = items.values([x for n in o.data.corner_normals for x in n.vector], w, 3)
    if case.get("rig"):
        # A flag that is off everywhere, or a slot that is 0, says the same as none.
        for name, item in out.items():
            for flag in ("sharp_face", "sharp_edge", "material_index") if name.startswith("mesh ") else ():
                if flag in item["attributes"] and not items.load_array(item["attributes"][flag]["data"], w.folder).any():
                    del item["attributes"][flag]
    if case.get("rate"):
        render = bpy.context.scene.render
        out["rate"] = items.values([render.fps, render.fps_base], w)
        # Blender goes through what came in by where it lies in memory, and the last one becomes active.
        out["scene"]["text"] = out["scene"]["text"][1:]
    for name in case.get("leave_out", ()):
        del out[name]
    return parted(case, out)


def parted(case, out):
    """Normals are checked on their own, since Blender packs them in 16 bits, and so are angles in degrees,
    whose rounding does not shrink near 0."""
    if "part" not in case:
        return out
    return {k: v for k, v in out.items() if (k.split()[0] if k.startswith(("normals ", "turns ")) else "rest") == case["part"]}


# --- what a document holds --------------------------------------------------------------------


def number(x):
    return "%.6g" % x


def state(w, rig=False, nodes=False, frames=()):
    bpy.context.view_layer.update()
    scene, layer = bpy.context.scene, bpy.context.view_layer
    out = {}
    objects = sorted(scene.objects, key=lambda o: o.name)
    active = layer.objects.active
    out["scene"] = items.text(
        ["active " + (active.name if active else "")] + ["selected " + o.name for o in objects if o.select_get()]
        + ["scene " + s.name for s in bpy.data.scenes]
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
        elif o.type == "CURVES":
            out["curves " + o.name] = items.curves(o.data, w)
        elif o.type == "POINTCLOUD":
            out["points " + o.name] = items.points(o.data, w)
    if rig:
        for o in objects:
            rigged(o, out, w)
        animation(out, w)
    d = dump.Dump()
    for m in sorted(bpy.data.materials, key=lambda m: m.name):
        if rig and not nodes:
            look(d, d.material(m), out, w)
        else:
            material(m, out, w)
    for f in frames:
        scene.frame_set(f)
        graph = bpy.context.evaluated_depsgraph_get()
        for o in objects:
            e = o.evaluated_get(graph)
            v = [x for row in e.matrix_world for x in row]
            if o.type == "MESH":
                v += [x for p in e.data.vertices for x in p.co]
            out["at %d %s" % (f, o.name)] = items.values(v, w)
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
    if o.instance_type == "COLLECTION":
        lines.append("shows " + o.instance_collection.name)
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


def shown(v):
    """A custom property as text, the same way parity.blood writes one."""
    if isinstance(v, bpy.types.ID):
        return v.name
    if hasattr(v, "to_dict"):
        v = v.to_dict()
    if hasattr(v, "to_list"):
        v = v.to_list()
    if isinstance(v, dict):
        return "{%s}" % ", ".join("%s: %s" % (k, shown(v[k])) for k in sorted(v))
    if isinstance(v, (list, tuple)):
        return "[%s]" % ", ".join(shown(x) for x in v)
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return "%.4f" % v
    return str(v)


def own_props(kind, owner):
    return ["%s %s = %s" % (kind, k, shown(owner[k])) for k in sorted(owner.keys())
            if not k.startswith("gltf2") and k != "blender_object_data" and owner[k] is not None]


def rigged(o, out, w):
    """Cameras, lights, armatures, shape keys, modifiers and custom properties."""
    lines = own_props("object", o) + (own_props("data", o.data) if o.data else [])
    for m in o.modifiers:
        lines.append("modifier %s %s %s" % (m.type, m.name, m.object.name if getattr(m, "object", None) else "-"))
        if m.type == "SUBSURF":
            lines.append("levels %d %d %s %s" % (m.levels, m.render_levels, m.uv_smooth, m.boundary_smooth))
        if m.type == "NODES":
            network(m.node_group, lines, [])
    c = o.data
    if o.type == "CAMERA":
        lines.append("%s %s" % (c.type, c.sensor_fit))
        out["camera " + o.name] = items.values([c.lens, c.sensor_width, c.sensor_height, c.ortho_scale, c.clip_start, c.clip_end, c.shift_x, c.shift_y], w)
    elif o.type == "LIGHT":
        lines.append(c.type)
        v = [*c.color, c.energy, c.exposure]
        v += [c.shadow_soft_size] if c.type in {"POINT", "SPOT"} else []
        v += [c.spot_size, c.spot_blend] if c.type == "SPOT" else []
        out["light " + o.name] = items.values(v, w)
    elif o.type == "ARMATURE":
        for b in c.bones:
            lines.append("bone %s in %s connected %d deform %d" % (b.name, b.parent.name if b.parent else "-", b.use_connect, b.use_deform))
        out["rest " + o.name] = items.transforms([b.matrix_local for b in c.bones], w)
        out["ends " + o.name] = items.values([x for b in c.bones for x in (*b.head_local, *b.tail_local)], w, 3)
        out["pose " + o.name] = items.transforms([o.pose.bones[b.name].matrix_basis for b in c.bones], w)
    elif o.type == "MESH" and c.shape_keys:
        v = []
        for k in c.shape_keys.key_blocks:
            lines.append("key %s relative to %s" % (k.name, k.relative_key.name))
            v += [k.value, k.slider_min, k.slider_max, *(x for p in k.points for x in p.co)]
        out["keys " + o.name] = items.values(v, w)
    out["rig " + o.name] = items.text(lines)


def curves(owner, action, slot, lines, out, w):
    bag = action.layers[0].strips[0].channelbag(slot)
    for f in sorted(bag.fcurves, key=lambda f: (f.data_path, f.array_index)):
        lines.append("    %s[%d] %d keys %s" % (f.data_path, f.array_index, len(f.keyframe_points), f.keyframe_points[0].interpolation) + (" in " + f.group.name if f.group else ""))
        v = [x for k in f.keyframe_points for x in (*k.co, *((*k.handle_left, *k.handle_right) if k.interpolation == "BEZIER" else ()))]
        out["curve %s %s %s %d" % (owner, action.name, f.data_path, f.array_index)] = items.values(v, w)


def animation(out, w):
    names = {}
    for o in bpy.context.scene.objects:
        names[o] = "object " + o.name
        if o.data:
            names[o.data] = "data " + o.name
            if getattr(o.data, "shape_keys", None):
                names[o.data.shape_keys] = "data " + o.name
    lines = []
    for owner in sorted(names, key=lambda x: names[x]):
        a = owner.animation_data
        if not a:
            continue
        lines.append("%s plays %s" % (names[owner], a.action.name if a.action else "-"))
        if a.action and not a.nla_tracks:
            curves(names[owner], a.action, a.action_slot, lines, out, w)
        for t in a.nla_tracks:
            for s in t.strips:
                lines.append("  track %s mute %d lock %d strip %s of %s from %.4f to %.4f action %.4f to %.4f" % (
                    t.name, t.mute, t.is_locked if hasattr(t, "is_locked") else t.lock, s.name, s.action.name, s.frame_start, s.frame_end, s.action_frame_start, s.action_frame_end))
                curves(names[owner], s.action, s.action_slot, lines, out, w)
    out["animation"] = items.text(lines)


FIELDS = (("base_color", [0.8] * 3), ("metallic", 0), ("roughness", 0.5), ("ior", 1.5), ("alpha", 1), ("subsurface", 0), ("specular", 0.5), ("specular_tint", [1] * 3),
          ("anisotropic", 0), ("anisotropic_rotation", 0), ("transmission", 0), ("coat", 0), ("coat_roughness", 0.03), ("coat_ior", 1.5), ("coat_tint", [1] * 3),
          ("sheen", 0), ("sheen_roughness", 0.5), ("sheen_tint", [1] * 3), ("emission", [1] * 3), ("emission_strength", 0), ("thin_film_thickness", 0), ("thin_film_ior", 1.33),
          ("normal_strength", 1), ("alpha_cutoff", 0.5), ("thickness", 0), ("gltf_dispersion", 0), ("iridescence", 0), ("thin_film_thickness_min", 100),
          ("attenuation_color", [1] * 3))


def look(d, m, out, w):
    """What a material says, whichever nodes say it."""
    v = []
    for name, plain in FIELDS:
        x = m.get(name, plain)
        v += x if isinstance(x, list) else [x]
    far = m.get("attenuation_distance", "inf")
    v.append(0 if far == "inf" else 1 / far)
    lines = ["double sided %d unlit %d mask %d colour %s" % (m["double_sided"], m.get("unlit", False), m.get("alpha_mode") == "Mask", m.get("vertex_color", ""))]
    for t in sorted(m["textures"], key=lambda t: (t["input"], t.get("channel", ""))):
        image = d.images[t["image"]]
        image = image.name if image.packed_file else os.path.basename(image.filepath)
        lines.append("%s from %s %s uv %s wrap %s %s nearest %d" % (t["input"], image, t["channel"], t.get("uv", ""), t["wrap_x"], t["wrap_y"], t["nearest"]))
        f = t.get("factor", [1, 1, 1])
        v += [*t.get("location", [0] * 3), *t.get("rotation", [0] * 3), *t.get("scale", [1] * 3), *(f[:3] if len(f) > 2 else [f[0]] * 3)]
    out["look " + m["name"]] = items.text(lines)
    out["amounts " + m["name"]] = items.values(v, w)


SIZES = {"VALUE": 1, "INT": 1, "BOOLEAN": 1, "VECTOR": 3, "RGBA": 3}


def material(m, out, w):
    out["surface " + m.name] = items.values(
        [*m.diffuse_color, m.metallic, m.roughness, m.specular_intensity, m.use_backface_culling], w)
    if not m.node_tree:
        return
    lines, numbers = [m.surface_render_method + " " + m.displacement_method], []
    network(m.node_tree, lines, numbers)
    out["nodes " + m.name] = items.text(lines)
    out["inputs " + m.name] = items.values(numbers, w)


def network(tree, lines, numbers):
    nodes = list(tree.nodes)
    for n in nodes:
        lines.append("%s at %d %d" % (n.bl_idname, n.location.x, n.location.y))
        if n.bl_idname == "ShaderNodeTexImage":
            lines.append("  %s %s %s %s" % ((n.image.filepath if not n.image.packed_file else n.image.name) if n.image else "-", n.projection, n.extension, n.interpolation))
        for name in ("operation", "uv_map", "attribute_name", "data_type"):
            if hasattr(n, name):
                lines.append("  %s %s" % (name, getattr(n, name)))
        for s in n.inputs:
            if s.type == "STRING" and n.bl_idname.startswith("Geo"):
                lines.append("  " + s.default_value)
            if s.type == "COLLECTION":
                lines.append("  " + s.default_value.name)
            if s.type in SIZES:
                v = s.default_value
                numbers += list(v)[:SIZES[s.type]] if hasattr(v, "__len__") else [v]
    links = [(nodes.index(l.from_node), l.from_socket.identifier, nodes.index(l.to_node), l.to_socket.identifier)
             for l in tree.links]
    lines += ["%d %s to %d %s" % l for l in sorted(links)]


# --- exporting --------------------------------------------------------------------------------


def save(case, w):
    dump.clear()
    prepare(case)
    if case["make"] == "file":
        bpy.ops.import_scene.gltf(filepath=case["scene"], disable_bone_shape=True)
        for block in [*bpy.data.lights, *bpy.data.cameras, *bpy.data.materials, *bpy.data.meshes, *bpy.data.objects]:
            # What the importer notes for itself, and forgets when the document is saved.
            block.pop("blender_object_data", None)
        # Two things the import checks leave out by name: a copy of an image that was changed still names the
        # file of the original, and a film with textures loses its index of refraction.
        if "Rough.001" in bpy.data.images:
            bpy.data.images["Rough.001"].filepath_raw = ""
        if "Film maps" in bpy.data.materials:
            for n in bpy.data.materials["Film maps"].node_tree.nodes:
                if n.type == "BSDF_PRINCIPLED":
                    n.inputs["Thin Film IOR"].default_value = 1.3
    else:
        getattr(scenes, case["make"])()
    tweak(case)
    folder = "/tmp/blood-parity-" + case["id"]
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    run(case, filepath=os.path.join(folder, "scene." + case["extension"]), check_existing=False)
    out = {}
    names = sorted(os.path.relpath(os.path.join(at, name), folder) for at, _, files in os.walk(folder) for name in files)
    out["files"] = items.text(names)
    for name in names:
        with open(os.path.join(folder, name), "rb") as f:
            data = f.read()
        if name.endswith((".gltf", ".glb")):
            told_gltf(folder, name, data, out, w)
            out = parted(case, out)
        elif name.endswith(".fbx"):
            told_fbx(data, out, w, name)
            out = parted(case, out)
        elif case["feature"] != "op.export_scene.gltf":
            told(name, data, out, w)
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
        for key, v in (spec.get("custom") or {}).items():
            o[key] = v
        if "selected" in spec:
            o.select_set(spec["selected"])
        for key in ("hide_viewport", "hide_render"):
            if key in spec:
                setattr(o, key, spec[key])
        for m in spec.get("modifiers", ()):
            items.set_props(o.modifiers.new(m["type"].lower(), m["type"]), m.get("props"))
    if "range" in case:
        bpy.context.scene.frame_start, bpy.context.scene.frame_end = case["range"]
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


KINDS = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def told_fbx(data, out, w, name):
    """Every element with its values in the order of the file. Numbers that name an element are counted
    as they are met, and values that go by an index stand in their places."""
    from io_scene_fbx import parse_fbx
    with tempfile.NamedTemporaryFile(suffix=".fbx") as f:
        f.write(data)
        f.flush()
        root, version = parse_fbx.parse(f.name)
    ids, lines, numbers, arrays, places, turns = {0: 0}, [str(version)], [], [0], [], []
    moving = {e.props[0] for x in root.elems if x.id == b"Objects" for e in x.elems if e.id.startswith(b"Animation")}

    def text(b):
        s = b.decode("utf-8", "replace")
        if "\0\1" not in s:
            return s
        s, kind = s.split("\0\1")
        # Blender works on copies of meshes, whose names get a number.
        return (re.sub(r"\.\d\d\d$", "", s) if kind in {"Geometry", "Deformer", "Pose"} else s) + "::" + kind

    def walk(e, depth, parent):
        kind = e.id.decode()
        if kind == "CreationTimeStamp" or depth == 1 and (kind.startswith("Animation") or kind == "C" and e.props[1] in moving):
            return
        if kind == "Model":
            # Noise decides whether a place that says nothing is written, and whether half a turn has a minus.
            said = {p.props[0].decode(): p.props[4:] for x in e.elems if x.id == b"Properties70" for p in x.elems}
            places.extend(said.get("Lcl Translation", (0, 0, 0)))
            turns.extend(x + 360 if x < -179.99 else x for x in said.get("Lcl Rotation", (0, 0, 0)))
            places.extend(said.get("Lcl Scaling", (1, 1, 1)))
        if kind == "P" and depth == 3 and e.props[0].startswith(b"Lcl ") and parent is not None:
            return
        words = []
        for i, (t, v) in enumerate(zip(e.props_type, e.props)):
            t = chr(t)
            if t in "ild" + "fbc" and not isinstance(v, (int, float, bytes)):
                words.append("%s*" % t)
                if kind.endswith("Index") and kind != "PolygonVertexIndex":
                    continue
                v = numpy.array(v, "f8")
                table = {"Normals": ("NormalsIndex", 3), "Colors": ("ColorIndex", 4), "UV": ("UVIndex", 2)}.get(kind)
                width = 1
                if table and parent is not None:
                    index = [x for x in parent.elems if x.id == table[0].encode()]
                    if index:
                        width = table[1]
                        words[-1] += " %d" % (len(v) // width)
                        v = v.reshape(-1, width)[numpy.array(index[0].props[0], "i8")]
                arrays[0] += 1
                out["%s %s %d %s" % ("normals" if kind in {"Normals", "Tangents", "Binormals"} else "array", name, arrays[0], kind)] = items.values(v, w, width)
            elif t in "DF":
                words.append("D")
                numbers.append(v)
            elif t == "R":
                words.append("R%d" % len(v))
            elif t == "S":
                words.append(text(v))
            elif t == "L" and (depth == 1 and i == 0 or kind in {"C", "Node"}):
                words.append("#%d" % ids.setdefault(v, len(ids)))
            else:
                words.append(str(v[0] if isinstance(v, bytes) else int(v)))
        lines.append("%s%s %s" % (" " * depth, kind, ", ".join(words)))
        for x in e.elems:
            walk(x, depth + 1, e)

    for e in root.elems:
        walk(e, 0, None)
    out["words " + name] = items.text(lines)
    out["numbers " + name] = items.values(numbers, w)
    out["places " + name] = items.values(places, w, 6)
    out["turns " + name] = items.values(turns, w, 3)
    if moving:
        told_motion(root, text, out, w, name)


def told_motion(root, text, out, w, name):
    """Animation by what it moves: Blender goes through the bones of an action in any order, and gives strips
    of the same name the same numbers."""
    parts = {x.id: x.elems for x in root.elems}
    names = {e.props[0]: text(e.props[1]) for e in parts[b"Objects"]}
    curves = [e for e in parts[b"Objects"] if e.id.startswith(b"Animation")]
    links = iter([e.props for e in parts[b"Connections"] if e.props[1] in {c.props[0] for c in curves}])
    lines, rows, stack, i = [], [], "", 0

    def said(e):
        return {p.props[0].decode(): p.props[4:] for x in e.elems if x.id == b"Properties70" for p in x.elems}

    while i < len(curves):
        e = curves[i]
        i += 1
        if e.id == b"AnimationStack":
            stack = "%s %s" % (text(e.props[1]), sorted((k, v[0]) for k, v in said(e).items()))
        elif e.id == b"AnimationLayer":
            lines.append("%s %s" % (stack, text(e.props[1])))
            next(links)
        else:
            next(links)
            to = next(links)
            usual = said(e)
            had = {}
            while i < len(curves) and curves[i].id == b"AnimationCurve":
                had[next(links)[3].decode()] = {x.id: x.props[0] for x in curves[i].elems}
                i += 1
            for item, v in usual.items():
                key = "%s %s %s %s %s" % (stack, names[to[2]], to[3].decode(), text(e.props[1]), item)
                own = had.get(item)
                if own is None:
                    rows.append((key, [v[0]]))
                    continue
                key += " %d %s %s %s" % (own[b"KeyVer"], list(own[b"KeyAttrFlags"]), list(own[b"KeyAttrRefCount"]), " ".join(map(str, own[b"KeyTime"])))
                rows.append((key, [v[0], own[b"Default"], *own[b"KeyValueFloat"]]))
    rows.sort(key=lambda x: x[0])
    out["curves " + name] = items.text(lines + [x[0] for x in rows])
    for turn in (False, True):
        out[("turns of curves " if turn else "values ") + name] = items.values([v for k, own in rows if (" Lcl Rotation " in k) == turn for v in own], w)


def unpack(doc, views, data):
    """Views that are packed with meshopt get their elements behind the buffer, unpacked by Blender's reader."""
    from io_scene_gltf2.io.imp.gltf2_io_binary_meshopt import MeshoptDecoder
    for v in views:
        for name, x in v.get("extensions", {}).items():
            it = types.SimpleNamespace(data=types.SimpleNamespace(buffer_views=[types.SimpleNamespace(extensions={name: x})]), buffers={x["buffer"]: data})
            made = bytes(MeshoptDecoder.get_buffer_view(it, 0))
            # Rotations of objects are written with 16 bytes each, half of them never set. The extension allows 8.
            stride = 8 if x.get("filter") == "QUATERNION" else x["byteStride"]
            v["packed"] = " packed %s %s %s %d %d %s" % (name, x["mode"], x.get("filter"), x["count"], stride, "uri" in doc["buffers"][x["buffer"]] or x["buffer"] == 0)
            v["byteOffset"] = len(data)
            data += made
    # How long the plain buffer would be depends on the channels that share their numbers.
    return data, ["buffer %d %s" % (0 if "animations" in doc else b["byteLength"], json.dumps(b["extensions"])) for b in doc.get("buffers", ()) if "extensions" in b]


def told_gltf(folder, name, data, out, w):
    """Every name and number of the file in its order, with the numbers its accessors stand for in place
    of where they lie, and the pixels of its images in place of their bytes."""
    beside = b""
    if data[:4] == b"glTF":
        size = struct.unpack_from("<I", data, 12)[0]
        doc = json.loads(data[20:20 + size])
        beside = data[28 + size:]
    else:
        doc = json.loads(data)
        for b in doc.get("buffers", ()):
            if "uri" not in b:
                continue
            if b["uri"].startswith("data:"):
                beside = base64.b64decode(b["uri"].split(",")[1])
            else:
                with open(os.path.join(folder, urllib.parse.unquote(b["uri"])), "rb") as f:
                    beside = f.read()
    lines, numbers = [], []

    def walk(at, x):
        if isinstance(x, dict):
            for k, v in x.items():
                walk(at + "." + k, v)
        elif isinstance(x, list):
            lines.append("%s has %d" % (at, len(x)))
            for i, v in enumerate(x):
                walk("%s.%d" % (at, i), v)
        elif isinstance(x, (int, float)) and not isinstance(x, bool):
            lines.append(at)
            numbers.append(x)
        else:
            lines.append("%s = %s" % (at, json.dumps(x)))

    views = doc.pop("bufferViews", [])
    beside, more = unpack(doc, views, beside)
    lines.extend(more)
    accessors = doc.pop("accessors", [])
    doc.pop("buffers", None)
    del doc["asset"]["generator"]
    # Noise decides whether a place that says nothing is written, so all are.
    places = []
    for n in doc.get("nodes", ()):
        places += n.pop("translation", [0, 0, 0]) + n.pop("rotation", [0, 0, 0, 1]) + n.pop("scale", [1, 1, 1])
    out["places"] = items.values(places, w, 10)
    normals = set()
    for p in [p for m in doc.get("meshes", ()) for p in m["primitives"]]:
        normals.update(a["NORMAL"] for a in [p["attributes"], *p.get("targets", ())] if "NORMAL" in a)
    # Channels with the same numbers share them, which noise decides, so animations are told by channel.
    animations = doc.pop("animations", [])
    playing = sorted({s[k] for a in animations for s in a["samplers"] for k in ("input", "output")})
    # An armature that is left out still gets channels, of no node; readers skip those.
    for a in animations:
        a["channels"] = [c for c in a["channels"] if "node" in c["target"]]
    for s in doc.get("skins", ()):
        s["inverseBindMatrices"] -= sum(i < s["inverseBindMatrices"] for i in playing)
    walk("", doc)
    theirs = {accessors[i]["bufferView"] for i in playing}
    lines.append("views " + " ".join(str(v.get("target", 0)) + v.get("packed", "") for i, v in enumerate(views) if i not in theirs))

    def read(view, kind, count):
        got = numpy.frombuffer(beside, KINDS[kind], count, views[view]["byteOffset"])
        return got / 32767 if kind == 5122 else got

    for i, a in enumerate(animations):
        lines.append("animation %d %s %s" % (i, a["name"], json.dumps(a.get("extras"))))
        for k, c in enumerate(a["channels"]):
            s = a["samplers"][c["sampler"]]
            lines.append("channel %d.%d node %d %s %s" % (i, k, c["target"]["node"], c["target"]["path"], s["interpolation"]))
            for name in ("input", "output"):
                b = accessors[s[name]]
                lines.append("%s %d %s%s" % (name, b["componentType"], b.get("normalized", False), views[b["bufferView"]].get("packed", "")))
                width = WIDTHS[b["type"]]
                numbers.extend(b.get("min", []) + b.get("max", []))
                out["%s %d.%d" % (name, i, k)] = items.values(
                    read(b["bufferView"], b["componentType"], b["count"] * width).reshape(-1, width), w, width)
    for i, a in enumerate([a for i, a in enumerate(accessors) if i not in playing]):
        width = WIDTHS[a["type"]]
        v = numpy.zeros((a["count"], width), "f8")
        if "bufferView" in a:
            v = read(a["bufferView"], a["componentType"], a["count"] * width).reshape(-1, width)
        if "sparse" in a:
            s = a["sparse"]
            at = read(s["indices"]["bufferView"], s["indices"]["componentType"], s["count"])
            v[at] = read(s["values"]["bufferView"], a["componentType"], s["count"] * width).reshape(-1, width)
        lines.append("accessor %d %s %d %s %s %s" % (i, a["type"], a["componentType"], a.get("normalized", False),
                                                     "bufferView" in a, a.get("sparse", {}).get("count", 0)))
        numbers.extend(a.get("min", []) + a.get("max", []))
        out["%s %d" % ("normals" if i in normals else "accessor", i)] = items.values(v, w, width)
    for i, x in enumerate(doc.get("images", ())):
        if "bufferView" in x:
            v = views[x["bufferView"]]
            data = beside[v["byteOffset"]:v["byteOffset"] + v["byteLength"]]
        else:
            with open(os.path.join(folder, urllib.parse.unquote(x["uri"])), "rb") as f:
                data = f.read()
        if x["mimeType"] == "image/png":
            path = os.path.join(folder, "read-back.png")
            with open(path, "wb") as f:
                f.write(data)
            image = bpy.data.images.load(path)
            width, height = image.size
            pixels = numpy.empty(width * height * 4, "f4")
            image.pixels.foreach_get(pixels)
            out["pixels %d" % i] = items.values(numpy.flipud(pixels.reshape(height, width, 4)).reshape(-1, 4), w, 4)
            bpy.data.images.remove(image)
    out["words"] = items.text(lines)
    out["numbers"] = items.values(numbers, w)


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
