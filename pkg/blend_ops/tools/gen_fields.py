# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes fields.blood: where each property of the document is stored in a .blend file. The field and
flag come from the rna_*.cc sources of Blender, the numbers of enum items from the real Blender.

    ~/blender/blender -b --factory-startup -P pkg/blend_ops/tools/gen_fields.py -- ~/blender-src
"""
import glob
import os
import re
import sys

import bpy

SRC = sys.argv[sys.argv.index("--") + 1]
HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.join(HERE, "..", "..", "..")

# Struct of the document, type in RNA, struct in the file.
TYPES = [("Object", "Object", "Object"), ("Light", "Light AreaLight SpotLight SunLight PointLight", "Light"), ("Camera", "Camera", "Camera"), ("DepthOfField", "CameraDOFSettings", "CameraDOFSettings"),
         ("Material", "Material", "Material"), ("World", "World", "World"), ("Collection", "Collection", "Collection"), ("Mesh", "Mesh", "Mesh"), ("Curve", "Curve TextCurve", "Curve"),
         ("TextSettings", "TextCurve Curve", "Curve"), ("Spline", "Spline", "Nurb"), ("Scene", "Scene", "Scene"), ("RenderSettings", "RenderSettings", "RenderData"),
         ("SceneEevee", "SceneEEVEE", "SceneEEVEE"), ("RaytraceEevee", "RaytraceEEVEE", "RaytraceEEVEE"),
         ("UnitSettings", "UnitSettings", "UnitSettings"), ("ToolSettings", "ToolSettings", "ToolSettings"), ("Cursor", "View3DCursor", "View3DCursor"),
         ("TimelineMarker", "TimelineMarker", "TimeMarker"), ("ViewLayer", "ViewLayer", "ViewLayer"), ("LayerCollection", "LayerCollection", "LayerCollection"), ("Modifier", "Modifier", "ModifierData"),
         ("GreasePencilData", "GreasePencil", "GreasePencil"), ("GreasePencilDataLayer", "GreasePencilLayer", "GreasePencilLayer"), ("GreasePencilMaterial", "MaterialGPencilStyle", "MaterialGPencilStyle")]
NODE = ("hide", "lock", "select", "use_onion_skinning", "use_masks", "channel_color")
SKIP = {("Material", "node_tree"), ("World", "node_tree"), ("Light", "node_tree"), ("Object", "modifiers"), ("Object", "material_slots"), ("Mesh", "attributes"), ("Mesh", "materials"), ("Curve", "splines"), ("Curve", "materials"), ("Curve", "text"), ("Curve", "kind"), ("TextSettings", "body"), ("Modifier", "type"), ("Object", "mode"), ("Material", "is_grease_pencil"),
        # What a simulation found out, not settings.
        ("CLOTH", "hair_grid_min"), ("CLOTH", "hair_grid_max"), ("CLOTH", "hair_grid_resolution"), ("OCEAN", "is_cached"),
        # Layers and groups share these; they are in a table of their own.
        *(("GreasePencilDataLayer", id) for id in NODE)}


def constants():
    """Every enum value of the DNA headers that can be worked out."""
    out = {"true": 1, "false": 0}
    for path in glob.glob(SRC + "/source/blender/makesdna/DNA_*.h"):
        text = re.sub(r"/\*.*?\*/|//[^\n]*", "", open(path).read(), flags=re.S)
        for body in re.findall(r"enum\s+(?:class\s+)?\w*\s*(?::\s*\w+\s*)?\{(.*?)\}", text, flags=re.S):
            last = -1
            body = re.sub(r"^\s*#.*$", "", body, flags=re.M)
            for item in body.split(","):
                item = item.strip()
                m = re.match(r"^(\w+)(?:\s*=\s*(.+))?$", item, flags=re.S)
                if not m:
                    continue
                if m.group(2):
                    e = re.sub(r"\b(\d+)[uUlL]+\b", r"\1", m.group(2))
                    e = re.sub(r"static_cast<[\w ]+>", "", e)
                    e = re.sub(r"\b(?:u?int|short|char)\(", "(", e)
                    e = re.sub(r"[A-Za-z_]\w*", lambda k: str(out.get(k.group(0), "None")), e)
                    try:
                        last = eval(e, {})
                    except Exception:
                        continue
                else:
                    last += 1
                out[m.group(1)] = last
        for name, value in re.findall(r"#\s*define\s+(\w+)\s+\(?(\d+\s*<<\s*\d+|\d+)\)?\s*$", text, flags=re.M):
            out.setdefault(name, eval(value))
    return out


def rows():
    """Property definitions in the sources: struct in RNA (or function), property, call, arguments."""
    out = {}
    for path in glob.glob(SRC + "/source/blender/makesrna/intern/rna_*.cc"):
        text = re.sub(r"/\*.*?\*/|//[^\n]*", "", open(path).read(), flags=re.S)
        struct, prop = "?", None
        for m in re.finditer(r"RNA_def_struct\(\s*brna,\s*\"(\w+)\"|RNA_def_(?:property|boolean|enum|enum_flag|int|float|string)(?:_vector|_array|_factor|_distance|_rotation|_color|_matrix|_translation|_file_path)?\(\s*srna,\s*\"(\w+)\"|RNA_def_property_(\w+?_sdna)\((.*?)\);|^(?:static )?void (\w+)\(|RNA_def_property_(\w+)_funcs\((.*?)\);", text, flags=re.S | re.M):
            if m.group(1):
                struct = m.group(1)
            elif m.group(5):
                struct = "?" + m.group(5)
            elif m.group(2):
                prop = out.setdefault((struct, m.group(2)), {"sdna": None, "funcs": None, "file": os.path.basename(path)})
            elif m.group(3) and prop and not prop["sdna"]:
                prop["sdna"] = (m.group(3), [a.strip().strip('"') for a in re.split(r",(?![^()]*\))", m.group(4))][1:])
            elif m.group(6) and prop:
                prop["funcs"] = [a.strip().strip('"') for a in m.group(7).split(",")][1:]
    return out


def structs():
    """Which struct of the file each RNA type stands for."""
    out = []
    for path in glob.glob(SRC + "/source/blender/makesrna/intern/rna_*.cc"):
        for rna, rest in re.findall(r"RNA_def_struct\(\s*brna,\s*\"(\w+)\"(.*?)(?=RNA_def_struct\(\s*brna|\Z)", open(path).read(), flags=re.S):
            m = re.search(r"RNA_def_struct_sdna\(srna,\s*\"(\w+)\"\)", rest)
            out.append({"rna": rna, "struct": m.group(1) if m else rna})
    return out


def declared():
    """The fields of the structs of the document: struct, field, type."""
    out = {}
    for path in glob.glob(TOP + "/pkg/core/types/*.blood") + [TOP + "/pkg/core/bag.blood"]:
        for name, body in re.findall(r"^pub struct (\w+) \{\n(.*?)^\}", open(path).read(), flags=re.S | re.M):
            out[name] = re.findall(r"^    (?:pub )?(\w+): ([^=]+?)(?: = .*)?,$", body, flags=re.M)
    return out


def number(word):
    v = CONST.get(word)
    return v if v is not None else eval(word, {})


CONST, ROWS, FIELDS, STRUCTS = constants(), rows(), declared(), structs()

# Whether a panel is open: rna_def_modifier_panel_open_prop.
for owner, body in re.findall(r"^static void (\w+)\([^)]*\)\n\{\n(.*?)^\}", open(SRC + "/source/blender/makesrna/intern/rna_modifier.cc").read(), flags=re.S | re.M):
    for rna in re.findall(r"RNA_def_struct\(brna, \"(\w+)\"", body)[:1]:
        for name, bit in re.findall(r"rna_def_modifier_panel_open_prop\(srna, \"(\w+)\", (\w+)\)", body):
            ROWS[rna, name] = {"sdna": ("boolean_sdna", ["nullptr", "modifier.layout_panel_open_flag", str(1 << number(bit))]), "funcs": None, "file": ""}

# The function that defines this one gets the field and the flag as arguments.
for name, field in (("Edit", "edit_flags"), ("Mix", "flag"), ("Proximity", "proximity_flags")):
    ROWS["VertexWeight%sModifier" % name, "invert_mask_vertex_group"] = {"sdna": ("boolean_sdna", ["nullptr", field, "MOD_WVG_%s_INVERT_VGROUP_MASK" % name.upper()]), "funcs": None, "file": ""}

# What the sources do not say in a way that can be read here: struct and field, places in the file.
BY_HAND = {("Object", "rotation_axis_angle"): "rotAngle rotAxis[0] rotAxis[1] rotAxis[2]", ("Cursor", "rotation_axis_angle"): "rotation_angle rotation_axis[0] rotation_axis[1] rotation_axis[2]",
           ("Object", "parent_vertices"): "par1 par2 par3", ("Light", "color"): "r g b", ("Material", "diffuse_color"): "r g b a", ("Material", "specular_color"): "specr specg specb", ("World", "color"): "horr horg horb"}
NOT_FIELDS = re.compile(r"^(Vec<|RenderSettings|SceneEevee|RaytraceEevee|UnitSettings|ToolSettings|Cursor|Collection|DepthOfField|TextSettings|TextCharacterFormat|LightLinking|Bag|Modifier|GreasePencilMaterial$)")


def text(s):
    return '"' + s + '"'


def find(rna, name):
    for r in rna.split():
        if (r, name) in ROWS:
            return ROWS[r, name]
    if rna.endswith("Modifier"):
        # Several modifiers have the same mask, texture and subdivision settings.
        return next((v for (owner, prop), v in ROWS.items() if prop == name and owner.startswith("?") and v["file"] == "rna_modifier.cc"), None)
    # A property that several types share is defined in a function of its own.
    shared = [v for (owner, prop), v in ROWS.items() if prop == name and owner.startswith("?") and any(r.lower()[:5] in owner.replace("_", "") or r.lower()[:5] in v["file"].replace("_", "") for r in rna.split())]
    return shared[0] if shared else None


missing, tables = [], []
HEADER = "".join(re.sub(r"/\*.*?\*/|//[^\n]*", "", open(p).read(), flags=re.S) for p in sorted(glob.glob(SRC + "/source/blender/makesdna/DNA_*.h")))


def struct_body(struct):
    return re.search(r"^struct %s (?::[^{]*)?\{\n(.*?)^\};" % struct, HEADER, flags=re.S | re.M).group(1)


def table(core, rna, const, fields, struct):
    props = {}
    for r in reversed(rna.split()):
        props.update({p.identifier: p for p in getattr(bpy.types, r).bl_rna.properties})
    lines = []
    for name, kind in fields:
        if (core, name) in SKIP or NOT_FIELDS.match(kind):
            continue
        r, p = find(rna, name), props.get(name)
        if r is None or p is None or p.type == "POINTER" and kind not in ("Ptr", "core.Ptr"):
            missing.append("%s.%s: %s" % (core, name, kind))
            continue
        call, args = r["sdna"] or ("", ["nullptr", name])
        where, how = BY_HAND.get((core, name), args[1]), ".Number"
        where = re.sub(r"\[([A-Z]\w+)\]", lambda m: "[%d]" % number(m.group(1)), where)
        if kind == "bool":
            how = (".Clear(%d)" if "negative" in call else ".Set(%d)") % number(args[2]) if len(args) > 2 and args[2] != "0" else ".Truth"
        elif kind == "[bool; 3]":
            how = ".Three(%d)" % number(args[2])
        elif kind == "math.Mat4":
            how = ".Matrix"
        elif (core, name) == ("Curve", "offset"):
            how = ".Width"
        elif name == "active_material_index":
            how = ".FromOne"
        elif kind in ("Ptr", "core.Ptr"):
            how = ".Pointer"
        elif kind == "str":
            how = ".Text"
        elif (core, name) == ("RenderSettings", "engine"):
            how = ".Name(%s)" % text("BLENDER_EEVEE BLENDER_WORKBENCH CYCLES")
        elif p.type == "ENUM" and p.is_enum_flag:
            how = ".Flags(%s)" % text(" ".join("%s=%d" % (i.identifier, i.value) for i in p.enum_items))
        elif p.type == "ENUM":
            items = [(i.identifier, i.value) for i in p.enum_items]
            mask = 0
            # A function picks this one out of the flags.
            if "bitflag" in call or (core, name) == ("SHRINKWRAP", "cull_face"):
                for _, v in items:
                    mask |= v
            how = ".Choice(%d, %s)" % (mask, text(" ".join("%s=%d" % i for i in items)))
        # Without a call the names should be the same. When they are not, a function works it out.
        if not all(re.search(r"\b%s\b" % re.match(r"\w+", w).group(0), struct_body(struct)) for w in where.split()):
            missing.append("%s.%s: no %s in %s" % (core, name, where, struct))
            continue
        if how == ".Text" and "." not in where and not re.search(r"\bchar %s\[" % where, struct_body(struct)):
            missing.append("%s.%s: %s is not text in %s" % (core, name, where, struct))
            continue
        lines.append("    Field { id: %s, at: %s, how: %s }," % (text(name), text(where), how))
    tables.append("priv const %s: [Field; %d] = [\n%s\n]\n" % (const, len(lines), "\n".join(lines)))


    return const


# Every modifier a mesh or a Grease Pencil can have, with Blender's type and struct for each, also those this program
# does not have yet: porting one must not need a change here.


def modifier_fields(id, rna, struct, base_type=bpy.types.Modifier):
    """The properties the struct has a place for, with the type the document would give them."""
    base = {p.identifier for p in base_type.bl_rna.properties}
    body = struct_body(struct)
    out = []
    for p in getattr(bpy.types, rna).bl_rna.properties:
        r = find(rna, p.identifier)
        if p.identifier in base or r is None or p.type == "COLLECTION":
            continue
        call, args = r["sdna"] or ("", ["nullptr", p.identifier])
        # A call that belongs to a property defined in another way after this one.
        if call and not call.replace("negative_", "").startswith({"INT": "int", "FLOAT": "float", "BOOLEAN": "boolean", "ENUM": "enum", "STRING": "string", "POINTER": "pointer"}[p.type]):
            continue
        if args[0] != "nullptr" or not re.search(r"\b%s\b" % re.match(r"\w+", args[1]).group(0), body):
            continue
        size = getattr(p, "array_length", 0)
        if p.type == "POINTER":
            if not issubclass(getattr(bpy.types, p.fixed_type.identifier), bpy.types.ID):
                continue
            kind = "Ptr"
        elif p.type == "BOOLEAN":
            kind = "bool" if size == 0 else "[bool; %d]" % size
            if size not in (0, 3) or size == 3 and len(args) < 3:
                continue
        elif p.type == "STRING":
            # In a struct inside, such as the influence of a Grease Pencil modifier, or in this one.
            if not re.search(r"\bchar %s\[" % args[1].split(".")[-1], HEADER if "." in args[1] else body):
                continue
            kind = "str"
        else:
            kind = "math.Mat4" if size == 16 else p.type
        out.append((p.identifier, kind))
    return out


def generate():
    for core, rna, dna in TYPES:
        table(core, rna, re.sub(r"(?<!^)(?=[A-Z])", "_", core).upper(), FIELDS[core], dna)
    table("GreasePencilLayerGroup", "GreasePencilTreeNode", "GREASE_PENCIL_NODE", [f for f in FIELDS["GreasePencilLayerGroup"] if f[0] in NODE], "GreasePencilLayerTreeNode")
    bpy.ops.object.grease_pencil_add(type="EMPTY")
    pencil = bpy.context.object
    bpy.ops.mesh.primitive_cube_add()
    known = []
    for item in bpy.types.Modifier.bl_rna.properties["type"].enum_items:
        id = item.identifier
        rna = None
        for owner in (bpy.context.object, pencil):
            try:
                rna = rna or owner.modifiers.new("x", id).bl_rna.identifier
            except (AttributeError, RuntimeError, TypeError):
                pass
            owner.modifiers.clear()
        if not rna:
            continue
        struct = next(r["struct"] for r in STRUCTS if r["rna"] == rna)
        table(id, rna, "M_" + id, modifier_fields(id, rna, struct), struct)
        known.append((id, struct, "M_" + id))
    known.sort()
    tables.append("/// The settings of a modifier.\npriv fn read_modifier(f: blendfile.File, at: blendfile.At, id: str, links: Links) -> Vec<(str, core.Value)> fails { blendfile.BlendError } {\n    match id {\n%s\n        _ => [],\n    }\n}\n" % "\n".join('        "%s" => read_fields(f, at, %s, links)?,' % (k[0], k[2]) for k in known))
    tables.append("priv fn write_modifier(mut f: blendfile.File, at: blendfile.At, id: str, settings: core.Bag, links: Links) fails { blendfile.BlendError } {\n    match id {\n%s\n        _ => {},\n    }\n}\n" % "\n".join('        "%s" => write_struct(mut f, at, %s, settings, links)?,' % (k[0], k[2]) for k in known))
    tables.append("/// The struct of a modifier in a file. Empty for one no object here can have.\npriv fn modifier_struct(id: str) -> str {\n    match id {\n%s\n        _ => \"\",\n    }\n}\n" % "\n".join('        "%s" => "%s",' % k[:2] for k in known))
    items = [(i.identifier, i.value) for i in bpy.types.Modifier.bl_rna.properties["type"].enum_items]
    tables.append('/// All modifiers of Blender with their numbers.\npriv const MODIFIER_IDS: str = "%s"\n' % " ".join("%s=%d" % i for i in items))

    with open(os.path.join(HERE, "..", "fields.blood"), "w") as f:
        f.write("// SPDX-License-Identifier: GPL-3.0-or-later\n// Written by tools/gen_fields.py from makesrna and the real Blender 5.3.1. Do not edit.\n\nnamespace blend_ops\n\n" + "\n".join(tables))
    for m in missing:
        print("MISSING", m)
    print("DONE", sum(t.count("Field { id") for t in tables))


if __name__ == "__main__":
    generate()
