# SPDX-License-Identifier: GPL-3.0-or-later
"""What counts as a feature of Blender, and why something does not.

extract.py reports everything. Here every entry either becomes a feature or is left out by one of
the rules below. Nothing is left out by naming it: a rule looks at what Blender or its source says
about the entry. excluded.jsonl holds what was left out, with the rule and, for a duplicate, the
feature it belongs to.
"""
import re

RULES = {
    "macro": "an operator that only runs other operators in a row; those are counted",
    "preset": "one of the copies of the shared add-a-preset operator; wm.operator_preset_add is counted",
    "item_template": "add, move or remove an item of a node's list, from one shared C++ template; the first is counted",
    "same_code": "has the same callbacks and the same properties as another operator",
    "gizmo_variant": "the same operator again, started by a gizmo",
    "deprecated": "Blender itself calls it deprecated or legacy",
    "debug": "for people who develop Blender: debugging, tests, timing",
    "timer": "only ever started by a timer, as the next step of another operator",
    "plumbing": "sets a value by its data path; menus and shortcuts use it to change a setting that is counted elsewhere",
    "unreachable": "internal, and no menu, panel, shortcut or other code starts it",
    "abstract": "a base class: no node tree or object accepts it",
    "zone_half": "the input half of a zone; the output half is counted",
    "internal": "named internal by Blender and made only by other nodes",
    "physics": "the modifier that carries a physics type; the physics type is counted",
    "none": "the value that means nothing is chosen",
    "not_shown": "a setting no panel shows",
    "is_format": "the same reader or writer as a counted import or export operator",
    "composed": "a node group or brush made only of counted nodes and brush types; it is data, not code",
    "old_mode": "a mode of the old grease pencil that no toolbar has",
}

DEPRECATED = re.compile(r"\bdeprecated\b|\(legacy\)", re.I)
DEBUG = re.compile(r"\bdebug|for testing|to test|useful for development|memory statistics|cheat.?sheet", re.I)
IO = re.compile(r"^(?:import|export)_|_(?:import|export)(?:_\w+)?$|\.(?:import|export)_(?!as_mesh)|^wm\.\w*_(?:import|export)_\w+$")

AREAS = {
    "object": "object collection", "mesh": "mesh geometry", "uv": "uv",
    "curve": "curve surface font curves", "geometry": "mball lattice pointcloud", "armature": "armature pose poselib",
    "animation": "anim action graph nla marker", "constraint": "constraint",
    "grease pencil": "grease_pencil gpencil", "paint and sculpt": "paint sculpt brush palette paintcurve sculpt_curves",
    "node editor": "node", "sequencer": "sequencer sound", "tracking and masks": "clip mask",
    "physics": "particle boid cloth dpaint fluid ptcache rigidbody",
    "render": "render cycles camera scene world material texture", "image editor": "image", "transform": "transform",
    "3D view": "view3d gizmogroup",
    "interface": "screen ui view2d outliner file buttons info console text spreadsheet uilist workspace wm ed script text_editor",
    "files and assets": "asset extensions preferences project cachefile",
}
AREA_OF = {m: a for a, ms in AREAS.items() for m in ms.split()}
FILES = re.compile(r"^wm\.(?:open|save|revert|recover|read|append|link|lib_|id_linked|blend_|previews|clear_recent|quit|set_working)|^file\.(?:pack|unpack|make_paths|report_missing|find_missing|autopack)")


class List:
    def __init__(self):
        self.entries = {}
        self.excluded = []

    def add(self, key, kind, area, rec, **more):
        assert key not in self.entries, key
        e = {"key": key, "kind": kind, "area": area, "name": rec.get("name") or rec["id"]}
        if rec.get("description"):
            e["description"] = rec["description"]
        for k in ("props", "inputs", "outputs", "modes"):
            if rec.get(k):
                e[k] = rec[k]
        e.update({k: v for k, v in more.items() if v})
        self.entries[key] = e
        return e

    def drop(self, key, rule, of=None):
        assert rule in RULES, rule
        self.excluded.append({"key": key, "rule": rule, **({"of": of} if of else {})})


def enum_modes(props, shared=()):
    """The enum properties a check has to go through, value by value."""
    out = {}
    for p in props or ():
        if p["type"] != "ENUM" or p.get("readonly") or p.get("hidden") or p.get("many"):
            continue
        items = [i for i in p["items"] if i]
        if 1 < len(items) <= 64 and (p["id"], tuple(items)) not in shared:
            out[p["id"]] = items
    return out


def operators(out, raw, src):
    ops = {o["id"]: o for o in raw["operators"]}
    count = {}
    for o in ops.values():
        for p in o["props"]:
            if p["type"] == "ENUM":
                k = (p["id"], tuple(i for i in p["items"] if i))
                count[k] = count.get(k, 0) + 1
    # An enum that many operators carry (falloff, orientation, file sorting) is a feature of its own.
    shared = {k for k, n in count.items() if n > 8}
    timers = {}
    for items in raw["shortcuts"].values():
        for op, event in items:
            timers.setdefault(op, set()).add(event.startswith("TIMER"))
    first_item, by_code = None, {}
    macros = {}

    for i in sorted(ops):
        o = ops[i]
        key = "op." + i
        text = "%s. %s" % (o["name"], o["description"])
        code = src.operator(o)
        if "MACRO" in o["options"]:
            of = sorted("op." + src.op_id(r) for r in o.get("runs", []))
            out.drop(key, "macro", of)
            for k in of:
                macros.setdefault(k, []).append(i)
        elif "AddPresetBase" in o.get("bases", ()) and i != "wm.operator_preset_add":
            out.drop(key, "preset", "op.wm.operator_preset_add")
        elif DEPRECATED.search(text):
            out.drop(key, "deprecated")
        elif DEBUG.search(text) or re.search(r"\.test_|_operation_test$", i):
            out.drop(key, "debug")
        elif i.endswith("_gizmo") and i[:-6] in ops:
            out.drop(key, "gizmo_variant", "op." + i[:-6])
        elif re.match(r"wm\.context_\w+$", i) and any(p["id"].startswith("data_path") for p in o["props"]):
            out.drop(key, "plumbing")
        elif timers.get(i) == {True}:
            out.drop(key, "timer")
        elif "INTERNAL" in o["options"] and not src.started_somewhere(o):
            out.drop(key, "unreachable")
        elif code.get("template"):
            action = i.rsplit("_", 1)[1]
            first_item = first_item or {}
            if action in first_item:
                out.drop(key, "item_template", first_item[action])
            else:
                first_item[action] = key
                add_operator(out, key, o, code, shared)
        else:
            sign = code.get("callbacks") and (code["callbacks"], repr(o["props"]))
            if sign and sign in by_code:
                out.drop(key, "same_code", by_code[sign])
            else:
                if sign:
                    by_code[sign] = key
                add_operator(out, key, o, code, shared)
    for k, names in macros.items():
        if k in out.entries:
            out.entries[k]["macros"] = names


def add_operator(out, key, o, code, shared):
    module = o["id"].split(".")[0]
    if o.get("addon"):
        area = "add-ons"
    elif IO.search(o["id"]):
        area = "formats"
    elif FILES.match(o["id"]):
        area = "files and assets"
    else:
        area = AREA_OF.get(module) or "interface"
    o["modes"] = enum_modes(o["props"], shared)
    out.add(key, "operator", area, o, addon=o.get("addon"), language="python" if o.get("python") else None,
            _roots=code["roots"], _run=code)


def nodes(out, raw, src):
    names = {n["id"] for n in raw["nodes"]}
    for n in raw["nodes"]:
        key = "node." + n["id"]
        text = "%s. %s" % (n["name"], n["description"])
        if not n["trees"]:
            out.drop(key, "abstract")
        elif DEPRECATED.search(text) or src.node_deprecated(n["id"]):
            out.drop(key, "deprecated")
        elif " Internal " in n["name"]:
            out.drop(key, "internal")
        elif n["zone_input"] and n["id"][:-5] + "Output" in names:
            out.drop(key, "zone_half", "node." + n["id"][:-5] + "Output")
        else:
            modes = dict(n["modes"])
            for s in n["inputs"]:
                if len(s.get("items", ())) > 1:
                    modes["in:" + s["id"]] = s["items"]
            # The compositor runs the same function as geometry nodes, so one of the two is enough.
            # Cycles has code of its own for the shader tree, except for nodes that are worked out
            # before it sees them, such as text.
            same = {"compositor"} | (set() if src.in_cycles(n["id"]) else {"shader"})
            trees = [t for t in n["trees"] if t not in same or "geometry" not in n["trees"]]
            # Frames, reroutes and group ends ("Node...") are part of every tree and compute nothing.
            if len(trees) > 1 and not n["id"].startswith("Node"):
                modes["tree"] = trees
            area = next((a for p, a in (("Shader", "shader nodes"), ("Geometry", "geometry nodes"),
                                        ("Compositor", "compositor nodes"), ("Function", "function nodes"),
                                        ("Texture", "texture nodes")) if n["id"].startswith(p)), "shared nodes")
            out.add(key, "node", area, {**n, "modes": modes}, trees=n["trees"], _roots=src.node(n["id"]))


PHYSICS_MODIFIERS = {"ClothSettings", "SoftBodySettings", "CollisionSettings", "DynamicPaintCanvasSettings",
                     "FluidDomainSettings", "ParticleSystem"}


def typed(out, raw, src):
    for m in raw["modifiers"]:
        key = "modifier." + m["id"]
        held = {p.get("to") for p in m.get("props", ())}
        if held & PHYSICS_MODIFIERS and m["id"] != "EXPLODE" or m["id"] == "SURFACE":
            out.drop(key, "physics")
            continue
        grease = m["id"].startswith("GREASE_PENCIL_") or m["id"] == "LINEART"
        m["modes"] = enum_modes(m.get("props"))
        out.add(key, "modifier", "grease pencil" if grease else "modifiers", m, rna=m.get("rna"),
                _roots=src.modifier(m["id"]))
    simple = (("constraints", "constraint", "constraint", "rna_constraint.cc"),
              ("effects", "effect", "grease pencil", "rna_shader_fx.cc"),
              ("fmodifiers", "fmodifier", "animation", "rna_fcurve.cc"),
              ("strips", "strip", "sequencer", "rna_sequencer.cc"),
              ("strip_modifiers", "strip_modifier", "sequencer", "rna_sequencer.cc"))
    for name, kind, area, file in simple:
        for m in raw[name]:
            if m["id"] in {"NULL", "NONE"}:
                out.drop("%s.%s" % (kind, m["id"]), "none")
                continue
            m["modes"] = enum_modes(m.get("props"))
            out.add("%s.%s" % (kind, m["id"]), kind, area, m, rna=m.get("rna"),
                    _roots=src.modifier(m["id"], file, "shaderfx_Type_") if kind == "effect" else src.constant(file, m["id"], kind))
    for s in raw["linestyle"]:
        key = "linestyle." + s["id"]
        if "_" not in s["id"]:
            out.drop(key, "abstract")
            continue
        s["modes"] = enum_modes(s["props"])
        out.add(key, "linestyle", "render", s, rna=s["id"], _roots=src.linestyle(s["id"]))


DATA_FILES = {
    k: ["blenkernel/intern/" + f for f in v.split()] for k, v in {
        "MESH": "mesh.cc mesh_", "CURVE": "curve.cc curve_bevel displist", "SURFACE": "curve.cc displist", "META": "mball",
        "FONT": "vfont", "CURVES": "curves", "POINTCLOUD": "pointcloud", "VOLUME": "volume", "GREASEPENCIL": "grease_pencil",
        "ARMATURE": "armature", "LATTICE": "lattice", "EMPTY": "object.cc", "LIGHT": "light.cc",
        "LIGHT_PROBE": "lightprobe", "CAMERA": "camera", "SPEAKER": "speaker"}.items()}


def enums(out, raw, src):
    """Features that Blender lists as values of an enum."""
    e, structs = raw["enums"], raw["structs"]

    def each(enum, kind, area, file, struct=None, skip=("NONE", "NULL")):
        for i in e[enum]:
            key = "%s.%s" % (kind, i["id"])
            if i["id"] in skip:
                out.drop(key, "none")
                continue
            name = struct(i) if callable(struct) else struct
            roots = src.constant(file, i["id"], kind)
            if kind == "object":
                roots = src.files(*DATA_FILES[i["id"]])
            out.add(key, kind, area, i, rna=name, _roots=roots)

    def one(key, area, name, props=None, roots=(), **modes):
        """One feature with the modes it has to cover, where each value alone would be too small."""
        rec = {"id": key, "name": name, "props": props, "modes": {k: [i["id"] for i in e[v]] for k, v in modes.items()}}
        out.add(key, key.split(".")[0], area, rec, _roots=roots)

    lights = {"POINT": "PointLight", "SUN": "SunLight", "SPOT": "SpotLight", "AREA": "AreaLight"}
    datas = {"MESH": None, "FONT": "TextCurve", "META": "MetaBall", "LATTICE": "Lattice", "ARMATURE": "Armature",
             "GREASEPENCIL": "GreasePencil", "VOLUME": "Volume", "POINTCLOUD": "PointCloud", "CURVES": "Curves",
             "SPEAKER": "Speaker"}
    each("Object.type", "object", "object", "rna_object.cc", lambda i: datas.get(i["id"]))
    each("Light.type", "light", "render", "rna_light.cc", lambda i: lights.get(i["id"]))
    each("Camera.type", "camera", "render", "rna_camera.cc", "Camera")
    out.entries["camera.PANO"]["modes"] = {"panorama_type": [i["id"] for i in e["Camera.panorama_type"]]}
    each("LightProbe.type", "lightprobe", "render", "rna_lightprobe.cc",
         lambda i: "LightProbe" + i["id"].capitalize())
    textures = {"DISTORTED_NOISE": "DistortedNoiseTexture"}
    each("Texture.type", "texture", "texture nodes", "rna_texture.cc",
         lambda i: textures.get(i["id"], i["id"].capitalize() + "Texture"))
    each("FieldSettings.type", "force", "physics", "rna_object_force.cc", "FieldSettings")
    each("RigidBodyConstraint.type", "rigid_constraint", "physics", "rna_rigidbody.cc", "RigidBodyConstraint")
    each("BoidRule.type", "boid_rule", "physics", "rna_boid.cc")
    for enum in sorted(k for k in e if k.startswith("Brush.")):
        paint = enum[6:-len("_brush_type")]
        each(enum, "brush." + paint, "grease pencil" if paint.startswith("gpencil") else "paint and sculpt",
             "rna_brush.cc", "Brush")

    def physics(key, name, struct, files, **modes):
        rec = {"id": key, "name": name}
        own = {k: [i["id"] for i in e[v] if i["id"] != "NONE"] for k, v in modes.items()}
        rec["modes"] = {**enum_modes(structs.get(struct)), **own}
        roots = src.like("blenkernel/intern/fluid", files) if isinstance(files, str) else src.files(*files)
        out.add("physics." + key, "physics", "physics", rec, rna=struct, _roots=roots)

    physics("CLOTH", "Cloth", "ClothSettings", ("simulation/intern/SIM_mass_spring", "blenkernel/intern/cloth", "simulation/intern/implicit_blender"))
    physics("SOFT_BODY", "Soft Body", "SoftBodySettings", ("blenkernel/intern/softbody",))
    physics("COLLISION", "Collision", "CollisionSettings", ("modifiers/intern/MOD_collision", "blenkernel/intern/collision"))
    physics("FLUID_DOMAIN", "Fluid domain", "FluidDomainSettings", ("blenkernel/intern/fluid", "intern/mantaflow/intern/MANTA_main"))
    physics("FLUID_FLOW", "Fluid inflow and outflow", "FluidFlowSettings", "flow")
    physics("FLUID_EFFECTOR", "Fluid collision and guide", "FluidEffectorSettings", "effec")
    physics("DYNAMIC_PAINT_CANVAS", "Dynamic Paint canvas", "DynamicPaintSurface", ("blenkernel/intern/dynamicpaint",))
    physics("DYNAMIC_PAINT_BRUSH", "Dynamic Paint brush", "DynamicPaintBrushSettings", ("blenkernel/intern/dynamicpaint",))
    physics("PARTICLES", "Particle emitter", "ParticleSettings", ("blenkernel/intern/particle_system", "blenkernel/intern/particle.cc", "blenkernel/intern/particle_distribute"))
    physics("HAIR", "Particle hair", "ParticleSettings", ("blenkernel/intern/particle_child",))
    physics("BOIDS", "Boids", None, ("blenkernel/intern/boids",))
    physics("RIGID_BODY", "Rigid body", "RigidBodyObject", ("blenkernel/intern/rigidbody", "intern/rigidbody"))

    named = src.named
    one("animation.interpolation", "animation", "Keyframe interpolation and easing", structs["Keyframe"],
        named("fcurve_eval", "BKE_fcurve_correct_bezpart", "evaluate_fcurve"), interpolation="Keyframe.interpolation",
        easing="Keyframe.easing")
    one("animation.handles", "animation", "Automatic handles", None, named("BKE_nurb_handle_calc_smooth_fcurve", "BKE_fcurve_handles_recalc_ex"),
        handle_type="Keyframe.handle_left_type")
    one("animation.extrapolation", "animation", "Curve extrapolation", structs["FCurve"], named("evaluate_fcurve"), extrapolation="FCurve.extrapolation")
    one("animation.driver", "animation", "Drivers", structs["Driver"], named("evaluate_driver", "driver_get_variable_value"),
        type="Driver.type", variable="DriverVariable.type", transform="DriverTarget.transform_type")
    one("animation.nla", "animation", "NLA evaluation", structs["NlaStrip"], named("animsys_calculate_nla", "nlastrips_ctime_get_strip"),
        blend_type="NlaStrip.blend_type", extrapolation="NlaStrip.extrapolation")
    one("object_data.transform", "object", "Object transform and parenting", None, named("BKE_object_where_is_calc_ex", "BKE_object_get_parent_matrix"),
        rotation_mode="Object.rotation_mode", parent_type="Object.parent_type")
    one("object_data.instancing", "object", "Instancing", None, named("object_duplilist"), instance_type="Object.instance_type")
    one("editing.snap", "transform", "Snapping", None, named("snap_object_project_ray", "transform_snap_mixed_apply"), snap_elements="ToolSettings.snap_elements")
    one("editing.proportional", "transform", "Proportional editing", None, named("calculatePropRatio"), falloff="ToolSettings.proportional_edit_falloff")
    one("editing.pivot", "transform", "Pivot points", None, named("calculateCenter"), pivot="ToolSettings.transform_pivot_point")
    one("editing.orientation", "transform", "Transform orientations", None, named("calc_orientation_from_type_ex"), type="TransformOrientationSlot.type")


def interface(out, raw, src):
    layout = raw["layout"]
    for ed in raw["editors"]:
        rec = {**ed, "name": ed["id"].replace("_", " ").title() if "_" in ed["id"] or ed["id"].isupper() else ed["id"]}
        # One space type can hold several editors; its panels belong to the first of them.
        first = next(x["id"] for x in raw["editors"] if x["space"] == ed["space"]) == ed["id"]
        shown = {k: [p["id"] for p in layout[k] if p.get("space") == ed["space"]] for k in ("panels", "headers")} if first else {}
        out.add("editor." + ed["id"], "editor", "editors", rec, space=ed["space"], regions=ed["regions"],
                panels=shown.get("panels"), headers=shown.get("headers"), _roots=src.editor(ed["space"]))
    bars = {m for t in raw["tools"] for ms in t["modes"].values() for m in ms}
    alias = {"PARTICLE": "PARTICLE"}
    for m in raw["enums"]["Context.mode"]:
        key = "mode." + m["id"]
        if alias.get(m["id"], m["id"]) not in bars:
            out.drop(key, "old_mode")
        else:
            out.add(key, "mode", "editors", m, _roots=src.constant("rna_context.cc", m["id"], "mode"))
    for t in raw["tools"]:
        out.add("tool." + t["id"], "tool", "tools", t, where=t["modes"], gizmo=t["gizmo"],
                _roots=src.tool(t), _needs=["op." + o for o in t["ops"]])
    for k in raw["keymaps"]:
        out.add("keymap." + k, "keymap", "interface", {"id": k}, _roots=src.files("scripts/presets/keyconfig/keymap_data/" + {
            "Blender": "blender_default"}.get(k, k.lower())))
    for k in raw["templates"]:
        out.add("template." + k, "template", "interface", {"id": k, "name": k.replace("_", " ")},
                _roots=src.files("scripts/startup/bl_app_templates_system/" + k))
    out.add("interface.translation", "interface", "interface",
            {"id": "translation", "name": "Interface languages", "modes": {"language": raw["languages"]}},
            _roots=src.files("blentranslation/intern/"))


def render(out, raw, src):
    titles = {"BLENDER_EEVEE": "EEVEE", "BLENDER_WORKBENCH": "Workbench", "CYCLES": "Cycles", "HYDRA_STORM": "Hydra Storm"}
    where = {"BLENDER_EEVEE": ("draw/engines/eevee/",), "BLENDER_WORKBENCH": ("draw/engines/workbench/",),
             "CYCLES": ("intern/cycles/",), "HYDRA_STORM": ("render/hydra/",)}
    for i in raw["engines"]:
        out.add("engine." + i, "engine", "render", {"id": i, "name": titles.get(i, i)}, _roots=src.files(*where.get(i, ())))
    for place, s in sorted(raw["settings"].items()):
        cycles = place.startswith("cycles")
        for p in s["props"]:
            key = "setting.%s.%s" % (place, p["id"])
            if p.get("readonly") or p["type"] in {"POINTER", "COLLECTION"} or p["id"] == "name":
                continue
            if not src.shown(p["id"]):
                out.drop(key, "not_shown")
                continue
            if place in {"image", "ffmpeg"} and p["id"] in {"file_format", "format", "codec", "audio_codec", "media_type"}:
                out.drop(key, "is_format")
                continue
            rec = {"id": p["id"], "name": p.get("name", p["id"]), "props": [p], "modes": enum_modes([p])}
            out.add(key, "setting", "render settings", rec, _roots=src.setting(p["id"], s["rna"], cycles))


def formats(out, raw, src):
    for f in raw["images"]:
        if f["id"] == "FFMPEG":
            continue
        modes = {"direction": ["read", "write"]}
        for k in ("color_mode", "color_depth"):
            if len(f[k]) > 1:
                modes[k] = f[k]
        out.add("format.image." + f["id"], "format", "formats", {"id": f["id"], "modes": modes},
                _roots=src.constant("rna_scene.cc", f["id"], "format") + src.codec(f["id"]))
    for prop, kind in (("format", "container"), ("codec", "video"), ("audio_codec", "audio")):
        for f in raw["video"][prop]:
            key = "format.%s.%s" % (kind, f["id"])
            if f["id"] == "NONE":
                out.drop(key, "none")
                continue
            out.add(key, "format", "formats", {**f, "modes": {"direction": ["read", "write"]}},
                    _roots=src.files("imbuf/movie/"))
    out.add("format.blend", "format", "formats", {"id": "blend", "name": ".blend files", "modes": {"direction": ["read", "write"]}},
            _roots=src.files("blenloader/"))
    for c in raw["colors"]:
        rec = {"id": c["id"], "modes": {"display": c["displays"], "look": c["looks"]}}
        rec["modes"] = {k: v for k, v in rec["modes"].items() if len(v) > 1}
        out.add("view_transform." + c["id"], "view_transform", "render", rec, _roots=src.files("imbuf/opencolorio/"))


def python(out, raw, src):
    for m in raw["python"]:
        rec = {"id": m["id"], "modes": {"members": m["members"]} if len(m["members"]) > 1 else {}}
        out.add("python." + m["id"], "python", "python", rec, _roots=src.python_module(m))
    for a in raw["assets"]:
        out.drop("asset.%s.%s" % (a["kind"], a["id"]), "composed")


def build(raw, src):
    out = List()
    for step in (operators, nodes, typed, enums, interface, render, formats, python):
        step(out, raw, src)
    return out
