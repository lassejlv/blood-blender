# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes nodes.blood: what a new node of each type starts with, asked from the real Blender 5.3.1.

~/blender/blender --background --factory-startup --python tools/gen_nodes.py -- fixtures/plain.blend nodes.blood
"""
import ctypes
import re
import struct
import sys

import bpy

blend, target = sys.argv[sys.argv.index("--") + 1:]
data = open(blend, "rb").read()
at = 17
while True:
    code, nr, old, size, count = struct.unpack_from("<4siQqq", data, at)
    at += 32
    if code == b"DNA1":
        d = data[at:at + size]
        break
    at += size


def strings(p):
    n = struct.unpack_from("<i", d, p)[0]
    p += 4
    out = []
    for _ in range(n):
        e = d.index(b"\0", p)
        out.append(d[p:e].decode())
        p = e + 1
    return out, (p + 3) & ~3


names, p = strings(8)
types, p = strings(p + 4)
sizes = struct.unpack_from(f"<{len(types)}h", d, p + 4)
p += 4 + 2 * len(types) + 2 * (len(types) & 1)
n = struct.unpack_from("<i", d, p + 4)[0]
p += 8
offsets = {}
for _ in range(n):
    t, m = struct.unpack_from("<hh", d, p)
    at = 0
    for i in range(m):
        ft, fn = struct.unpack_from("<hh", d, p + 4 + 4 * i)
        name = names[fn]
        if types[t] == "bNode":
            offsets[re.sub(r"\W.*", "", name.lstrip("*"))] = at
        k = 1
        for x in re.findall(r"\[(\d+)\]", name):
            k *= int(x)
        at += k * (8 if name[0] in "*(" else sizes[ft])
    p += 4 + 4 * m


def field(node, name, kind):
    return kind.from_address(node.as_pointer() + offsets[name]).value


rows = {}
for tree_type in ("GeometryNodeTree", "ShaderNodeTree", "CompositorNodeTree", "TextureNodeTree"):
    tree = bpy.data.node_groups.new(tree_type, tree_type)
    for cls in sorted(dir(bpy.types)):
        t = getattr(bpy.types, cls)
        if not (isinstance(t, type) and issubclass(t, bpy.types.Node)) or cls in rows:
            continue
        try:
            node = tree.nodes.new(cls)
        except Exception:
            continue
        name = re.sub(r"\.\d{3}$", "", node.name)
        rows[cls] = (field(node, "type", ctypes.c_int16), name, field(node, "width", ctypes.c_float), field(node, "height", ctypes.c_float))
with open(target, "w") as f:
    f.write("// SPDX-License-Identifier: GPL-3.0-or-later\n")
    f.write("// Written by tools/gen_nodes.py, asked from Blender 5.3.1. Do not edit.\n")
    f.write("namespace blendfile\n\n")
    f.write("priv struct NodeType { idname: str, legacy: i64, name: str, width: f64, height: f64 }\n\n")
    f.write(f"priv const NODE_TYPES: [NodeType; {len(rows)}] = [\n")
    for k, (a, b, w, h) in sorted(rows.items()):
        f.write(f'    NodeType {{ idname: "{k}", legacy: {a}, name: "{b}", width: {w!r}, height: {h!r} }},\n')
    f.write("]\n")
print("NODES", len(rows))
