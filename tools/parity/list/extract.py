# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs inside Blender: writes everything the running program knows about its own features.

    blender --background --factory-startup --python extract.py -- raw.json

This file only reports what is there. Deciding what counts as a feature is rules.py.
"""
import importlib
import importlib.util
import inspect
import json
import math
import os
import re
import sys

import addon_utils
import bpy

SCRIPTS = bpy.utils.system_resource("SCRIPTS")
ADDONS = os.path.join(SCRIPTS, "addons_core")


def number(x):
    if isinstance(x, bool) or isinstance(x, int):
        return x
    if math.isnan(x) or math.isinf(x):
        return str(x)
    return float("%.7g" % x)


def value(x):
    """A default as plain JSON, or None when it is something else."""
    if isinstance(x, (bool, int, float)):
        return number(x)
    if isinstance(x, str) or x is None:
        return x
    if isinstance(x, (set, frozenset)):
        return sorted(x)
    try:
        return [value(v) for v in x]
    except TypeError:
        return None


def prop(p):
    out = {"id": p.identifier, "type": p.type}
    if p.name and p.name != p.identifier:
        out["name"] = p.name
    if p.subtype != "NONE":
        out["subtype"] = p.subtype
    if p.type in {"INT", "FLOAT"}:
        out["default"] = value(p.default_array) if p.is_array else number(p.default)
        lo, hi = p.hard_min, p.hard_max
        for name, x, limit in (("min", lo, -2 ** 31), ("max", hi, 2 ** 31 - 1)):
            if not (abs(x) > 3e38 or (p.type == "INT" and x == limit)):
                out[name] = number(x)
        for name, x in (("soft_min", p.soft_min), ("soft_max", p.soft_max)):
            if out.get(name[5:]) != number(x) and abs(x) < 3e38 and abs(x) < 2 ** 31 - 1:
                out[name] = number(x)
        if p.unit != "NONE":
            out["unit"] = p.unit
    elif p.type == "BOOLEAN":
        out["default"] = value(p.default_array) if p.is_array else p.default
    elif p.type == "STRING":
        if p.default:
            out["default"] = p.default
        if p.length_max:
            out["max_length"] = p.length_max
    elif p.type == "ENUM":
        out["items"] = [i.identifier for i in p.enum_items]
        out["default"] = sorted(p.default_flag) if p.is_enum_flag else p.default
        if p.is_enum_flag:
            out["many"] = True
    elif p.type in {"POINTER", "COLLECTION"} and p.fixed_type:
        out["to"] = p.fixed_type.identifier
    if getattr(p, "is_array", False) and p.array_length:
        out["size"] = p.array_length
    if p.is_readonly:
        out["readonly"] = True
    if p.is_hidden:
        out["hidden"] = True
    return out


def props(rna, base=None):
    skip = {"rna_type", "bl_rna"}
    if base is not None:
        skip |= {p.identifier for p in base.bl_rna.properties}
    return [prop(p) for p in rna.properties if p.identifier not in skip and not p.is_deprecated]


def relative(path):
    for top in (os.path.dirname(SCRIPTS), ):
        if path.startswith(top):
            return os.path.relpath(path, top)
    return path


def where(cls):
    """Source file and lines of a Python class, or None for a C one."""
    try:
        file = inspect.getsourcefile(cls)
    except TypeError:
        return None
    if not file:
        return None
    try:
        lines, start = inspect.getsourcelines(cls)
    except OSError:  # Made by type(), so it has no text of its own.
        lines, start = [], 1
    return {"file": relative(file), "line": start, "lines": len(lines), "class": cls.__name__}


def enum(struct, name):
    p = getattr(bpy.types, struct).bl_rna.properties[name]
    return [{"id": i.identifier, "name": i.name, "description": i.description, "icon": i.icon} for i in p.enum_items]


def live_enum(owner, name):
    """The values an enum takes right now, which its definition does not always say."""
    try:
        setattr(owner, name, "\x7f")
    except TypeError as e:
        m = re.search(r"not found in \((.*)\)", str(e), re.S)
        if m:
            return re.findall(r"'([^']*)'", m.group(1))
    return []


def subtypes(base):
    out = []
    for n in dir(bpy.types):
        c = getattr(bpy.types, n)
        if isinstance(c, type) and issubclass(c, base) and c is not base:
            out.append(c)
    return sorted(out, key=lambda c: c.__name__)


# ---------------------------------------------------------------------------------------------


def operators(addon=None, known=()):
    out = []
    for module in dir(bpy.ops):
        for name in dir(getattr(bpy.ops, module)):
            idname = "%s.%s" % (module, name)
            if idname in known:
                continue
            op = getattr(getattr(bpy.ops, module), name)
            rna = op.get_rna_type()
            rec = {
                "id": idname,
                "rna": op.idname(),
                "name": rna.name,
                "description": rna.description,
                "options": sorted(op.bl_options),
            }
            if "MACRO" in op.bl_options:
                rec["runs"] = [p.identifier for p in rna.properties if p.type == "POINTER" and "_OT_" in p.identifier]
                rec["props"] = []
            else:
                rec["props"] = props(rna)
            cls = getattr(bpy.types, op.idname(), None)
            src = where(cls) if cls else None
            if src:
                rec["python"] = src
                rec["bases"] = [c.__name__ for c in cls.__mro__[1:]]
                rec["calls"] = [n for n in ("execute", "invoke", "modal") if hasattr(cls, n)]
            if addon:
                rec["addon"] = addon
            out.append(rec)
    return out


def socket(s, output):
    rec = {"id": s.identifier, "name": s.name, "type": s.bl_idname.replace("NodeSocket", "")}
    if not output:
        d = getattr(s, "default_value", None)
        d = value(d) if not isinstance(d, bpy.types.ID) else None
        if d is not None:
            rec["default"] = d
        p = s.bl_rna.properties.get("default_value")
        if p is not None and p.type in {"INT", "FLOAT"}:
            for name, x in (("min", p.soft_min), ("max", p.soft_max)):
                if abs(x) < 9e8:
                    rec[name] = number(x)
        if s.hide_value:
            rec["linked_only"] = True
        if s.bl_idname == "NodeSocketMenu":
            rec["items"] = [i for i in live_enum(s, "default_value") if i]
    if s.is_multi_input:
        rec["many"] = True
    return rec


def sockets(node):
    return ([(("in", s.identifier, s.bl_idname), socket(s, False)) for s in node.inputs if s.enabled and s.identifier != "__extend__"]
            + [(("out", s.identifier, s.bl_idname), socket(s, True)) for s in node.outputs if s.enabled and s.identifier != "__extend__"])


def nodes():
    kinds = {"geometry": "GeometryNodeTree", "shader": "ShaderNodeTree",
             "compositor": "CompositorNodeTree", "texture": "TextureNodeTree"}
    trees = {k: bpy.data.node_groups.new(k, t) for k, t in kinds.items()}
    out = []
    for cls in subtypes(bpy.types.Node):
        idname = cls.__name__
        rec = {"id": idname, "name": cls.bl_rna.name, "description": cls.bl_rna.description, "trees": []}
        node = None
        for k, t in trees.items():
            try:
                n = t.nodes.new(idname)
            except RuntimeError:
                continue
            rec["trees"].append(k)
            node = node or n
        rec["props"] = props(cls.bl_rna, bpy.types.Node)
        rec["zone_input"] = "pair_with_output" in cls.bl_rna.functions
        if node:
            seen = {}
            for key, s in sockets(node):
                seen[key] = s
            modes = {}
            for p in cls.bl_rna.properties:
                if p.type != "ENUM" or p.is_readonly or p.is_enum_flag or p.is_deprecated or p.identifier in bpy.types.Node.bl_rna.properties:
                    continue
                before = getattr(node, p.identifier)
                works = []
                for item in live_enum(node, p.identifier) or [i.identifier for i in p.enum_items]:
                    try:
                        setattr(node, p.identifier, item)
                    except (TypeError, RuntimeError):
                        continue
                    works.append(item)
                    for key, s in sockets(node):
                        if key not in seen:
                            s["when"] = "%s=%s" % (p.identifier, item)
                            seen[key] = s
                try:
                    setattr(node, p.identifier, before)
                except TypeError:
                    pass
                if len(works) > 1:
                    modes[p.identifier] = works
            rec["modes"] = modes
            rec["inputs"] = [s for (side, _, _), s in seen.items() if side == "in"]
            rec["outputs"] = [s for (side, _, _), s in seen.items() if side == "out"]
        for t in trees.values():
            t.nodes.clear()
        out.append(rec)
    for t in trees.values():
        bpy.data.node_groups.remove(t)
    return out


def typed(base, type_enum, make=None, inspect_live=None):
    """One record for each value of a type enum, with the properties of its RNA struct.

    make(type) returns a live object of that type, which is how Blender says which struct it is.
    """
    base_t = getattr(bpy.types, base)
    out = []
    for item in enum(base, type_enum):
        rec = dict(item)
        live = None
        try:
            live = make(item["id"]) if make else None
        except (TypeError, RuntimeError, ValueError) as e:
            rec["error"] = str(e).strip()
        if live is not None:
            rec["rna"] = type(live).__name__
            rec["props"] = props(type(live).bl_rna, base_t)
            if inspect_live:
                inspect_live(live, rec["props"])
        out.append(rec)
    return out


def by_struct(struct_names, base=None):
    return {n: props(getattr(bpy.types, n).bl_rna, base) for n in struct_names if hasattr(bpy.types, n)}


def modifier_menus(modifier, properties):
    """Intersect documentation with selectable items, not names of scene data.

    A menu can expand when a data type is enabled. Probe every flag in isolation
    and retain the documented list if Blender cannot enumerate the live menu.
    """
    menus = {}
    flags = []
    for p in properties:
        if p["type"] != "ENUM" or p.get("readonly") or p.get("hidden"):
            continue
        if p.get("many"):
            flags.append(p)
            continue
        offered = set(live_enum(modifier, p["id"]))
        if offered and offered < set(p["items"]):
            menus[p["id"]] = offered
    if not menus:
        return
    for flag in flags:
        name = flag["id"]
        original = getattr(modifier, name)
        try:
            for item in flag["items"]:
                if not item:
                    continue
                setattr(modifier, name, {item})
                for key, offered in menus.items():
                    offered.update(live_enum(modifier, key))
        except (TypeError, ValueError, RuntimeError):
            return
        finally:
            setattr(modifier, name, original)
    for p in properties:
        if p["id"] in menus and p["default"] in menus[p["id"]]:
            p["items"] = [item for item in p["items"] if item in menus[p["id"]]]


def modifiers():
    mesh = bpy.data.objects.new("m", bpy.data.meshes.new("m"))
    pen = bpy.data.objects.new("g", bpy.data.grease_pencils.new("g"))
    vol = bpy.data.objects.new("v", bpy.data.volumes.new("v"))
    for o in (mesh, pen, vol):
        bpy.context.collection.objects.link(o)

    def make(t):
        for o in (mesh, pen, vol):
            try:
                m = o.modifiers.new("x", t)
            except (RuntimeError, TypeError):
                m = None
            if m:
                return m
        return next((m for m in mesh.modifiers if m.type == t), None)
    return typed("Modifier", "type", make, modifier_menus)


def constraints():
    o = bpy.data.objects.new("c", None)
    return typed("Constraint", "type", lambda t: o.constraints.new(t))


def effects():
    o = bpy.data.objects.new("fx", bpy.data.grease_pencils.new("fx"))
    return typed("ShaderFx", "type", lambda t: o.shader_effects.new("x", t))


def fmodifiers():
    o = bpy.data.objects.new("f", None)
    c = o.driver_add("location", 0)
    return typed("FModifier", "type", lambda t: c.modifiers.new(t))


def strips():
    scene = bpy.data.scenes.new("strips")
    editor = scene.sequence_editor_create()
    names = {c.__name__: c for c in subtypes(bpy.types.Strip)}
    out = typed("Strip", "type")
    for rec in out:
        key = rec["id"].replace("_", "").lower()
        for alias in (key, {"speed": "speedcontrol"}.get(key, key)):
            for n, c in names.items():
                if n.lower() == alias + "strip":
                    rec["rna"] = n
                    rec["props"] = props(c.bl_rna, bpy.types.Strip)
    strip = editor.strips.new_effect(name="c", type="COLOR", channel=1, frame_start=1, length=10)

    def make(t):
        return strip.modifiers.new("x", t)
    mods = typed("StripModifier", "type", make)
    bpy.data.scenes.remove(scene)
    return out, mods


def editors():
    area = bpy.context.window_manager.windows[0].screen.areas[0]
    out = []
    for ui in live_enum(area, "ui_type"):
        area.ui_type = ui
        space = area.spaces.active
        out.append({
            "id": ui, "space": area.type,
            "regions": sorted({r.type for r in area.regions}),
            "props": props(type(space).bl_rna, bpy.types.Space),
        })
    layout = {}
    for base, kind in (("Panel", "panels"), ("Menu", "menus"), ("Header", "headers")):
        for c in subtypes(getattr(bpy.types, base)):
            rec = {"id": c.__name__, "label": getattr(c, "bl_label", "")}
            if kind == "panels":
                rec["space"] = getattr(c, "bl_space_type", "")
                rec["context"] = getattr(c, "bl_context", "")
            elif kind == "headers":
                rec["space"] = getattr(c, "bl_space_type", "")
            layout.setdefault(kind, []).append(rec)
    return out, layout


def shortcuts():
    """The default keymap: for each of its sections, the operators and what triggers them."""
    path = os.path.join(SCRIPTS, "presets", "keyconfig", "keymap_data", "blender_default.py")
    spec = importlib.util.spec_from_file_location("blender_default", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out = {}
    for name, _, content in mod.generate_keymaps(mod.Params()):
        out[name] = sorted({(i[0], i[1]["type"]) for i in content["items"]})
    return out


def tools(shortcuts):
    from bl_ui import space_toolsystem_toolbar as bar
    out = {}

    def flat(items, ctx):
        for t in items:
            if t is None:
                continue
            if callable(t) and not hasattr(t, "idname"):
                try:
                    yield from flat(t(ctx), ctx)
                except Exception:  # A tool list that looks at the open window.
                    continue
            elif hasattr(t, "idname"):
                yield t
            else:
                yield from flat(t, ctx)

    for n in sorted(dir(bar)):
        cls = getattr(bar, n)
        if not hasattr(cls, "_tools"):
            continue
        common = list(flat(cls._tools.get(None) or [], bpy.context))
        for mode, items in cls._tools.items():
            if mode is None and any(m for m in cls._tools if m):
                continue
            for t in common + list(flat(items or [], bpy.context)):
                rec = out.setdefault(t.idname, {"id": t.idname, "name": t.label, "modes": {}, "ops": []})
                space = cls.bl_space_type
                rec["modes"].setdefault(space, [])
                if (mode or "ALL") not in rec["modes"][space]:
                    rec["modes"][space].append(mode or "ALL")
                rec["gizmo"] = t.widget
                ops = set(rec["ops"])
                for section, items_ in shortcuts.items():
                    # "3D View Tool: Edit Mesh, Bevel"
                    if section.startswith(cls.keymap_prefix) and section.split(", ", 1)[-1] == t.label:
                        ops |= {op for op, _ in items_}
                rec["ops"] = sorted(ops)
    return [out[k] for k in sorted(out)]


def settings():
    """Everything a render is set up with, by where it lives."""
    scene = bpy.context.scene
    layer = scene.view_layers[0]
    light = bpy.data.lights.new("l", "POINT")
    camera = bpy.data.cameras.new("c")
    world = bpy.data.worlds.new("w")
    material = bpy.data.materials.new("m")
    ob = bpy.data.objects.new("o", None)
    curves = bpy.data.hair_curves.new("h")
    places = {
        "render": scene.render, "image": scene.render.image_settings, "ffmpeg": scene.render.ffmpeg,
        "bake": scene.render.bake, "eevee": scene.eevee, "display": scene.display,
        "shading": scene.display.shading, "color": scene.view_settings, "layer": layer,
        "freestyle": layer.freestyle_settings, "simplify": None,
        "cycles": scene.cycles, "cycles_curves": getattr(scene, "cycles_curves", None),
        "cycles_layer": layer.cycles, "cycles_light": light.cycles, "cycles_camera": getattr(camera, "cycles", None),
        "cycles_world": world.cycles, "cycles_material": material.cycles, "cycles_object": ob.cycles,
        "cycles_hair": getattr(curves, "cycles", None),
        "raytracing": scene.eevee.ray_tracing_options,
        "layer_eevee": getattr(layer, "eevee", None),
    }
    return {k: {"rna": type(v).__name__, "props": props(type(v).bl_rna)} for k, v in places.items() if v is not None}


def formats():
    scene = bpy.context.scene
    s = scene.render.image_settings
    images = []
    for media in live_enum(s, "media_type") or [None]:
        if media:
            s.media_type = media
        for f in live_enum(s, "file_format"):
            if any(i["id"] == f for i in images):
                continue
            s.file_format = f
            images.append({"id": f, "media": media, "color_mode": live_enum(s, "color_mode"),
                           "color_depth": live_enum(s, "color_depth")})
    ff = scene.render.ffmpeg
    video = {n: enum("FFmpegSettings", n) for n in ("format", "codec", "audio_codec")}
    del ff
    return images, video


def colors():
    scene = bpy.context.scene
    out = {}
    for d in live_enum(scene.display_settings, "display_device"):
        scene.display_settings.display_device = d
        for v in live_enum(scene.view_settings, "view_transform"):
            scene.view_settings.view_transform = v
            rec = out.setdefault(v, {"id": v, "displays": [], "looks": []})
            rec["displays"].append(d)
            for look in live_enum(scene.view_settings, "look"):
                if look not in rec["looks"]:
                    rec["looks"].append(look)
    return list(out.values())


def python_api():
    """The modules a script can import, and what each one offers."""
    names = ["bpy.app", "bpy.app.handlers", "bpy.app.timers", "bpy.app.translations", "bpy.app.icons",
             "bpy.context", "bpy.data", "bpy.msgbus", "bpy.ops", "bpy.path", "bpy.props", "bpy.types",
             "bpy.utils", "bpy.utils.previews", "bpy.utils.units", "bpy_extras.anim_utils",
             "bpy_extras.asset_utils", "bpy_extras.bmesh_utils", "bpy_extras.id_map_utils",
             "bpy_extras.image_utils", "bpy_extras.io_utils", "bpy_extras.keyconfig_utils",
             "bpy_extras.mesh_utils", "bpy_extras.node_shader_utils", "bpy_extras.node_utils",
             "bpy_extras.object_utils", "bpy_extras.view3d_utils", "bmesh", "bmesh.ops", "bmesh.types",
             "bmesh.utils", "bmesh.geometry", "mathutils", "mathutils.geometry", "mathutils.bvhtree",
             "mathutils.kdtree", "mathutils.interpolate", "mathutils.noise", "gpu", "gpu.types",
             "gpu.matrix", "gpu.select", "gpu.shader", "gpu.state", "gpu.texture", "gpu.platform",
             "gpu.capabilities", "gpu_extras.batch", "gpu_extras.presets", "aud", "freestyle", "imbuf",
             "imbuf.types", "idprop.types", "blf", "bl_math", "bl_ui_utils", "rna_info", "blend_render_info"]
    out = []
    for n in names:
        obj = None
        try:
            obj = importlib.import_module(n)
        except ImportError:
            try:
                obj = eval(n, {"bpy": bpy})
            except (AttributeError, NameError):
                continue
        members = sorted(m for m in dir(obj) if not m.startswith("_"))
        file = getattr(obj, "__file__", None)
        out.append({"id": n, "members": members if n not in {"bpy.types", "bpy.ops"} else [],
                    "python": relative(file) if file else None})
    return out


def assets():
    """The node groups and brushes that ship with Blender as .blend files."""
    out = []
    top = os.path.join(os.path.dirname(SCRIPTS), "datafiles", "assets")
    for d, dirs, files in os.walk(top):
        dirs.sort()
        for f in sorted(files):
            if not f.endswith(".blend"):
                continue
            path = os.path.join(d, f)
            with bpy.data.libraries.load(path, assets_only=True) as (src, _):
                for kind in ("brushes", "node_groups"):
                    for name in getattr(src, kind):
                        out.append({"id": name, "kind": kind, "file": os.path.relpath(path, top)})
    return out


def main():
    target = sys.argv[sys.argv.index("--") + 1]
    raw = {"version": bpy.app.version_string, "hash": bpy.app.build_hash.decode()}
    raw["operators"] = operators()
    known = {o["id"] for o in raw["operators"]}
    raw["nodes"] = nodes()
    raw["modifiers"] = modifiers()
    raw["constraints"] = constraints()
    raw["effects"] = effects()
    raw["fmodifiers"] = fmodifiers()
    raw["strips"], raw["strip_modifiers"] = strips()
    raw["editors"], raw["layout"] = editors()
    raw["shortcuts"] = shortcuts()
    raw["tools"] = tools(raw["shortcuts"])
    raw["settings"] = settings()
    raw["images"], raw["video"] = formats()
    raw["colors"] = colors()
    raw["python"] = python_api()
    raw["assets"] = assets()
    raw["enums"] = {"%s.%s" % (s, p): enum(s, p) for s, p in (
        ("Object", "type"), ("Object", "mode"), ("Context", "mode"), ("Light", "type"), ("Camera", "type"),
        ("Camera", "panorama_type"), ("LightProbe", "type"), ("Texture", "type"), ("FieldSettings", "type"),
        ("RigidBodyConstraint", "type"), ("RigidBodyObject", "type"), ("RigidBodyObject", "collision_shape"),
        ("ParticleSettings", "physics_type"), ("ParticleSettings", "type"), ("ParticleSettings", "render_type"),
        ("BoidRule", "type"), ("DynamicPaintSurface", "surface_type"), ("FluidDomainSettings", "domain_type"),
        ("FluidFlowSettings", "flow_type"), ("FluidEffectorSettings", "effector_type"),
        ("Keyframe", "interpolation"), ("Keyframe", "easing"), ("Keyframe", "handle_left_type"),
        ("FCurve", "extrapolation"), ("Driver", "type"), ("DriverVariable", "type"), ("DriverTarget", "transform_type"),
        ("NlaStrip", "blend_type"), ("NlaStrip", "extrapolation"), ("Object", "rotation_mode"), ("Object", "parent_type"),
        ("Object", "empty_display_type"), ("Object", "display_type"), ("Object", "instance_type"),
        ("ToolSettings", "snap_elements"), ("ToolSettings", "proportional_edit_falloff"),
        ("ToolSettings", "transform_pivot_point"), ("TransformOrientationSlot", "type"),
        ("View3DShading", "type"), ("MetaElement", "type"), ("Spline", "type"), ("KeyingSetPath", "group_method"),
        ("Material", "surface_render_method"), ("Curves", "surface_collision")) if s in dir(bpy.types)
        and p in getattr(bpy.types, s).bl_rna.properties}
    raw["enums"].update({"Brush." + p.identifier: enum("Brush", p.identifier)
                         for p in bpy.types.Brush.bl_rna.properties if p.identifier.endswith("brush_type")})
    raw["structs"] = by_struct([
        "ClothSettings", "ClothCollisionSettings", "SoftBodySettings", "CollisionSettings", "FluidDomainSettings",
        "FluidFlowSettings", "FluidEffectorSettings", "DynamicPaintSurface", "DynamicPaintBrushSettings",
        "ParticleSettings", "FieldSettings", "RigidBodyObject", "RigidBodyConstraint", "RigidBodyWorld", "Brush",
        "PointLight", "SunLight", "SpotLight", "AreaLight", "Camera", "CameraDOFSettings", "LightProbeSphere",
        "LightProbePlane", "LightProbeVolume", "TextCurve", "MetaBall", "MetaElement", "Lattice", "Armature", "Bone",
        "GreasePencil", "Volume", "PointCloud", "Curves", "Speaker", "View3DOverlay", "View3DShading",
        "FFmpegSettings", "Keyframe", "FCurve", "Driver", "DriverVariable", "NlaStrip", "ToolSettings"])
    raw["structs"].update({c.__name__: props(c.bl_rna, bpy.types.Texture)
                           for c in subtypes(bpy.types.Texture)})
    raw["structs"]["Texture"] = props(bpy.types.Texture.bl_rna, bpy.types.ID)
    raw["linestyle"] = [{"id": c.__name__, "name": c.bl_rna.name, "description": c.bl_rna.description,
                         "props": props(c.bl_rna)} for c in subtypes(bpy.types.LineStyleModifier)]
    raw["templates"] = sorted(d for d in os.listdir(os.path.join(SCRIPTS, "startup", "bl_app_templates_system"))
                              if not d.startswith("_"))
    raw["keymaps"] = sorted(f[:-3] for f in os.listdir(os.path.join(SCRIPTS, "presets", "keyconfig")) if f.endswith(".py"))
    raw["languages"] = [i for i in live_enum(bpy.context.preferences.view, "language") if i not in {"DEFAULT", ""}]
    raw["engines"] = live_enum(bpy.context.scene.render, "engine")

    # The add-ons that ship switched off, last, so that nothing above sees them.
    raw["addons"] = []
    for m in sorted(addon_utils.modules(), key=lambda m: m.__name__):
        on = addon_utils.check(m.__name__)[1]
        rec = {"id": m.__name__, "name": m.bl_info.get("name", m.__name__), "default": on,
               "description": m.bl_info.get("description", "")}
        if not on:
            addon_utils.enable(m.__name__, default_set=True)
            new = operators(m.__name__, known)
            known |= {o["id"] for o in new}
            raw["operators"] += new
        raw["addons"].append(rec)
    raw["engines"] = sorted(set(raw["engines"]) | set(live_enum(bpy.context.scene.render, "engine")))
    with open(target, "w", encoding="utf-8") as f:
        json.dump(raw, f, indent=0, sort_keys=True)


try:
    main()
except BaseException:
    import traceback
    traceback.print_exc()
    sys.exit(1)
