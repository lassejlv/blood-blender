# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes what the real Blender knows about its nodes:

    table_nodes.blood      one line of JSON for each node type: colour, width, sockets with limits, which
                           sockets a setting shows, how high Blender draws it
    table_menus.blood      the Add menus
    nodes/shader.blood     the shader nodes as types of the registry
    nodes/texture.blood    the texture nodes in the same way

    xvfb-run -a -s "-screen 0 1920x1080x24 -dpi 96" ~/blender/blender --factory-startup --python-exit-code 1 -P pkg/node_editor/tools/nodes.py
    tools/wire/wire
"""
import contextlib
import io
import itertools
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent.parent
ROOT = HERE.parent.parent
sys.argv = [sys.argv[0], "--", "none"]
with contextlib.suppress(SystemExit):
    exec(compile((ROOT / "tools/scaffold/scaffold.py").read_text().replace("\nmain()\n", "\n"), "scaffold", "exec"))

COMBOS = 20000
TREES = {"ShaderNodeTree": "S", "GeometryNodeTree": "G", "CompositorNodeTree": "C", "TextureNodeTree": "T"}


def subclasses(c):
    for s in c.__subclasses__():
        yield s
        yield from subclasses(s)


def node_types():
    names = sorted({c.bl_rna.identifier for c in subclasses(bpy.types.Node)} | {
        n for n in dir(bpy.types) if re.match("(ShaderNode|GeometryNode|FunctionNode|CompositorNode|TextureNode|Node)[A-Z]", n)})
    # Those that no tree takes, as the types others are made from, drop out when they are tried.
    return [n for n in names if isinstance(getattr(bpy.types, n), type) and issubclass(getattr(bpy.types, n), bpy.types.Node) and "Internal" not in n]


def trees():
    out = {}
    for kind in TREES:
        out[kind] = bpy.data.node_groups.new("probe " + kind, kind)
    return out


def number(x):
    if isinstance(x, bool):
        return x
    if isinstance(x, float):
        if math.isinf(x) or abs(x) > 3e38:
            return None
        return float(f32(x))
    return x


def value(s):
    v = getattr(s, "default_value", None)
    if v is None or isinstance(v, bpy.types.ID):
        return None
    if hasattr(v, "__len__") and not isinstance(v, str):
        return [number(x) for x in v]
    return number(v)


PROBE = {}


def limits(node, s):
    """Limits and unit of the socket, from an interface socket made after it."""
    t = PROBE.setdefault("tree", bpy.data.node_groups.new("limits", "GeometryNodeTree"))
    kind = {"INT_VECTOR": "NodeSocketIntVector"}.get(s.type)
    base = re.match("NodeSocket(Float|Int|Vector|String|Color|Bool)", s.bl_idname)
    if not base:
        return {}
    try:
        i = t.interface.new_socket("x", socket_type="NodeSocket" + base[1])
        i.from_socket(node, s)
    except Exception:
        return {}
    out = {}
    sub = getattr(i, "subtype", "NONE")
    if sub != "NONE":
        out["u"] = sub.lower()
    if base[1] in ("Float", "Int", "Vector"):
        big = 2147483647 if base[1] == "Int" else 3e38
        for key, x in (("a", i.min_value), ("b", i.max_value)):
            if abs(x) < min(big, 3e38) and not (base[1] != "Int" and abs(x) >= 1e38) and abs(x) not in (2147483647, 2147483648):
                out[key] = number(x)
    t.interface.remove(i)
    return out


def socket(node, s):
    out = {"i": s.identifier, "n": s.name, "t": s.type}
    v = value(s)
    if v is not None:
        out["v"] = v
    out.update(limits(node, s))
    if s.description:
        out["d"] = s.description
    if s.hide_value:
        out["h"] = 1
    if s.is_multi_input:
        out["m"] = 1
    if s.label and s.label != s.name:
        out["l"] = s.label
    return out


def settings(rna):
    skip = {p.identifier for p in bpy.types.Node.bl_rna.properties}
    return [p for p in rna.properties if p.identifier not in skip]


def choices(p):
    if p.type == "ENUM" and not p.is_enum_flag and not p.is_readonly:
        return [i.identifier for i in p.enum_items_static if i.identifier]
    if p.type == "BOOLEAN" and not p.is_array and not p.is_readonly:
        return [False, True]
    return None


def signature(node):
    side = lambda ss: "".join("0" if not s.enabled or s.is_unavailable else "1" for s in ss)
    names = tuple((s.identifier, s.name, s.type, s.label if s.label != s.name else "", s.is_multi_input, s.hide_value)
                  for ss in (node.inputs, node.outputs) for s in ss)
    return side(node.inputs), side(node.outputs), names


def variants(node):
    """For each combination of the settings that matter, which sockets there are."""
    props = [(p.identifier, choices(p)) for p in settings(node.bl_rna) if choices(p) and len(choices(p)) > 1]
    first = {k: getattr(node, k) for k, _ in props}
    while math.prod(len(c) for _, c in props) > COMBOS:
        props.remove(max(props, key=lambda p: len(p[1])))
    seen = {}
    for combo in itertools.product(*(c for _, c in props)):
        try:
            for (k, _), v in zip(props, combo):
                if getattr(node, k) != v:
                    setattr(node, k, v)
        except TypeError:
            continue
        seen[combo] = signature(node)
    for k, v in first.items():
        with contextlib.suppress(TypeError):
            setattr(node, k, v)
    return props, seen, first


def matter(props, seen):
    """The settings that change something, and the table for those alone."""
    keep = []
    for at in range(len(props)):
        groups = {}
        for combo, s in seen.items():
            groups.setdefault(combo[:at] + combo[at + 1:], set()).add(s)
        if any(len(g) > 1 for g in groups.values()):
            keep.append(at)
    table = {}
    for combo, s in seen.items():
        table.setdefault(tuple(combo[i] for i in keep), s)
    return [props[i][0] for i in keep], table


class Row(dict):
    __getattr__ = dict.get
    __setattr__ = dict.__setitem__


class Settings(list):
    def add(self):
        self.append(Row())
        return self[-1]


class Layout:
    def __init__(self, path, out):
        self.path, self.out = path, out
        self.operator_context = ""

    def operator(self, op, text="", **_):
        r = Row(op=op, text=text, settings=Settings(), use_transform=False)
        self.out.append((self.path, r))
        return r

    def separator(self, *a, **k):
        self.out.append((self.path, None))

    def menu(self, name, **_):
        cls = getattr(bpy.types, name, None) or MENUS.get(name)
        label = cls.bl_label
        self.out.append((self.path, label))
        draw(cls, Layout(self.path + "/" + label if self.path else label, self.out))

    def menu_contents(self, *_):
        pass

    def template_node_asset_menu_items(self, **_):
        pass

    def __getattr__(self, _):
        return lambda *a, **k: self


MENUS = {}


class Proxy:
    def __init__(self, cls, layout):
        self.cls, self.layout = cls, layout

    def __getattr__(self, name):
        return getattr(self.cls, name)


CONTEXT = Row()


def draw(cls, layout):
    # A menu that add-ons appended to keeps its own function first.
    getattr(cls.draw, "_draw_funcs", [cls.draw])[0](Proxy(cls, layout), CONTEXT)


def menus():
    out = []
    roots = [("S", "OBJECT", "NODE_MT_shader_node_add_all", "ShaderNodeTree"), ("W", "WORLD", "NODE_MT_shader_node_add_all", "ShaderNodeTree"),
             ("G", "", "NODE_MT_geometry_node_add_all", "GeometryNodeTree"), ("C", "", "NODE_MT_compositor_node_add_all", "CompositorNodeTree"),
             ("T", "", "NODE_MT_texture_node_add_all", "TextureNodeTree")]
    for key, shader, root, tree in roots:
        space = Row(type="NODE_EDITOR", tree_type=tree, shader_type=shader, id_from=None, id=None, node_tree_sub_type="MODIFIER", texture_type="WORLD", edit_tree=None)
        got = []
        for search in (False, True):
            CONTEXT.clear()
            CONTEXT.update(space_data=space, engine="CYCLES", is_menu_search=search, blend_data=Row(node_groups=Row()), scene=bpy.context.scene,
                           preferences=bpy.context.preferences, tool_settings=bpy.context.tool_settings)
            rows = []
            draw(getattr(bpy.types, root), Layout("", rows))
            got.append(rows)
        entry = lambda r: (r["op"], r["text"], json.dumps(r["settings"]), r.get("type"), r.get("visible_output"), r.get("input_node_type"))
        plain = {(p, entry(r)) for p, r in got[0] if isinstance(r, dict)}
        lines = []
        for p, r in got[1]:
            if r is None:
                lines.append({"p": p})
            elif isinstance(r, str):
                lines.append({"p": p, "m": r})
            else:
                e = {"p": p, "n": r["text"]}
                if r["op"] != "node.add_node":
                    e["o"] = r["op"]
                for name, k in (("type", "t"), ("visible_output", "v"), ("input_node_type", "a"), ("output_node_type", "b"), ("add_default_geometry_link", "g")):
                    if r.get(name):
                        e[k] = r[name]
                if r["settings"]:
                    e["s"] = [[s["name"], s["value"]] for s in r["settings"]]
                if (p, entry(r)) not in plain:
                    e["x"] = 1
                lines.append(e)
        out.append((key, lines))
    return out


DECL = {}
UNNAMED = {}
FILES = {}


def declarations():
    """Panels and the order of sockets and buttons, read from the declaration in the C++ source."""
    base = Path.home() / "blender-src/source/blender/nodes"
    for f in base.glob("*/nodes/*.cc"):
        text = f.read_text()
        for q in re.finditer(r"add_input(?:<[^>]*(?:<[^>]*>)?[^>]*>)?\(([^;]*)", text):
            names = re.findall(r"\"([^\"]*)\"_ustr", q[1])
            if names and ".optional_label()" in q[1]:
                UNNAMED.setdefault(f.name, set()).update(names[:2])
        ids = re.findall(r'(?:_node_type_base|_node_type_base_custom)\(\s*&\w+,\s*"(\w+)"', text)
        m = re.search(r"static void (?:node_declare|\w*_declare)\(NodeDeclarationBuilder &b\)\s*\{(.*?)\n\}", text, re.S)
        for i in ids:
            FILES[i] = f.name
        if len(ids) != 1 or not m:
            continue
        body = re.sub(r"//.*|/\*.*?\*/", "", m[1], flags=re.S)
        if "use_custom_socket_order" not in body and "add_panel" not in body:
            continue
        items, panels = [], {}
        for s in re.split(r";", body):
            p = re.search(r"(?:(\w+)\s*=\s*)?(\w+)\s*\.\s*add_panel\(\s*\"([^\"]*)\"", s)
            if p:
                panels[p[1]] = p[3]
                items.append({"panel": p[3], "in": panels.get(p[2], ""), "closed": "default_closed(true)" in s})
                continue
            q = re.search(r"(\w+)\s*\.\s*add_(input|output)(?:<[^>]*(?:<[^>]*>)?[^>]*>)?\(\s*(?:[^\"]*?,\s*)?\"([^\"]*)\"_ustr(?:,\s*\"([^\"]*)\"_ustr)?", s)
            if q:
                items.append({q[2]: q[4] or q[3], "in": panels.get(q[1], ""), "same": "align_with_previous" in s, "toggle": "panel_toggle" in s})
                continue
            l = re.search(r"(\w+)\s*\.\s*(add_layout|add_default_layout|add_separator)\(", s)
            if l:
                items.append({l[2][4:]: 1, "in": panels.get(l[1], "")})
        DECL[ids[0]] = {"custom": "use_custom_socket_order" in body, "items": items}


def registered():
    text = subprocess.run(["grep", "-rhoE", r'IsNode\(id: "\w+"|IsGeoNode\(id: "\w+"', str(ROOT / "pkg"), "--include=*.blood", "--exclude-dir=node_editor"],
                          stdout=subprocess.PIPE).stdout.decode()
    return set(re.findall(r'"(\w+)"', text))


def struct_of(node):
    """The struct of a node type for the registry. Its sockets come from the table."""
    rna = node.bl_rna
    name = rna.identifier
    out = io.StringIO()
    props = [p for p in settings(rna) if not (p.type == "ENUM" and not [i for i in p.enum_items_static if i.identifier])]
    # Enums whose items depend on the file or the configuration hold their text.
    loose = [p for p in props if p.type == "ENUM" and not p.is_enum_flag and getattr(node, p.identifier) not in [i.identifier for i in p.enum_items_static]]
    props = [p for p in props if p not in loose]
    enum_free = {"enum": {}, "skip": set(), "readonly": False}
    with contextlib.redirect_stdout(out):
        declare(name, props, node, enum_free, head(rna.name, rna.description, "@core.IsNode(id: %s, name: %s)" % (quoted(name), quoted(rna.name))), [
            "impl core.NodeKind for %s {" % name,
            "    fn sockets(p: Self) -> core.Sockets { table_sockets(%s, core.Bag.of(p)) }" % quoted(name), "}"])
    text = out.getvalue()
    text = re.sub(r"    // (\w+): pointer of Image\n", r'    /// The image, by name\n    \1: str = "",' + "\n", text)
    text = re.sub(r"    // (\w+): pointer of (\w+)\n", lambda m: "    // %s: %s\n" % (m[1], m[2]) if m[2] not in POINTERS else
                  "    %s: core.Ptr = core.Ptr.NONE,\n" % m[1], text)
    for p in loose:
        at = text.index("pub struct %s {" % name)
        end = text.index("\n}\nimpl", at)
        text = text[:end] + "\n" + "\n".join(doc(p.description, "    ") + ["    %s: str = %s," % (p.identifier, quoted(getattr(node, p.identifier)))]) + text[end:]
    text = text.replace("    // color_ramp: ColorRamp\n", "    color_ramp: core.ColorRamp = core.ColorRamp {},\n")
    if not re.search(r": (str|core.ColorRamp) =|// (mapping|curve): CurveMapping", text[text.index("pub struct %s {" % name):]):
        text = text.replace("@derive(core.Rna, std.Default, core.IsNode)", "@derive(Copy, core.Rna, std.Default, core.IsNode)")
    mapping = next((getattr(node, k) for k in ("mapping", "curve") if hasattr(node, k)), None)
    if mapping:
        points = mapping.curves[0].points
        text = re.sub(r"    // (mapping|curve): CurveMapping\n", "    \\1: core.CurveMapping = core.CurveMapping.straight(%d, %s),\n" % (
            len(mapping.curves), f32(points[0].location[0])), text)
    return text


POINTERS = {"Object", "NodeTree", "ShaderNodeTree", "CompositorNodeTree", "Collection", "Material", "Scene", "Mask", "MovieClip", "Text", "Texture"}


def main():
    declarations()
    places = trees()
    has = registered()
    records, drawn = {}, []
    structs, textures = [], []
    for name in node_types():
        kinds, node = "", None
        for tree, key in TREES.items():
            try:
                n = places[tree].nodes.new(name)
            except RuntimeError:
                continue
            kinds += key
            node = node or n
            if node is not n:
                places[tree].nodes.remove(n)
        if node is None:
            # Outputs of materials, worlds and lights are refused in groups.
            for owner in (bpy.data.materials.new("m"), bpy.data.worlds.new("w"), bpy.data.lights.new("l", "POINT"), bpy.data.linestyles.new("s")):
                owner.use_nodes = True
                try:
                    node = owner.node_tree.nodes.new(name)
                    kinds = "S"
                    break
                except RuntimeError:
                    continue
        if node is None:
            print("no tree takes", name)
            continue
        rna = node.bl_rna
        props, seen, first = variants(node)
        keys, table = matter(props, seen)
        ins, outs = {s.identifier: socket(node, s) for s in node.inputs}, {s.identifier: socket(node, s) for s in node.outputs}
        base = signature(node)
        rec = {"c": node.color_tag, "k": kinds, "w": [node.bl_width_default, node.bl_width_min, node.bl_width_max], "n": rna.name, "d": rna.description}
        if keys and name not in has and name.startswith(("Shader", "Compositor", "Texture")):
            # Sockets that appear only with other settings: make them once to know them.
            orders = set()
            for combo in table:
                for k, v in zip(keys, combo):
                    setattr(node, k, v)
                for s in node.inputs:
                    ins.setdefault(s.identifier, socket(node, s))
                for s in node.outputs:
                    outs.setdefault(s.identifier, socket(node, s))
            # RNA gives other defaults than a new node has.
            for k, v in first.items():
                if k in keys:
                    setattr(node, k, v)
        if keys:
            shapes, rows = [], []
            for combo, (i, o, names) in table.items():
                labels = {}
                count = len(i)
                for at, (ident, label, type_, shown, multi, hidden) in enumerate(names):
                    was = (ins if at < count else outs).get(ident)
                    if was and (label, type_) != (was["n"], was["t"]):
                        labels[("i" if at < count else "o") + ident] = [label, type_] if type_ != was["t"] else [label]
                on = [[names[j][0] for j in range(count) if i[j] == "1"], [names[count + j][0] for j in range(len(o)) if o[j] == "1"]]
                shape = json.dumps(on + ([labels] if labels else []))
                if shape not in shapes:
                    shapes.append(shape)
                rows.append(["|".join(str(x) for x in combo), shapes.index(shape)])
            rec["vary"] = keys
            rec["shapes"] = [json.loads(s) for s in shapes]
            rec["cases"] = {k: v for k, v in rows}
        for ident in UNNAMED.get(FILES.get(name), ()):
            if ident in ins:
                ins[ident]["q"] = 1
        rec["i"], rec["o"] = list(ins.values()), list(outs.values())
        off = [s for s in (j for j, b in enumerate(base[0]) if b == "0")]
        if off and not keys:
            rec["off"] = [node.inputs[j].identifier for j in off]
        if name in DECL:
            rec["decl"] = DECL[name]
        records[name] = rec
        if name not in has:
            if name.startswith("ShaderNode"):
                structs.append(struct_of(node))
            if name.startswith("TextureNode"):
                textures.append(struct_of(node))
        if "S" in kinds and name not in has and "ShaderNode" not in name and name.startswith("Node") is False:
            print("shader tree also takes", name)
    measure(records)
    lines = ["%s\t%s" % (k, json.dumps(v, separators=(",", ":"), ensure_ascii=False)) for k, v in sorted(records.items())]
    rows = ["%s\t%s" % (key, json.dumps(r, separators=(",", ":"), ensure_ascii=False)) for key, some in menus() for r in some]
    note = "// SPDX-License-Identifier: GPL-3.0-or-later\n// Written by tools/nodes.py from Blender 5.3.1.\nnamespace node_editor\n"
    for name, text, about in (("nodes", lines, "The node types: a name, a tab, and what `Kind` reads."), ("menus", rows, "The Add menus: a tree, a tab, and what `MenuEntry` reads.")):
        (HERE / ("table_%s.blood" % name)).write_text(note + "\n/// %s\npriv const %s: str = r##\"\n%s\n\"##\n" % (about, name.upper(), "\n".join(text)))
    note = ("// SPDX-License-Identifier: GPL-3.0-or-later\n// Written by tools/nodes.py from Blender 5.3.1: the shader nodes, "
            "source/blender/nodes/shader/nodes.\nnamespace node_editor\n\n")
    (HERE / "nodes").mkdir(exist_ok=True)
    (HERE / "nodes/shader.blood").write_text(note + "\n".join(structs))
    (HERE / "nodes/texture.blood").write_text(note.replace("shader", "texture") + "\n".join(textures))
    print(len(records), "nodes,", len(structs) + len(textures), "structs")


def measure(records):
    """How high Blender draws each node, for every combination of settings that changes its sockets."""
    window = bpy.context.window_manager.windows[0]
    area = max(window.screen.areas, key=lambda a: a.width * a.height)
    area.type = "NODE_EDITOR"
    space = area.spaces.active
    for tree, key in TREES.items():
        mine = [n for n, r in records.items() if r["k"][0] == key]
        if not mine:
            continue
        area.ui_type = tree
        t = bpy.data.node_groups.new("measure", tree)
        nodes = []
        for name in mine:
            r = records[name]
            combos = [c.split("|") for c in r.get("cases", {})] or [None]
            for combo in combos[:400]:
                try:
                    n = t.nodes.new(name)
                except RuntimeError:
                    break
                if combo:
                    for k, v in zip(r["vary"], combo):
                        setattr(n, k, {"True": True, "False": False}.get(v, v))
                nodes.append((name, "|".join(combo) if combo else None, n))
        space.pin = True
        space.node_tree = t
        with bpy.context.temp_override(window=window, area=area, region=next(g for g in area.regions if g.type == "WINDOW")):
            bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=2)
        for name, combo, n in nodes:
            h = round(n.dimensions[1], 3)
            if combo is None:
                records[name]["h"] = h
            else:
                records[name].setdefault("hs", {})[combo] = h
        for name in mine:
            hs = records[name].get("hs")
            if hs and len(set(hs.values())) == 1:
                records[name]["h"] = next(iter(hs.values()))
                del records[name]["hs"]


def start():
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        sys.stdout.flush()
        import os
        os._exit(1)
    sys.stdout.flush()
    import os
    os._exit(0)


bpy.app.timers.register(start, first_interval=0.5)
