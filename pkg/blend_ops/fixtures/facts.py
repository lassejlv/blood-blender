# SPDX-License-Identifier: GPL-3.0-or-later
"""What Blender says a scene holds, under the names of the document in pkg/core.

As a script it writes the facts of one file: blender -b FILE -P facts.py -- OUT.json
"""
import glob
import json
import os
import re
import sys

import bpy
from mathutils import Color, Euler, Matrix, Quaternion, Vector

TOP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
KINDS = {"Object": "objects", "Mesh": "meshes", "Curve": "curves", "Light": "lights", "Camera": "cameras", "Material": "materials", "World": "worlds", "Collection": "collections", "Scene": "scenes", "GreasePencil": "grease_pencils"}
NAMES = {bpy.types.Object: "", bpy.types.Mesh: "Mesh/", bpy.types.Curve: "Curve/", bpy.types.Light: "Light/", bpy.types.Camera: "Camera/", bpy.types.Material: "Material/",
         bpy.types.World: "World/", bpy.types.Collection: "Collection/", bpy.types.Scene: "Scene/", bpy.types.GreasePencil: "GreasePencil/", bpy.types.MovieClip: "MovieClip/", bpy.types.Mask: "Mask/", bpy.types.Annotation: "Annotation/", bpy.types.Image: "Image/"}


def table():
    """The properties fields.blood knows, by struct."""
    text = open(os.path.join(TOP, "pkg", "blend_ops", "fields.blood")).read()
    text += open(os.path.join(TOP, "pkg", "blend_ops", "grease_pencil.blood")).read()
    text += open(os.path.join(TOP, "pkg", "blend_ops", "clip_fields.blood")).read()
    return {name: re.findall(r'Field \{ id: "(\w+)"', body) for name, body in re.findall(r"^priv const (\w+): \[Field; \d+\] = \[\n(.*?)^\]", text, flags=re.S | re.M)}


TABLE = table()


def plain(v):
    if isinstance(v, bpy.types.ID):
        return next((n + v.name for t, n in NAMES.items() if isinstance(v, t)), None)
    if isinstance(v, (Vector, Euler, Quaternion, Color, bpy.types.bpy_prop_array)):
        return [plain(x) for x in v]
    if isinstance(v, Matrix):
        return [[plain(x) for x in row] for row in v]
    if isinstance(v, float):
        return float("%.9g" % v)
    return v


def props(x, name):
    return {p: plain(getattr(x, p)) for p in TABLE[name] if hasattr(x, p) and p != "node_tree"}


def custom(x):
    out = {}
    for k in x.keys():
        v = x[k]
        out[k] = v.to_dict() if hasattr(v, "to_dict") else v.to_list() if hasattr(v, "to_list") else plain(v)
    return out


def attribute(a):
    if a.data_type == "BYTE_COLOR":
        return [[round(255 * x) for x in d.color_srgb] for d in a.data]
    return [plain(getattr(d, next(n for n in ("vector", "color", "value") if hasattr(d, n)))) for d in a.data]


def layer(l):
    todo, below = list(l.layer_collection.children), []
    while todo:
        c = todo.pop(0)
        below.append({"collection": "Collection/" + c.collection.name, **{p: getattr(c, p) for p in TABLE["LAYER_COLLECTION"] if p != "collection"}})
        todo += c.children
    return {**props(l, "VIEW_LAYER"), "active": l.objects.active.name if l.objects.active else None, "selected": sorted(o.name for o in l.objects if o.select_get(view_layer=l)),
            "hidden": sorted(o.name for o in l.objects if o.hide_get(view_layer=l)), "objects": sorted(o.name for o in l.objects), "collections": sorted(below, key=lambda c: c["collection"]),
            "active_collection": l.active_layer_collection.collection.name if l.active_layer_collection != l.layer_collection else ""}


def node(n):
    return {"name": n.name, "parent_group": n.parent_group.name if n.parent_group else "", **props(n, "GREASE_PENCIL_NODE")}


def pencil(gp):
    drawings, number = [], {}
    layers = []
    for l in gp.layers:
        frames = []
        for f in l.frames:
            key = f.drawing.as_pointer()
            if key not in number:
                number[key] = len(drawings)
                drawings.append(f.drawing)
            frames.append({"frame_number": f.frame_number, "drawing": number[key], "select": f.select, "keyframe_type": f.keyframe_type})
        layers.append({**node(l), **props(l, "GREASE_PENCIL_DATA_LAYER"), **props(l, "GREASE_PENCIL_LAYER_FLAGS"), **{k: plain(getattr(l, k)) for k in ("tint_color", "tint_factor", "radius_offset", "pass_index", "parent_bone", "viewlayer_render")},
                       "mask_layers": [{"name": m.name, "hide": m.hide, "invert": m.invert} for m in l.mask_layers], "frames": frames})
    return {**props(gp, "GREASE_PENCIL_DATA"), "layers": layers, "layer_groups": sorted(({**node(g), **props(g, "GREASE_PENCIL_GROUP")} for g in gp.layer_groups), key=lambda g: g["name"]),
            "active_layer": gp.layers.active.name if gp.layers.active else "", "materials": [m.name if m else None for m in gp.materials],
            "drawings": [{"offsets": [o.value for o in d.curve_offsets] or [0], "attributes": {a.name: [a.domain, attribute(a)] for a in d.attributes}} for d in drawings]}


def facts():
    out = {}
    for kind, blocks in KINDS.items():
        for x in getattr(bpy.data, blocks):
            f = {}
            if x.library:
                continue
            if kind == "Object":
                f = props(x, "OBJECT")
                f["light_linking"] = {k: plain(getattr(x.light_linking, k)) for k in ("receiver_collection", "blocker_collection")}
                f["matrix_world"] = plain(x.matrix_world)
                f["slots"] = [{"link": s.link, "material": s.material.name if s.material else None} for s in x.material_slots]
                f["modifiers"] = [{"name": m.name, "type": m.type, **props(m, "MODIFIER"), **(props(m, "M_" + m.type) if "M_" + m.type in TABLE else {})} for m in x.modifiers]
            elif kind == "Mesh":
                f = props(x, "MESH")
                f["attributes"] = {a.name: [a.domain, attribute(a)] for a in x.attributes if a.data_type != "STRING"}
                f["faces"] = [list(p.vertices) for p in x.polygons]
                f["materials"] = [m.name if m else None for m in x.materials]
                f["active_uv"] = x.uv_layers.active.name if x.uv_layers.active else ""
            elif kind == "Curve":
                f = {**props(x, "CURVE"), "materials": [m.name if m else None for m in x.materials]}
                if x.rna_type.identifier == "TextCurve":
                    f["text"] = {**props(x, "TEXT_SETTINGS"), "body": x.body}
                else:
                    f["splines"] = [{**props(s, "SPLINE"), "points": [plain(p.co) for p in s.points], "bezier_points": [[plain(b.handle_left), plain(b.co), plain(b.handle_right), b.handle_left_type, b.handle_right_type] for b in s.bezier_points]} for s in x.splines]
            elif kind == "Camera":
                f = {**props(x, "CAMERA"), "dof": props(x.dof, "DEPTH_OF_FIELD")}
            elif kind == "Scene":
                f = {**props(x, "SCENE"), "render": props(x.render, "RENDER_SETTINGS"), "unit_settings": props(x.unit_settings, "UNIT_SETTINGS"), "tool_settings": props(x.tool_settings, "TOOL_SETTINGS"),
                     "cursor": props(x.cursor, "CURSOR"), "timeline_markers": [props(m, "TIMELINE_MARKER") for m in x.timeline_markers], "view_layers": [layer(l) for l in x.view_layers],
                     "collection": {"objects": sorted(o.name for o in x.collection.objects), "children": sorted(c.name for c in x.collection.children)}}
            elif kind == "Collection":
                f = {**props(x, "COLLECTION"), "objects": sorted(o.name for o in x.objects), "children": sorted(c.name for c in x.children)}
            elif kind == "GreasePencil":
                f = pencil(x)
            else:
                f = props(x, kind.upper())
                if kind == "Material" and x.is_grease_pencil:
                    f["is_grease_pencil"], f["grease_pencil"] = True, props(x.grease_pencil, "GREASE_PENCIL_MATERIAL")
            f["use_fake_user"] = x.use_fake_user
            f["custom"] = custom(x)
            out[kind + "/" + x.name] = f
    return out


if __name__ == "__main__":
    bpy.context.view_layer.update()
    with open(sys.argv[sys.argv.index("--") + 1], "w") as out:
        out.write("{" + ",\n".join(json.dumps(k) + ":" + json.dumps(v, separators=(",", ":")) for k, v in facts().items()) + "}\n")
    print("FACTS", len(facts()))
