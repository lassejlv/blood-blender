# SPDX-License-Identifier: GPL-3.0-or-later
"""Prints Blood declarations for Blender operators, modifiers, nodes and data types, with the names,
defaults, limits, units, descriptions and enum items that the real Blender has.

    ~/blender/blender -b --factory-startup -P tools/scaffold/scaffold.py -- operator mesh.extrude_region_move ...
    ... -- modifier BEVEL ...
    ... -- node GeometryNodeMeshCube ...
    ... -- type Object location rotation_euler scale     (these properties, or all without a list)

Options, after the names:
    --enum align=ops.Align    use an existing enum for this property instead of declaring one
    --skip name               leave a property out

Pointer and collection properties are printed as comments: they need a decision.
"""
import re
import struct
import sys

import bpy

FLT = 3.4e38
INT = 2147483647


def f32(x):
    for digits in range(1, 18):
        text = "%.*g" % (digits, x)
        if struct.pack("f", float(text)) == struct.pack("f", x):
            break
    if 1e-5 <= abs(x) < 1e7:
        text = ("%.*f" % (12, float(text))).rstrip("0")
        text += "0" if text.endswith(".") else ""
    return text if re.search(r"[.e]", text) else text + ".0"


def f32_blood(x):
    if x in (float("inf"), float("-inf")):
        return "std.f32.INFINITY" if x > 0 else "std.f32.NEG_INFINITY"
    text = f32(x)
    if "e" in text and "." not in text:
        text = text.replace("e", ".0e")
    return text.replace("e+", "e")


def camel(identifier):
    return "".join(w[:1].upper() + w[1:].lower() for w in re.split(r"[^A-Za-z0-9]+", identifier) if w)


def variant(identifier):
    name = camel(identifier) or "None_"
    return "N" + name if name[0].isdigit() else name


def upper_snake(name):
    """What core.Rna makes of a variant's name."""
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).upper()


def title(identifier):
    return " ".join(w[:1].upper() + w[1:].lower() for w in identifier.split("_"))


def quoted(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("$", "$$") + '"'


def doc(text, indent):
    text = " ".join(text.split())
    return ["%s/// %s" % (indent, text)] if text else []


def attribute(pairs, indent):
    return ["%s@core.Rna(%s)" % (indent, ", ".join("%s: %s" % p for p in pairs))] if pairs else []


def enum(name, prop, default):
    items = list(prop.enum_items_static) or list(prop.enum_items)
    items = [i for i in items if i.identifier]
    out = []
    if prop.is_enum_flag:
        out += ["@derive(Copy, Eq, Show, core.Rna, std.Default)", "@core.Rna(flags: true)", "pub struct %s {" % name]
        for i in items:
            field = re.sub(r"[^a-z0-9]+", "_", i.identifier.lower())
            field = "n" + field if field[0].isdigit() else field
            pairs = [("name", quoted(i.name))] if i.name and i.name != title(i.identifier) else []
            if field.upper() != i.identifier:
                pairs.insert(0, ("id", quoted(i.identifier)))
            out += doc(i.description, "    ") + attribute(pairs, "    ")
            out.append("    %s: bool = %s," % (field, "true" if i.identifier in default else "false"))
    else:
        out += ["@derive(Copy, Eq, Show, core.Rna, std.Default)", "pub enum %s {" % name]
        for i in items:
            v = variant(i.identifier)
            pairs = [("name", quoted(i.name))] if i.name and i.name != title(i.identifier) else []
            if upper_snake(v) != i.identifier:
                pairs.insert(0, ("id", quoted(i.identifier)))
            out += doc(i.description, "    ") + attribute(pairs, "    ")
            if i.identifier == default:
                out.append("    @std.Default(default)")
            out.append("    %s," % v)
        if default not in [i.identifier for i in items] and items:
            out.insert(3 if out[2].strip().startswith("///") else 2, "    @std.Default(default)")
    return out + ["}", ""]


VECTORS = {2: "math.Vec2", 3: "math.Vec3", 4: "math.Vec4"}


def field(owner, prop, value, enums, options):
    """The lines that declare one property."""
    name, indent = prop.identifier, "    "
    pairs = []
    if prop.name and prop.name != title(name):
        pairs.append(("name", quoted(prop.name)))
    array = getattr(prop, "is_array", False)
    if prop.type in ("POINTER", "COLLECTION"):
        kind = prop.fixed_type.identifier if prop.fixed_type else "?"
        return ["    // %s: %s of %s" % (name, prop.type.lower(), kind)]
    if prop.type in ("FLOAT", "INT"):
        show = f32 if prop.type == "FLOAT" else str
        limit = FLT if prop.type == "FLOAT" else INT
        for key, raw, hard in (("min", prop.hard_min, None), ("max", prop.hard_max, None),
                               ("soft_min", prop.soft_min, prop.hard_min), ("soft_max", prop.soft_max, prop.hard_max)):
            if abs(raw) < limit and raw != hard:
                pairs.append((key, quoted(show(raw))))
        if prop.subtype not in ("NONE", "UNSIGNED"):
            pairs.append(("unit", quoted(prop.subtype.lower())))
    if prop.type == "STRING" and prop.subtype != "NONE":
        pairs.append(("unit", quoted(prop.subtype.lower())))
    if prop.is_hidden:
        pairs.append(("hidden", "true"))
    if options["readonly"] and prop.is_readonly:
        pairs.append(("readonly", "true"))
    if prop.type == "BOOLEAN":
        if array:
            type_, text = "[bool; %d]" % prop.array_length, "[%s]" % ", ".join(str(bool(v)).lower() for v in value)
        else:
            type_, text = "bool", str(bool(value)).lower()
    elif prop.type == "INT":
        if array:
            type_, text = "[i32; %d]" % prop.array_length, "[%s]" % ", ".join(str(v) for v in value)
        else:
            type_, text = "i32", str(value)
    elif prop.type == "FLOAT":
        if not array:
            type_, text = "f32", f32_blood(value)
        else:
            flat = [x for v in value for x in (v if hasattr(v, "__len__") else [v])]
            if prop.subtype == "QUATERNION" and len(flat) == 4:
                type_ = "math.Quat"
                text = "math.Quat { w: %s, x: %s, y: %s, z: %s }" % tuple(f32_blood(v) for v in flat)
            elif len(flat) in VECTORS and prop.subtype != "MATRIX":
                type_ = VECTORS[len(flat)]
                text = "%s { %s }" % (type_, ", ".join("%s: %s" % (a, f32_blood(v)) for a, v in zip("xyzw", flat)))
            else:
                type_, text = "[f32; %d]" % len(flat), "[%s]" % ", ".join(f32_blood(v) for v in flat)
    elif prop.type == "STRING":
        type_, text = "str", quoted(value or "")
    elif prop.type == "ENUM":
        type_ = options["enum"].get(name)
        if type_ is None:
            type_ = owner + camel(name)
            enums += enum(type_, prop, value)
        if prop.is_enum_flag:
            text = "%s {}" % type_
        else:
            known = [i.identifier for i in prop.enum_items]
            text = ".%s" % variant(value if value in known else (known[0] if known else "DEFAULT"))
    name = "r#" + name if name in ("type", "test", "mut", "move", "view", "fn", "loop", "match", "in", "use", "trait") and name != "type" else name
    return doc(prop.description, indent) + attribute(pairs, indent) + ["    %s: %s = %s," % (name, type_, text)]


def default_of(prop, instance):
    if instance is not None:
        try:
            v = getattr(instance, prop.identifier)
            return v[:] if getattr(prop, "is_array", False) and prop.type != "FLOAT" else v
        except Exception:
            pass
    if prop.type == "ENUM":
        return prop.default_flag if prop.is_enum_flag else prop.default
    if getattr(prop, "is_array", False):
        return list(prop.default_array)
    return getattr(prop, "default", None)


def declare(name, props, instance, options, head, tail):
    enums, lines = [], []
    for prop in props:
        if prop.identifier not in options["skip"]:
            lines += field(name, prop, default_of(prop, instance), enums, options)
    print("\n".join(enums + head + ["pub struct %s {" % name] + lines + ["}"] + tail) + "\n")


def own(rna, base):
    """The properties a type adds to its base type."""
    inherited = {p.identifier for p in base.bl_rna.properties} if base else {"rna_type"}
    return [p for p in rna.properties if p.identifier not in inherited]


def head(rna_name, description, mark):
    return doc(description or rna_name, "") + ["@derive(core.Rna, std.Default, %s)" % mark.split("(")[0][1:], mark]


def operator(idname, options):
    module, func = idname.split(".")
    rna = getattr(getattr(bpy.ops, module), func).get_rna_type()
    mark = "@ops.Op(id: %s, name: %s)" % (quoted(idname), quoted(rna.name))
    declare(camel(func), [p for p in rna.properties if p.identifier != "rna_type"], None, options,
            head(rna.name, rna.description, mark), [
                "impl ops.Operator for %s {" % camel(func),
                "    fn op_exec(mut c: ops.Context, p: Self) -> ops.Status fails { ops.Error } {",
                "        .Finished", "    }", "}"])


def modifier(kind, options):
    mesh = bpy.data.meshes.new("scaffold")
    instance = bpy.data.objects.new("scaffold", mesh).modifiers.new("scaffold", kind)
    if instance is None:
        sys.exit("a mesh cannot have the modifier " + kind)
    rna = instance.bl_rna
    item = bpy.types.Modifier.bl_rna.properties["type"].enum_items[kind]
    name = rna.identifier.removesuffix("Modifier")
    declare(name, own(rna, bpy.types.Modifier), instance, options,
            head(rna.name, rna.description, "@core.IsModifier(id: %s, name: %s)" % (quoted(kind), quoted(item.name))), [
                "impl core.ModifierKind for %s {" % name,
                "    fn modify(p: Self, c: core.ModifierContext, mut m: core.Mesh) fails { core.ModifierError } {",
                "    }", "}"])


def socket_value(s):
    value = getattr(s, "default_value", None)
    if isinstance(value, bool):
        return ".Bool(%s)" % str(value).lower()
    if isinstance(value, int):
        return ".Int(%d)" % value
    if isinstance(value, float):
        return ".Single(%s)" % f32_blood(value)
    if isinstance(value, str):
        return ".Str(%s)" % quoted(value)
    if hasattr(value, "__len__"):
        return ".List([%s])" % ", ".join(".Single(%s)" % f32_blood(v) for v in value)
    return ".None"


def node(idname, options):
    trees = {"Geometry": "GeometryNodeTree", "Shader": "ShaderNodeTree", "Compositor": "CompositorNodeTree",
             "Function": "GeometryNodeTree", "Texture": "TextureNodeTree"}
    kind = next((t for p, t in trees.items() if idname.startswith(p)), "GeometryNodeTree")
    instance = bpy.data.node_groups.new("scaffold", kind).nodes.new(idname)
    rna = instance.bl_rna
    def sockets(side):
        out = []
        for s in side:
            kind = {"RGBA": "Rgba"}.get(s.type, camel(s.type))
            line = "core.Socket { name: %s, identifier: %s, type: .%s" % (quoted(s.name), quoted(s.identifier), kind)
            if s.identifier == s.name:
                line = "core.socket(%s, .%s, %s)" % (quoted(s.name), kind, socket_value(s))
            else:
                line += ", default_value: %s }" % socket_value(s)
            out.append("                %s," % line)
        return out or []

    lines = ["impl core.NodeKind for %s {" % idname, "    fn sockets(p: Self) -> core.Sockets {", "        core.Sockets {",
             "            inputs: ["] + sockets(instance.inputs) + ["            ],", "            outputs: ["] + sockets(instance.outputs)
    lines += ["            ],", "        }", "    }"]
    if not idname.startswith("Shader"):
        lines += ["    fn run(p: Self, mut c: core.NodeContext) fails { core.NodeError } {", "    }"]
    lines += ["}"]
    base = next((b for b in type(instance).__mro__[1:] if hasattr(b, "bl_rna")), bpy.types.Node)
    base = bpy.types.Node if base.bl_rna.identifier in ("NodeInternal", "Node") else base
    skip = {p.identifier for p in bpy.types.Node.bl_rna.properties}
    declare(idname, [p for p in rna.properties if p.identifier not in skip], instance, options,
            head(rna.name, rna.description, "@core.IsNode(id: %s, name: %s)" % (quoted(idname), quoted(rna.name))), lines)


INSTANCES = {
    "Object": lambda: bpy.data.objects.new("scaffold", None),
    "Mesh": lambda: bpy.data.meshes.new("scaffold"),
    "Camera": lambda: bpy.data.cameras.new("scaffold"),
    "Material": lambda: bpy.data.materials.new("scaffold"),
    "World": lambda: bpy.data.worlds.new("scaffold"),
    "Collection": lambda: bpy.data.collections.new("scaffold"),
    "Scene": lambda: bpy.data.scenes.new("scaffold"),
    "ViewLayer": lambda: bpy.data.scenes.new("scaffold").view_layers[0],
    "Curve": lambda: bpy.data.curves.new("scaffold", "CURVE"),
    "TextCurve": lambda: bpy.data.curves.new("scaffold", "FONT"),
    "Spline": lambda: bpy.data.curves.new("scaffold", "CURVE").splines.new("BEZIER"),
    "PointLight": lambda: bpy.data.lights.new("scaffold", "POINT"),
    "SunLight": lambda: bpy.data.lights.new("scaffold", "SUN"),
    "SpotLight": lambda: bpy.data.lights.new("scaffold", "SPOT"),
    "AreaLight": lambda: bpy.data.lights.new("scaffold", "AREA"),
}


def type_(name, wanted, options):
    rna = getattr(bpy.types, name).bl_rna
    instance = INSTANCES[name]() if name in INSTANCES else None
    props = [rna.properties[w] for w in wanted] if wanted else own(rna, bpy.types.ID if name in dir(bpy.types) else None)
    options["readonly"] = True
    declare(name, props, instance, options, doc(rna.description, "") + ["@derive(core.Rna, std.Default)"], [])


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    options = {"enum": {}, "skip": set(), "readonly": False}
    names = []
    while args:
        a = args.pop(0)
        if a == "--enum":
            key, value = args.pop(0).split("=")
            options["enum"][key] = value
        elif a == "--skip":
            options["skip"].add(args.pop(0))
        else:
            names.append(a)
    if len(names) < 2 or names[0] not in ("operator", "modifier", "node", "type"):
        sys.exit(__doc__)
    if names[0] == "type":
        type_(names[1], names[2:], options)
        return
    for name in names[1:]:
        {"operator": operator, "modifier": modifier, "node": node}[names[0]](name, options)


main()
