# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes node_table.blood: where a .blend file keeps each setting of each node type. Nothing is taken from
the source: every setting is changed in the real Blender, and what moves in memory is where it is kept.

    ~/blender/blender -b --factory-startup -P pkg/blend_ops/tools/gen_nodes.py
"""
import ctypes
import os
import re
import struct
import sys
import tempfile

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from dna import Blend  # noqa: E402

TREES = ["GeometryNodeTree", "ShaderNodeTree", "CompositorNodeTree", "TextureNodeTree"]
IDS = re.findall(r'idname: "(\w+)"', open(os.path.join(HERE, "..", "..", "blendfile", "nodes.blood")).read())
BASE = {p.identifier for p in bpy.types.NodeInternal.bl_rna.properties} | {"socket_value_update", "interface"}
INTS = {"char": "b", "uchar": "B", "short": "h", "ushort": "H", "int": "i", "int8_t": "b", "uint8_t": "B", "int16_t": "h", "uint16_t": "H", "int32_t": "i", "uint32_t": "I", "int64_t": "q", "uint64_t": "Q"}
BY_KIND = {"Object": "objects", "Collection": "collections", "Material": "materials", "Image": "images", "NodeTree": "node_groups", "Scene": "scenes", "Mask": "masks", "MovieClip": "movieclips",
           "Text": "texts", "Texture": "textures", "VectorFont": "fonts", "Sound": "sounds", "CacheFile": "cache_files"}
missing = []


def make_ids():
    bpy.data.masks.new("a")
    bpy.data.texts.new("a")
    bpy.data.textures.new("a", "NONE")
    bpy.data.images.new("a", 4, 4)
    for t in TREES:
        bpy.data.node_groups.new("Inner " + t, t)


def memory(at, size):
    return ctypes.string_at(at, size)


class Place:
    """A struct in memory that settings are kept in: letter, address, name of the struct."""

    def __init__(self, letter, address, name):
        self.letter, self.address, self.name = letter, address, name
        self.size = DNA.struct[name][0]

    def bytes(self):
        return memory(self.address(), self.size)


def changed(places, shots):
    """The fields that are not the same in all shots: (letter, path, type, values)."""
    out, seen = [], set()
    for k, place in enumerate(places):
        views = [s[k] for s in shots]
        for i in range(place.size):
            if len({v[i] for v in views}) == 1:
                continue
            path, type, size, count, index, rest = DNA.place(place.name, i)
            if path in seen:
                continue
            seen.add(path)
            at = i - rest
            values = []
            for v in views:
                if type.startswith("*"):
                    values.append(struct.unpack_from("<Q", v, at)[0])
                elif type in INTS and size == struct.calcsize(INTS[type]):
                    values.append(struct.unpack_from("<" + INTS[type], v, at)[0])
                elif type == "float":
                    values.append(struct.unpack_from("<f", v, at)[0])
                elif type == "double":
                    values.append(struct.unpack_from("<d", v, at)[0])
                else:
                    values.append(v[at:at + size])
            out.append((place.letter, path, type, values, count))
    return out


def shoot(places):
    return [p.bytes() for p in places]


def enum_ids(owner, p):
    try:
        setattr(owner, p.identifier, "not one of them")
    except TypeError as e:
        found = re.search(r"not found in \((.*)\)", str(e))
        if found:
            return re.findall(r"'([^']*)'", found.group(1))
    return [i.identifier for i in p.enum_items]


def attempt(owner, id, v):
    try:
        setattr(owner, id, v)
        return True
    except (TypeError, AttributeError, ValueError, RuntimeError):
        return False


def find(owner, p, places):
    """One line of the table for a property, or None."""
    id = p.identifier
    was = None
    try:
        was = getattr(owner, id)
        if p.type != "POINTER" and getattr(p, "is_array", False):
            was = was[:]
    except Exception:
        pass
    line = search(owner, p, places)
    if was is not None and p.type not in ("COLLECTION",):
        attempt(owner, id, was)
    return line


def search(owner, p, places):
    id = p.identifier
    if p.type == "ENUM" and p.is_enum_flag:
        shots, items = [], []
        attempt(owner, id, set())
        shots.append(shoot(places))
        for i in p.enum_items:
            if attempt(owner, id, {i.identifier}):
                shots.append(shoot(places))
                items.append(i.identifier)
        for letter, path, type, values, _ in changed(places, shots):
            if type in INTS and len(set(values)) == len(values):
                return "%s;%s.%s;flags %s" % (id, letter, path, " ".join("%s=%d" % (a, v ^ values[0]) for a, v in zip(items, values[1:])))
        return None
    if p.type == "ENUM":
        shots, items = [], []
        for i in enum_ids(owner, p):
            if i and attempt(owner, id, i) and getattr(owner, id) == i:
                shots.append(shoot(places))
                items.append(i)
        if len(items) < 2:
            # Nothing to compare: the only value there is needs no place.
            return "" if len(items) == 1 else None
        for letter, path, type, values, count in changed(places, shots):
            if type == "char" and count > 1:
                # The type of a socket has another name in the file.
                return "%s;%s.%s;%s" % (id, letter, re.sub(r"\[\d+\]$", "", path), "socket" if "type_idname" in path else "text")
            if type not in INTS or len(set(values)) != len(values):
                continue
            known = {i.identifier: i.value for i in p.enum_items}
            mask = 0
            if any(known.get(a, v) != v for a, v in zip(items, values)):
                for v in values:
                    mask |= v ^ values[0]
                values = [v & mask for v in values]
            return "%s;%s.%s;choice %d %s" % (id, letter, path, mask, " ".join("%s=%d" % x for x in zip(items, values)))
        return None
    if p.type == "BOOLEAN":
        if p.is_array:
            attempt(owner, id, [False] * p.array_length)
            shots = [shoot(places)]
            for k in range(p.array_length):
                attempt(owner, id, [j == k for j in range(p.array_length)])
                shots.append(shoot(places))
            for letter, path, type, values, _ in changed(places, shots):
                bits = [v ^ values[0] for v in values[1:]]
                if type in INTS and all(bits):
                    return "%s;%s.%s;bits %s" % (id, letter, path, " ".join(map(str, bits)))
            return None
        shots = []
        for v in (False, True):
            if not attempt(owner, id, v):
                return None
            shots.append(shoot(places))
        for letter, path, type, (off, on), _ in changed(places, shots):
            if type in INTS and bin((off ^ on) & 0xffffffff).count("1") == 1:
                return "%s;%s.%s;%s %d" % (id, letter, path, "set" if on & (off ^ on) else "clear", off ^ on)
        return None
    if p.type in ("INT", "FLOAT"):
        # Some vectors have as many numbers as another setting says.
        n = len(getattr(owner, id)) if p.is_array else 0
        for tries in ((0.25, 0.75), (3, 5), (1, 2), (0, 1), (p.hard_min, p.hard_max)):
            low = [max(p.hard_min, min(p.hard_max, tries[0] + 0.03125 * k if p.type == "FLOAT" else int(tries[0]) + k)) for k in range(n or 1)]
            high = [max(p.hard_min, min(p.hard_max, tries[1] + 0.03125 * k if p.type == "FLOAT" else int(tries[1]) + k)) for k in range(n or 1)]
            shots = []
            for v in (low, high):
                if attempt(owner, id, v if n else v[0]):
                    now = getattr(owner, id)
                    shots.append((shoot(places), list(now) if n else [now]))
            if len(shots) < 2 or any(a == b for a, b in zip(shots[0][1], shots[1][1])):
                continue
            found = [None] * (n or 1)
            for letter, path, type, values, _ in changed(places, [s for s, _ in shots]):
                if type != "float" and type not in INTS:
                    continue
                for k in range(n or 1):
                    if found[k] is None and all(abs(values[j] - shots[j][1][k]) <= 1e-6 * max(1, abs(values[j])) for j in (0, 1)):
                        found[k] = (letter, path)
                        break
            if all(found) and len({f[0] for f in found}) == 1:
                return "%s;%s.%s;number" % (id, found[0][0], " ".join(f[1] for f in found))
        return None
    if p.type == "STRING":
        shots = []
        # Of such lengths that the second cannot take the place of the first.
        for v in ("abc", "vwxyz" * 11):
            if not attempt(owner, id, v) or getattr(owner, id) != v:
                return None
            shots.append(shoot(places))
        for letter, path, type, values, count in changed(places, shots):
            if type == "char" and count > 1:
                return "%s;%s.%s;text" % (id, letter, re.sub(r"\[\d+\]$", "", path))
            # The first text is gone by now.
            if type == "*char" and all(values) and ctypes.string_at(values[1]) == b"vwxyz" * 11:
                return "%s;%s.%s;string" % (id, letter, path)
        return None
    if p.type == "POINTER":
        kind = p.fixed_type.identifier
        if kind in ("ColorRamp", "CurveMapping"):
            at = getattr(owner, id).as_pointer()
            for place in places:
                start = place.address()
                if start <= at < start + place.size:
                    path = "" if at == start else DNA.place(place.name, at - start)[0].rsplit(".", 1)[0] if "." in DNA.place(place.name, at - start)[0] else ""
                    return "%s;%s.%s;%s" % (id, place.letter, path, "ramp" if kind == "ColorRamp" else "curve")
                raw = place.bytes()
                for i in range(0, place.size - 7, 8):
                    if struct.unpack_from("<Q", raw, i)[0] == at:
                        return "%s;%s.%s;%s" % (id, place.letter, DNA.place(place.name, i)[0], "ramp" if kind == "ColorRamp" else "curve")
            return None
        for name, store in BY_KIND.items():
            if kind == name or kind.endswith(name) or name == "Texture" and "Texture" in kind:
                for block in getattr(bpy.data, store):
                    if attempt(owner, id, block) and getattr(owner, id) == block:
                        shots = [shoot(places)]
                        attempt(owner, id, None)
                        shots.append(shoot(places))
                        for letter, path, type, values, _ in changed(places, shots):
                            if type.startswith("*") and values[0] == block.as_pointer():
                                return "%s;%s.%s;%s" % (id, letter, path, "image" if name == "Image" else "pointer")
        return None
    return None


def add_item(all, k):
    """Another item in a collection, whatever its `new` wants."""
    new = all.bl_rna.functions["new"]
    args = {}
    for a in new.parameters:
        if a.is_output:
            continue
        if a.type == "ENUM":
            args[a.identifier] = "FLOAT"
        elif a.type == "STRING":
            args[a.identifier] = "Item %d" % k
    return all.new(**args)


def collection(node, p, places, path):
    """An array of items: where it is, how many, and the settings of an item."""
    all = getattr(node, p.identifier)
    if "new" not in getattr(all, "bl_rna", bpy.types.Struct.bl_rna).functions:
        return None
    shots = []
    for k in range(3):
        try:
            add_item(all, k)
        except (TypeError, RuntimeError) as e:
            return None
        shots.append(shoot(places))
    first = all[0].as_pointer()
    array = count = None
    for letter, where, type, values, _ in changed(places, shots):
        if type.startswith("*") and values[-1] == first:
            array = (letter, where)
        if type in INTS and not where.endswith("next_identifier") and values == [len(all) - 2, len(all) - 1, len(all)]:
            count = count or (letter, where)
    if not array or not count:
        return None
    # The file says which struct it is.
    name = type_of_pointer(node, array)
    item = Place("i", lambda: all[0].as_pointer(), name)
    lines = []
    for q in all[0].bl_rna.properties:
        if q.identifier in ("rna_type",) or q.type == "COLLECTION":
            continue
        if q.is_readonly:
            if q.identifier == "identifier" and any(f[2] == "identifier" for f in DNA.struct[name][1]):
                lines.append("identifier;i.identifier;number")
            continue
        line = find(all[0], q, [item])
        if line:
            lines.append(line)
        elif line is None:
            missing.append("%s.%s.%s" % (node.bl_idname, p.identifier, q.identifier))
    if not any(l.startswith("identifier;") for l in lines) and any(f[2] == "identifier" for f in DNA.struct[name][1]):
        lines.append("identifier;i.identifier;number")
    more = [f[2] for f in DNA.struct[name][1]]
    return "%s;%s.%s;items %s %s %s" % (path or p.identifier, array[0], array[1], count[1], name, "~".join(l.replace(" ", "^").replace(";", "@") for l in lines)), more


def type_of_pointer(node, array):
    at = tempfile.mktemp(suffix=".blend")
    bpy.ops.wm.save_as_mainfile(filepath=at, compress=False, copy=True)
    b = Blend(at)
    os.remove(at)
    tree = node.id_data
    for storage, block in storages(b, tree.name, node.name):
        off = next(o for o in range(0, DNA.struct[storage][0], 8) if DNA.place(storage, o)[0] == array[1])
        return b.structs[b.by_old[struct.unpack_from("<Q", b.d, block[5] + off)[0]][1]]


def storages(b, tree, node):
    """The storage block of a node in a file."""
    fields = {f[2]: f[0] for f in b.struct["bNode"][1]}
    inside = False
    for x in b.blocks:
        if x[0] != b"DATA":
            inside = b.structs[x[1]] == "bNodeTree" and b.d[x[5] + 40:x[5] + 298].split(b"\0")[0].decode(errors="replace").endswith(tree)
        elif inside and b.structs[x[1]] == "bNode" and b.d[x[5] + fields["name[64]"]:][:64].split(b"\0")[0].decode() == node:
            old, = struct.unpack_from("<Q", b.d, x[5] + fields["*storage"])
            if old:
                block = b.by_old[old]
                yield b.structs[block[1]], block


make_ids()
nodes = {}
for t in TREES:
    tree = bpy.data.node_groups.new("All " + t, t)
    # Without a user it is not in the file.
    tree.use_fake_user = True
    for id in IDS:
        try:
            n = tree.nodes.new(id)
        except RuntimeError:
            continue
        n.name = id
        nodes.setdefault(id, []).append(n)
path = tempfile.mktemp(suffix=".blend")
bpy.ops.wm.save_as_mainfile(filepath=path, compress=False, copy=True)
DNA = Blend(path)
os.remove(path)
kinds = {}
FIELDS = {f[2]: f[0] for f in DNA.struct["bNode"][1]}
for x in DNA.blocks:
    if DNA.structs[x[1]] == "bNode":
        name = DNA.d[x[5] + FIELDS["name[64]"]:][:64].split(b"\0")[0].decode()
        old, = struct.unpack_from("<Q", DNA.d, x[5] + FIELDS["*storage"])
        if name in nodes:
            block = DNA.by_old.get(old)
            kinds[name] = (DNA.structs[block[1]], DNA.d[block[5]:block[5] + block[3]]) if old and block else ("", b"")

def settings_of(id, n, storage):
    places = [Place("n", n.as_pointer, "bNode")]
    if storage and storage != "raw_data":
        places.append(Place("s", lambda: struct.unpack("<Q", memory(n.as_pointer() + FIELDS["*storage"], 8))[0], storage))
    lines = []
    for p in n.bl_rna.properties:
        if p.identifier in BASE or p.identifier == "rna_type":
            continue
        try:
            if p.identifier == "paired_output":
                got = "paired_output;s.output_node_id;pair"
            elif p.identifier == "socket_idname":
                got = "socket_idname;s.type_idname;text"
            elif id == "GeometryNodeViewer" and p.type == "COLLECTION":
                # Blender takes items away that nothing is linked to, while they are looked at.
                got = None
            elif p.type == "COLLECTION":
                got = collection(n, p, places, "")
                got = got and got[0]
            elif p.is_readonly and p.type != "POINTER":
                got = ""
            else:
                got = find(n, p, places)
        except Exception as e:
            got = None
            print("FAILED", id, p.identifier, repr(e)[:200])
        if got:
            lines.append(got)
        elif got is None:
            missing.append("%s.%s: %s" % (id, p.identifier, p.type + (" of " + p.fixed_type.identifier if p.type in ("POINTER", "COLLECTION") else "")))
    return lines


def menus_of(n):
    """The numbers behind the words of inputs that are menus."""
    out = []
    if n.bl_idname == "GeometryNodeMenuSwitch":
        # It has the items itself.
        return out
    for s in n.inputs:
        if s.type != "MENU" or not hasattr(s, "default_value"):
            continue
        at, = struct.unpack("<Q", memory(s.as_pointer() + SOCKET["*default_value"], 8))
        was, items = s.default_value, []
        for i in enum_ids(s, s.bl_rna.properties["default_value"]):
            if i and attempt(s, "default_value", i):
                items.append("%s=%d" % (i.replace(" ", "~"), struct.unpack("<i", memory(at, 4))[0]))
        attempt(s, "default_value", was)
        if items:
            out.append("%s;;menu %s" % (s.identifier, " ".join(items)))
    return out


def together(a, b):
    """The lines of a node from two kinds of tree: what a setting can be is not the same in both."""
    mine = {l.split(";")[0]: l for l in a}
    for l in b:
        name, where, how = l.split(";", 2)
        if name not in mine:
            mine[name] = l
            continue
        had = mine[name].split(";", 2)
        for mark, space in ((" ", " "), ("^", "^")):
            words = re.findall(r"[^ ^~@;]+=-?\d+", how)
            for w in words:
                if had[1] == where and w not in re.split(r"[ ^~@;]", had[2]):
                    # Behind the last item of the same list.
                    k = max(m.end() for m in re.finditer(r"[^ ^~@;]+=-?\d+", had[2]))
                    had[2] = had[2][:k] + ("^" if "^" in had[2] else " ") + w + had[2][k:]
        mine[name] = ";".join(had)
    return list(mine.values())


def numbers_of(letter, name, raw):
    """What is not zero in a new node, for what the document has no setting for."""
    out = []

    def walk(st, base, path):
        for off, type, field, size, count, ptr in DNA.struct[st][1]:
            clean = re.sub(r"\[\d+\]", "", field.strip("*()"))
            if ptr or clean.startswith("_pad") or clean == "mat":
                continue
            # A ramp has room for 32 colors, and a new one has two.
            for k in range(2 if type == "CBData" else count):
                at, where = base + off + k * size, path + clean + ("[%d]" % k if count > 1 else "")
                if type in DNA.struct:
                    walk(type, at, where + ".")
                elif type in INTS and type != "char" and size == struct.calcsize(INTS[type]) or type == "char" and count == 1:
                    v, = struct.unpack_from("<" + INTS[type], raw, at)
                    if v:
                        out.append("%s.%s=%d" % (letter, where, v))
                elif type == "float":
                    v, = struct.unpack_from("<f", raw, at)
                    if v:
                        out.append("%s.%s=%r" % (letter, where, float("%.9g" % v)))
    walk(name, 0, "")
    return out


SOCKET = {f[2]: f[0] for f in DNA.struct["bNodeSocket"][1]}
rows = []
for id, all_nodes in sorted(nodes.items()):
    storage, raw = kinds.get(id, ("", b""))
    node = memory(all_nodes[0].as_pointer(), DNA.struct["bNode"][0])
    start = ["n.%s=%d" % (f, struct.unpack_from("<h", node, FIELDS[f])[0]) for f in ("custom1", "custom2") if struct.unpack_from("<h", node, FIELDS[f])[0]]
    start += ["n.%s=%r" % (f, struct.unpack_from("<f", node, FIELDS[f])[0]) for f in ("custom3", "custom4") if struct.unpack_from("<f", node, FIELDS[f])[0]]
    if storage in DNA.struct and storage != "raw_data" and storage not in ("ColorBand", "CurveMapping"):
        start += numbers_of("s", storage, raw)
    lines, menus = [], []
    for n in all_nodes:
        print("NODE", id, flush=True)
        menus = together(menus, menus_of(n))
        lines = together(lines, settings_of(id, n, storage))
    rows.append("%s\t%d\t%s\t%s\t%s" % (id, struct.unpack_from("<h", node, FIELDS["type_legacy"])[0], storage, " ".join(start), "\t".join(lines + menus)))

out = os.path.join(HERE, "..", "node_table.blood")
with open(out, "w") as f:
    f.write("// SPDX-License-Identifier: GPL-3.0-or-later\n// Written by tools/gen_nodes.py, asked from the real Blender 5.3.1. Do not edit.\n\nnamespace blend_ops\n\n")
    f.write("/// A line for each node type: its identifier, its number, the struct of its settings, and what is not zero in a new\n/// one, and each setting as name, place (`n` for the node, `s` for that struct) and how it is kept.\npriv const NODE_TABLE: str = r#\"\n" + "\n".join(rows) + "\n\"#\n")
for m in missing:
    print("MISSING", m)
print("DONE", len(rows), "nodes,", sum(r.count("\t") - 3 for r in rows), "settings,", len(missing), "without a place")
