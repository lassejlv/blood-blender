# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes what Blender holds as JSON in the shape of formats.Scene, so that the tests of pkg/formats
can compare with it (see check_tests.blood). Import it from a script that runs inside Blender:

    ~/blender/blender --background --factory-startup --python pkg/formats/testdata/obj/make.py
"""
import base64
import hashlib
import json
import math
import os

import bpy
import numpy as np


def num(x):
    x = float(x)
    if math.isnan(x):
        return "nan"
    if math.isinf(x):
        return "inf" if x > 0 else "-inf"
    x = float("%.9g" % x)
    return int(x) if x == int(x) and abs(x) < 1e9 and not (x == 0 and math.copysign(1, x) < 0) else x


def nums(xs):
    return [num(x) for x in xs]


def flat(items, prop, width, kind=np.float32):
    out = np.zeros(len(items) * width, dtype=kind)
    if len(items):
        items.foreach_get(prop, out)
    return [num(x) for x in out] if kind == np.float32 else out.tolist()


def matrix(m):
    return [num(m[r][c]) for c in range(len(m[0])) for r in range(len(m))]


def is_unit(m):
    return all(abs(m[r][c] - (r == c)) < 1e-7 for r in range(4) for c in range(4))


ATTRIBUTES = {
    "FLOAT": ("Float", "value", 1, np.float32),
    "FLOAT2": ("Vec2", "vector", 2, np.float32),
    "FLOAT_VECTOR": ("Vec3", "vector", 3, np.float32),
    "FLOAT_COLOR": ("Color", "color", 4, np.float32),
    "FLOAT4": ("Color", "vector", 4, np.float32),
    "QUATERNION": ("Quat", "value", 4, np.float32),
    "INT": ("Int", "value", 1, np.int32),
    "INT8": ("Int8", "value", 1, np.int32),
    "INT32_2D": ("Int2", "value", 2, np.int32),
    "INT16_2D": ("Int2", "value", 2, np.int32),
    "BOOLEAN": ("Bool", "value", 1, bool),
}


def attributes(owner, skip):
    out = []
    for a in owner.attributes:
        if a.name.startswith(".") or a.name in skip:
            continue
        entry = {"name": a.name, "domain": a.domain}
        if a.data_type == "BYTE_COLOR":
            srgb = np.zeros(len(a.data) * 4, dtype=np.float32)
            a.data.foreach_get("color_srgb", srgb)
            b = np.rint(srgb * 255).astype(np.uint32).reshape(-1, 4)
            entry["kind"] = "ByteColor"
            entry["values"] = (b[:, 0] | b[:, 1] << 8 | b[:, 2] << 16 | b[:, 3] << 24).tolist()
        elif a.data_type in ATTRIBUTES:
            kind, prop, width, dtype = ATTRIBUTES[a.data_type]
            entry["kind"] = kind
            entry["values"] = flat(a.data, prop, width, dtype)
        else:
            continue
        out.append(entry)
    return out


class Dump:
    def __init__(self):
        self.lists = {k: [] for k in ("meshes", "curves", "points", "cameras", "lights", "skeletons")}
        self.found = {}
        self.materials = list(bpy.data.materials)
        self.images = [i for i in bpy.data.images if i.source != "VIEWER" and i.type != "RENDER_RESULT"]

    def slots(self, data):
        return [self.materials.index(m) if m else None for m in data.materials]

    def put(self, group, data, make):
        key = (group, data.name)
        if key not in self.found:
            self.found[key] = len(self.lists[group])
            self.lists[group].append(None)
            self.lists[group][self.found[key]] = make(data)
        return self.found[key]

    def mesh(self, m, obj=None):
        skip = {"position", "material_index", "sharp_face", "sharp_edge", "custom_normal"}
        out = {
            "name": m.name,
            "positions": flat(m.vertices, "co", 3),
            "edges": flat(m.edges, "vertices", 2, np.int32),
            "face_offsets": flat(m.polygons, "loop_start", 1, np.int32) + [len(m.loops)] if len(m.polygons) else [],
            "corner_verts": flat(m.loops, "vertex_index", 1, np.int32),
            "corner_edges": flat(m.loops, "edge_index", 1, np.int32),
            "materials": self.slots(m),
            "attributes": attributes(m, skip),
            "active_uv": m.uv_layers.active.name if m.uv_layers.active else "",
            "active_color": m.color_attributes.active_color.name if m.color_attributes.active_color else "",
        }
        index = flat(m.polygons, "material_index", 1, np.int32)
        if any(index):
            out["material_index"] = index
        smooth = flat(m.polygons, "use_smooth", 1, bool)
        if not all(smooth):
            out["sharp_faces"] = [not s for s in smooth]
        sharp = flat(m.edges, "use_edge_sharp", 1, bool)
        if any(sharp):
            out["sharp_edges"] = sharp
        if m.has_custom_normals:
            out["corner_normals"] = flat(m.corner_normals, "vector", 3)
            # As Blender keeps them, which the vectors above do not give back exactly.
            out["corner_fans"] = flat(m.attributes["custom_normal"].data, "value", 2, np.int32)
        if m.shape_keys:
            keys = m.shape_keys.key_blocks
            out["positions"] = flat(keys[0].points, "co", 3)
            out["shapes"] = [
                {"name": k.name, "positions": flat(k.points, "co", 3), "value": num(k.value),
                 "min": num(k.slider_min), "max": num(k.slider_max), "group": k.vertex_group}
                for k in keys[1:]
            ]
        if obj is not None and len(obj.vertex_groups):
            out["groups"] = [g.name for g in obj.vertex_groups]
            offsets, weights = [0], []
            for v in m.vertices:
                for g in v.groups:
                    weights += [g.group, num(g.weight)]
                offsets.append(len(weights) // 2)
            if weights:
                out["weight_offsets"] = offsets
                out["weights"] = weights
        variants = getattr(m, "gltf2_variant_mesh_data", None)
        if variants:
            out["variants"] = [[v.material_slot_index, x.variant.variant_idx, self.materials.index(v.material) if v.material else None]
                               for v in variants for x in v.variants]
        return self.owned(out, m)

    @staticmethod
    def owned(out, thing):
        """Custom properties, when there are any."""
        props = custom(thing)
        if props:
            out["props"] = props
        return out

    def curves(self, c):
        """A legacy curve object."""
        out = {k: [] for k in ("kinds", "cyclic", "positions", "handles_left", "handles_right", "handle_types_left",
                               "handle_types_right", "radii", "tilts", "nurbs_weights", "orders", "knots",
                               "material_index")}
        out["name"] = c.name
        out["offsets"] = [0]
        names = {"POLY": "Poly", "BEZIER": "Bezier", "NURBS": "Nurbs"}
        handles = {"FREE": "Free", "AUTO": "Auto", "VECTOR": "Vector", "ALIGNED": "Aligned"}
        for s in c.splines:
            points = s.bezier_points if s.type == "BEZIER" else s.points
            out["kinds"].append(names[s.type])
            out["cyclic"].append(s.use_cyclic_u)
            out["orders"].append(s.order_u)
            knots = (1 if s.use_endpoint_u else 0) + (2 if s.use_bezier_u else 0)
            out["knots"].append(["Normal", "Endpoint", "Bezier", "EndpointBezier"][knots])
            out["material_index"].append(s.material_index)
            for p in points:
                out["positions"] += nums(p.co[:3])
                out["radii"].append(num(p.radius))
                out["tilts"].append(num(p.tilt))
                if s.type == "BEZIER":
                    out["handles_left"] += nums(p.handle_left)
                    out["handles_right"] += nums(p.handle_right)
                    out["handle_types_left"].append(handles[p.handle_left_type])
                    out["handle_types_right"].append(handles[p.handle_right_type])
                    out["nurbs_weights"].append(1)
                else:
                    out["handles_left"] += nums(p.co[:3])
                    out["handles_right"] += nums(p.co[:3])
                    out["handle_types_left"].append("Free")
                    out["handle_types_right"].append("Free")
                    out["nurbs_weights"].append(num(p.co[3]))
            out["offsets"].append(len(out["radii"]))
        out["materials"] = self.slots(c)
        out["resolution"] = c.resolution_u
        out["flat"] = c.dimensions == "2D"
        out["bevel_depth"] = num(c.bevel_depth)
        return out

    def hair(self, c):
        """The newer Curves data-block."""
        kinds = ["CatmullRom", "Poly", "Bezier", "Nurbs"]
        out = {"name": c.name, "materials": self.slots(c)}
        out["offsets"] = flat(c.curves, "first_point_index", 1, np.int32) + [len(c.points)]
        out["positions"] = flat(c.points, "position", 3)
        named = {a.name: a for a in c.attributes}
        get = lambda n, p, w, t, d: flat(named[n].data, p, w, t) if n in named else d
        out["kinds"] = [kinds[k] for k in get("curve_type", "value", 1, np.int32, [0] * len(c.curves))]
        out["cyclic"] = get("cyclic", "value", 1, bool, [False] * len(c.curves))
        out["radii"] = get("radius", "value", 1, np.float32, [])
        out["nurbs_weights"] = get("nurbs_weight", "value", 1, np.float32, [])
        out["orders"] = get("nurbs_order", "value", 1, np.int32, [])
        modes = ["Normal", "Endpoint", "Bezier", "EndpointBezier", "Custom"]
        out["knots"] = [modes[k] for k in get("knots_mode", "value", 1, np.int32, [])]
        types = ["Free", "Auto", "Vector", "Aligned"]
        for side in ("left", "right"):
            out["handles_" + side] = get("handle_" + side, "vector", 3, np.float32, [])
            out["handle_types_" + side] = [types[k] for k in get("handle_type_" + side, "value", 1, np.int32, [])]
        skip = {"position", "curve_type", "cyclic", "radius", "nurbs_weight", "nurbs_order", "knots_mode", "resolution",
                "handle_left", "handle_right", "handle_type_left", "handle_type_right"}
        out["attributes"] = attributes(c, skip)
        return out

    def cloud(self, p):
        named = {a.name: a for a in p.attributes}
        return {
            "name": p.name,
            "positions": flat(named["position"].data, "vector", 3),
            "radii": flat(named["radius"].data, "value", 1) if "radius" in named else [],
            "attributes": attributes(p, {"position", "radius"}),
            "materials": self.slots(p),
        }

    def camera(self, c):
        return self.owned({
            "name": c.name, "kind": {"PERSP": "Perspective", "ORTHO": "Orthographic"}.get(c.type, "Panoramic"),
            "lens": num(c.lens), "sensor_width": num(c.sensor_width), "sensor_height": num(c.sensor_height),
            "sensor_fit": c.sensor_fit.capitalize(), "shift_x": num(c.shift_x), "shift_y": num(c.shift_y),
            "clip_start": num(c.clip_start), "clip_end": num(c.clip_end), "ortho_scale": num(c.ortho_scale),
            "use_dof": c.dof.use_dof, "focus_distance": num(c.dof.focus_distance), "fstop": num(c.dof.aperture_fstop),
        }, c)

    def light(self, l):
        out = {"name": l.name, "kind": l.type.capitalize(), "color": nums(l.color), "energy": num(l.energy),
               "exposure": num(l.exposure), "shadow": l.use_shadow}
        if l.type in {"POINT", "SPOT"}:
            out["radius"] = num(l.shadow_soft_size)
        if l.type == "SPOT":
            out["spot_size"] = num(l.spot_size)
            out["spot_blend"] = num(l.spot_blend)
        if l.type == "AREA":
            out["shape"] = l.shape.capitalize()
            out["size"] = num(l.size)
            out["size_y"] = num(l.size_y)
        if l.type == "SUN":
            out["angle"] = num(l.angle)
        return self.owned(out, l)

    def skeleton(self, a, obj):
        names = [b.name for b in a.bones]
        out = []
        for b in a.bones:
            p = obj.pose.bones[b.name]
            bone = {
                "name": b.name, "parent": names.index(b.parent.name) if b.parent else None,
                "rest": matrix(b.matrix_local), "length": num(b.length), "connected": b.use_connect,
                "deform": b.use_deform, "translation": nums(p.location), "scale": nums(p.scale),
            }
            self.turn(bone, p)
            out.append(self.owned(bone, p))
        return {"name": a.name, "bones": out}

    @staticmethod
    def turn(out, thing):
        if thing.rotation_mode == "QUATERNION":
            q = thing.rotation_quaternion
        elif thing.rotation_mode == "AXIS_ANGLE":
            q = thing.matrix_basis.to_quaternion()
        else:
            out["euler"] = nums(thing.rotation_euler)
            out["order"] = thing.rotation_mode.capitalize()
            q = thing.rotation_euler.to_quaternion()
        out["rotation"] = nums((q.x, q.y, q.z, q.w))

    def node(self, o, objects):
        out = {"name": o.name, "world": matrix(o.matrix_world), "visible": not o.hide_viewport and o.name in bpy.context.view_layer.objects and not o.hide_get(),
               "selected": o.select_get(), "translation": nums(o.location), "scale": nums(o.scale)}
        self.turn(out, o)
        if o.parent:
            out["parent"] = objects.index(o.parent)
            if o.parent_type == "BONE":
                out["parent_bone"] = [b.name for b in o.parent.data.bones].index(o.parent_bone)
        if not is_unit(o.matrix_parent_inverse):
            out["offset"] = matrix(o.matrix_parent_inverse)
        if o.type == "MESH":
            out["data"] = ["Mesh", self.put("meshes", o.data, lambda d: self.mesh(d, o))]
        elif o.type == "CURVE":
            out["data"] = ["Curves", self.put("curves", o.data, self.curves)]
        elif o.type == "CURVES":
            out["data"] = ["Curves", self.put("curves", o.data, self.hair)]
        elif o.type == "POINTCLOUD":
            out["data"] = ["Points", self.put("points", o.data, self.cloud)]
        elif o.type == "CAMERA":
            out["data"] = ["Camera", self.put("cameras", o.data, self.camera)]
        elif o.type == "LIGHT":
            out["data"] = ["Light", self.put("lights", o.data, self.light)]
        elif o.type == "ARMATURE":
            out["data"] = ["Skeleton", self.put("skeletons", o.data, lambda d: self.skeleton(d, o))]
        for m in o.modifiers:
            if m.type == "ARMATURE" and m.object:
                out["armature"] = objects.index(m.object)
        users = [c for c in o.users_collection if c != bpy.context.scene.collection]
        if users:
            out["collection"] = collection_path(users[0])
        props = custom(o)
        if props:
            out["props"] = props
        return out

    INPUTS = {
        "Base Color": ("base_color", "BaseColor"), "Metallic": ("metallic", "Metallic"),
        "Roughness": ("roughness", "Roughness"), "IOR": ("ior", "Ior"), "Alpha": ("alpha", "Alpha"),
        "Normal": (None, "Normal"), "Diffuse Roughness": ("diffuse_roughness", None),
        "Subsurface Weight": ("subsurface", "Subsurface"), "Subsurface Radius": ("subsurface_radius", None),
        "Subsurface Scale": ("subsurface_scale", None),
        "Subsurface Anisotropy": ("subsurface_anisotropy", None), "Specular IOR Level": ("specular", "Specular"),
        "Specular Tint": ("specular_tint", "SpecularTint"), "Anisotropic": ("anisotropic", "Anisotropic"),
        "Anisotropic Rotation": ("anisotropic_rotation", "AnisotropicRotation"),
        "Transmission Weight": ("transmission", "Transmission"),
        "Transmission Dispersion Scale": ("dispersion", None), "Transmission Dispersion Abbe Number": ("abbe", None),
        "Coat Weight": ("coat", "Coat"),
        "Coat Roughness": ("coat_roughness", "CoatRoughness"), "Coat IOR": ("coat_ior", None),
        "Coat Tint": ("coat_tint", "CoatTint"), "Coat Normal": (None, "CoatNormal"), "Sheen Weight": ("sheen", "Sheen"),
        "Sheen Roughness": ("sheen_roughness", "SheenRoughness"), "Sheen Tint": ("sheen_tint", "SheenTint"),
        "Emission Color": ("emission", "Emission"), "Emission Strength": ("emission_strength", "EmissionStrength"),
        "Thin Film Thickness": ("thin_film_thickness", "ThinFilmThickness"),
        "Thin Film IOR": ("thin_film_ior", "ThinFilmIor"),
    }

    def material(self, m):
        out = {"name": m.name, "double_sided": not m.use_backface_culling, "textures": [], "principled": False}
        self.owned(out, m)
        node = None
        for n in m.node_tree.nodes if m.node_tree else []:
            if n.type == "OUTPUT_MATERIAL" and n.is_active_output and n.inputs[0].is_linked:
                node = self.shader(n.inputs[0].links[0].from_node)
        if node is None:
            out.update(base_color=nums(m.diffuse_color[:3]), alpha=num(m.diffuse_color[3]),
                       metallic=num(m.metallic), roughness=num(m.roughness), specular=num(m.specular_intensity))
            self.unlit(out, m)
            return out
        out["principled"] = True
        for name, (field, use) in self.INPUTS.items():
            s = node.inputs[name]
            if field:
                v = s.default_value
                out[field] = nums(v[:3]) if hasattr(v, "__len__") else num(v)
            if use and s.is_linked:
                self.texture(out, use, s.links[0], "Color")
        self.gltf(out, m, node)
        return out

    def unlit(self, out, m):
        """An emission shader without a Principled BSDF."""
        for n in m.node_tree.nodes if m.node_tree else []:
            if n.type == "EMISSION":
                out["unlit"] = True
                if n.inputs["Color"].is_linked:
                    self.texture(out, "BaseColor", n.inputs["Color"].links[0], "Color")
            elif n.type == "MIX_SHADER" and n.inputs[0].is_linked and n.inputs[0].links[0].from_node.type != "LIGHT_PATH":
                self.texture(out, "Alpha", n.inputs[0].links[0], "Color")

    def gltf(self, out, m, node):
        """What the glTF add-on keeps outside of the Principled BSDF."""
        for n in m.node_tree.nodes:
            if n.type == "GROUP" and n.node_tree and n.node_tree.name.startswith("glTF Material Output"):
                for name, field, use in (("Occlusion", None, "Occlusion"), ("Thickness", "thickness", "Thickness"),
                                         ("Dispersion", "gltf_dispersion", None),
                                         ("Iridescence Factor", "iridescence", "Iridescence"),
                                         ("Iridescence Thickness Minimum", "thin_film_thickness_min", None)):
                    s = n.inputs.get(name)
                    if s is None:
                        continue
                    if s.is_linked and s.links[0].from_node.type == "VALUE":
                        out[field] = num(s.links[0].from_socket.default_value)
                    elif s.is_linked and use:
                        self.texture(out, use, s.links[0], "Color")
                    elif field:
                        out[field] = num(s.default_value)
            elif n.type == "VOLUME_ABSORPTION":
                out["attenuation_color"] = nums(n.inputs[0].default_value[:3])
                d = n.inputs[1].default_value
                out["attenuation_distance"] = num(1 / d if d else math.inf)

    def shader(self, n):
        if n.type == "BSDF_PRINCIPLED":
            return n
        for s in n.inputs:
            if s.type == "SHADER" and s.is_linked:
                found = self.shader(s.links[0].from_node)
                if found:
                    return found
        return None

    def texture(self, out, use, link, channel, factor=None):
        n = link.from_node
        if n.type == "NORMAL_MAP" and use == "CoatNormal":
            if n.inputs["Color"].is_linked:
                self.texture(out, use, n.inputs["Color"].links[0], channel, [num(n.inputs["Strength"].default_value)] * 4)
        elif n.type == "NORMAL_MAP":
            out["normal_strength"] = num(n.inputs["Strength"].default_value)
            if n.inputs["Color"].is_linked:
                self.texture(out, use, n.inputs["Color"].links[0], channel, factor)
        elif n.type == "SEPARATE_COLOR":
            if n.inputs[0].is_linked:
                self.texture(out, use, n.inputs[0].links[0], link.from_socket.name, factor)
        elif n.type in {"ATTRIBUTE", "VERTEX_COLOR"}:
            out["vertex_color"] = n.attribute_name if n.type == "ATTRIBUTE" else n.layer_name
            if use == "BaseColor" and not any(t["input"] == use for t in out["textures"]):
                out["base_color"] = (factor or [1, 1, 1])[:3]
            elif use == "Alpha" and not any(t["input"] == use for t in out["textures"]):
                out["alpha"] = (factor or [1])[0]
        elif n.type == "SEPXYZ":
            if n.inputs[0].is_linked:
                channel = {"X": "Red", "Y": "Green", "Z": "Blue"}[link.from_socket.name]
                self.texture(out, use, n.inputs[0].links[0], channel, factor)
        elif n.type == "VECT_MATH":
            if n.inputs[0].is_linked:
                self.texture(out, use, n.inputs[0].links[0], channel, factor)
        elif n.type == "MATH" and n.operation == "SUBTRACT" and n.inputs[1].is_linked:
            out["alpha_mode"] = "Mask"
            self.texture(out, use, n.inputs[1].links[0], channel, factor)
        elif n.type == "MATH" and n.operation == "LESS_THAN" and n.inputs[0].is_linked:
            out["alpha_cutoff"] = num(n.inputs[1].default_value)
            self.texture(out, use, n.inputs[0].links[0], channel, factor)
        elif n.type == "MATH" and n.operation == "DIVIDE" and n.inputs[0].is_linked:
            # Anisotropy: (atan2(y, x) + turn) / 2 pi.
            add = n.inputs[0].links[0].from_node
            turn = [num(add.inputs[1].default_value / n.inputs[1].default_value)] * 4
            atan = add.inputs[0].links[0].from_node
            self.texture(out, use, atan.inputs[0].links[0], channel, turn)
            out["textures"][-1]["channel"] = "Color"
        elif n.type == "MIX" and n.data_type == "RGBA" and n.blend_type == "MIX" and use == "Occlusion":
            self.texture(out, use, n.inputs[7].links[0], channel, [num(n.inputs[0].default_value)] * 4)
        elif n.type == "MIX" and n.data_type == "FLOAT" and use == "ThinFilmThickness":
            for i, field in ((2, "thin_film_thickness_min"), (3, "thin_film_thickness")):
                s = n.inputs[i]
                out[field] = num(s.links[0].from_socket.default_value if s.is_linked else s.default_value)
            self.texture(out, use, n.inputs[0].links[0], channel, factor)
        elif n.type == "MATH" and n.operation == "MULTIPLY":
            value = [num(s.default_value) for s in n.inputs[:2] if not s.is_linked]
            for s in n.inputs[:2]:
                if s.is_linked:
                    self.texture(out, use, s.links[0], channel, value * 4 if value else factor)
        elif n.type == "MIX" and n.data_type == "RGBA" and n.blend_type == "MULTIPLY":
            value = [nums(n.inputs[i].default_value) for i in (6, 7) if not n.inputs[i].is_linked]
            for i in (6, 7):
                if n.inputs[i].is_linked:
                    self.texture(out, use, n.inputs[i].links[0], channel, value[0] if value else factor)
        elif n.type == "TEX_IMAGE" and n.image:
            if link.from_socket.name == "Alpha":
                channel = "Alpha"
            wrap = {"REPEAT": "Repeat", "EXTEND": "Extend", "CLIP": "Clip", "MIRROR": "Mirror"}[n.extension]
            t = {"input": use, "image": self.images.index(n.image), "channel": channel, "wrap_x": wrap, "wrap_y": wrap,
                 "nearest": n.interpolation == "Closest", "projection": n.projection.capitalize()}
            if factor:
                t["factor"] = factor
            v = n.inputs["Vector"]
            while v.is_linked:
                up = v.links[0].from_node
                if up.type == "MAPPING":
                    t["location"] = nums(up.inputs["Location"].default_value)
                    t["rotation"] = nums(up.inputs["Rotation"].default_value)
                    t["scale"] = nums(up.inputs["Scale"].default_value)
                elif up.type == "UVMAP":
                    t["uv"] = up.uv_map
                elif up.type == "COMBXYZ":
                    # Another wrap for each direction: WRAP, PINGPONG or none in front of an extended image.
                    for i, side in enumerate(("wrap_x", "wrap_y")):
                        x = up.inputs[i].links[0].from_node
                        t[side] = {"WRAP": "Repeat", "PINGPONG": "Mirror"}.get(getattr(x, "operation", ""), "Extend")
                        if x.type == "MATH":
                            x = x.inputs[0].links[0].from_node
                    v = x.inputs[0]
                    continue
                if not up.inputs or up.inputs[0].type != "VECTOR":
                    break
                v = up.inputs[0]
            out["textures"].append(t)

    def image(self, i):
        out = {"name": i.name, "path": i.filepath.replace("\\", "/"), "raw": i.colorspace_settings.name == "Non-Color"}
        if i.packed_file:
            out["packed"] = [i.packed_file.size, hashlib.sha256(i.packed_file.data).hexdigest()]
            if 0 < i.size[0] * i.size[1] < 5000 and i.channels == 4:
                # The pixels from the top, for images that were encoded again.
                px = np.rint(np.array(i.pixels[:]) * 255).astype(np.uint8).reshape(i.size[1], -1)[::-1]
                out["packed"].append(hashlib.sha256(px.tobytes()).hexdigest())
        return out

    PATHS = {
        "location": "Location", "rotation_quaternion": "Quaternion", "rotation_euler": "Euler", "scale": "Scale",
        "value": "Value", "lens": "Lens", "ortho_scale": "OrthoScale", "clip_start": "ClipStart", "clip_end": "ClipEnd",
        "dof.focus_distance": "FocusDistance", "dof.aperture_fstop": "Fstop", "color": "Color", "energy": "Energy",
        "spot_size": "SpotSize", "spot_blend": "SpotBlend", "shadow_soft_size": "Radius",
    }

    def clips(self, objects):
        owners = []
        for i, o in enumerate(objects):
            owners.append((o, ["Node", i]))
            if o.type == "CAMERA":
                owners.append((o.data, ["Camera", self.found["cameras", o.data.name]]))
            elif o.type == "LIGHT":
                owners.append((o.data, ["Light", self.found["lights", o.data.name]]))
            elif o.type == "MESH" and o.data.shape_keys:
                owners.append((o.data.shape_keys, ["Shape", self.found["meshes", o.data.name]]))
        for i, m in enumerate(self.materials):
            if m.node_tree:
                owners.append((m.node_tree, ["Material", i]))
        clips, seen = {}, set()
        for owner, target in owners:
            ad = owner.animation_data
            if not ad or owner.as_pointer() in seen:
                continue
            seen.add(owner.as_pointer())
            uses = [(ad.action, ad.action_slot)] if ad.action else []
            uses += [(s.action, s.action_slot) for t in ad.nla_tracks for s in t.strips if s.action]
            for action, slot in uses:
                clip = clips.setdefault(action.name, {"name": action.name, "frame_start": num(action.frame_range[0]),
                                                      "frame_end": num(action.frame_range[1]), "channels": []})
                for layer in action.layers:
                    for strip in layer.strips:
                        bag = strip.channelbag(slot)
                        for f in bag.fcurves if bag else []:
                            c = self.channel(owner, target, f)
                            if c and c not in clip["channels"]:
                                clip["channels"].append(c)
        return list(clips.values())

    def channel(self, owner, target, f):
        path, where = f.data_path, list(target)
        if path.startswith('pose.bones["'):
            name, path = path[12:].split('"].', 1)
            bones = [b.name for b in owner.data.bones]
            if name not in bones:
                return None
            where = ["Bone", target[1], bones.index(name)]
        elif path.startswith('key_blocks["'):
            name, path = path[12:].split('"].', 1)
            where = ["Shape", target[1], owner.key_blocks.find(name) - 1]
        name = self.PATHS.get(path)
        if target[0] == "Material":
            name = self.socket_path(owner, path)
        if name is None:
            return None
        keys = []
        for k in f.keyframe_points:
            kind = {"CONSTANT": 0, "LINEAR": 1}.get(k.interpolation, 2)
            keys += [num(k.co[0]), num(k.co[1]), kind] + nums(k.handle_left) + nums(k.handle_right)
        return {"target": where, "path": name, "index": f.array_index, "keys": keys}

    @staticmethod
    def socket_path(tree, path):
        """The input of the material that a socket of a node leads to."""
        names = {"Base Color": "BaseColor", "Alpha": "Alpha", "Metallic": "Metallic", "Roughness": "Roughness",
                 "Emission Color": "Emission", "Emission Strength": "EmissionStrength"}
        s = tree.path_resolve(path[:path.rindex(".")])
        while s.node.type != "BSDF_PRINCIPLED":
            if not s.node.outputs or not any(o.is_linked for o in s.node.outputs):
                return None
            s = next(o for o in s.node.outputs if o.is_linked).links[0].to_socket
        return names.get(s.name)

    def scene(self, objects=None):
        s = bpy.context.scene
        bpy.context.view_layer.update()
        if not objects:
            # The order in which exporters meet them.
            graph = bpy.context.evaluated_depsgraph_get()
            objects = [bpy.data.objects[o.name] for o in graph.objects]
            objects += [o for o in s.objects if o not in objects]
        nodes = [self.node(o, objects) for o in objects]
        return {
            "name": s.name, "fps": num(s.render.fps / s.render.fps_base), "frame_start": s.frame_start,
            "frame_end": s.frame_end, "nodes": nodes, "materials": [self.material(m) for m in self.materials],
            "images": [self.image(i) for i in self.images], "clips": self.clips(objects), **self.lists,
            "props": custom(s),
        }


def collection_path(c):
    for up in bpy.data.collections:
        if c.name in up.children:
            return collection_path(up) + "/" + c.name
    return c.name


def custom(owner):
    out = []
    for k in owner.keys():
        v = owner[k]
        if isinstance(v, bpy.types.ID):
            continue
        if v is None:
            v = {"json": "null"}
        elif isinstance(v, list):
            v = {"json": json.dumps([x.to_dict() if hasattr(x, "to_dict") else x for x in v])}
        elif hasattr(v, "to_list"):
            v = v.to_list()
            if v and isinstance(v[0], bool):
                v = {"json": json.dumps(v)}
        elif hasattr(v, "to_dict"):
            v = {"json": json.dumps(v.to_dict())}
        if isinstance(v, float):
            v = num(v) if v != int(v) else {"float": num(v)}
        out.append([k, v])
    return out


def dump(objects=None):
    return Dump().scene(objects)


def text(scene):
    return json.dumps(scene, separators=(",", ":"), sort_keys=False)


def save(path, objects=None):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w") as f:
        f.write(text(dump(objects)))


def clear():
    """An empty scene without the start-up objects."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
