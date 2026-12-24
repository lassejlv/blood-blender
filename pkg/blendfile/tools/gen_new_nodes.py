# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes new_nodes.blood: the nodes that the version upgrades add, with all their sockets and settings.

~/blender/blender --background --factory-startup --python tools/gen_new_nodes.py -- new_nodes.blood

Blender 5.3.1 makes one of each type and saves them. Of that file the blocks of each node are kept, as
runs of bytes that are not zero. Pointers inside a node hold the number of the block they lead to.
"""
import os
import re
import struct
import sys
import tempfile

import bpy

target = sys.argv[sys.argv.index("--") + 1]
WANTED = {
    "GeometryNodeTree": [
        "GeometryNodeRealizeInstances", "GeometryNodeJoinGeometry", "GeometryNodePointsToVertices", "GeometryNodeSeparateComponents",
        "GeometryNodeSampleNearestSurface", "GeometryNodeSampleIndex", "GeometryNodeSampleNearest", "GeometryNodeInputIndex",
        "GeometryNodeSetShadeSmooth", "GeometryNodeInputMeshEdgeAngle", "GeometryNodeInputEdgeSmooth", "GeometryNodeInputShadeSmooth",
        "FunctionNodeBooleanMath", "FunctionNodeCompare", "FunctionNodeEulerToRotation", "FunctionNodeRotationToEuler", "ShaderNodeVectorMath"],
    "ShaderNodeTree": [
        "ShaderNodeNewGeometry", "ShaderNodeVectorTransform", "ShaderNodeMix", "ShaderNodeClamp", "ShaderNodeMath", "ShaderNodeValue",
        "ShaderNodeOutputMaterial", "ShaderNodeMixShader", "ShaderNodeLightPath", "ShaderNodeBsdfTransparent"],
    "CompositorNodeTree": ["CompositorNodeViewer"],
}
for kind, names in WANTED.items():
    tree = bpy.data.node_groups.new(kind, kind)
    tree.use_fake_user = True
    for name in names:
        tree.nodes.new(name)
path = os.path.join(tempfile.mkdtemp(), "nodes.blend")
bpy.ops.wm.save_as_mainfile(filepath=path, compress=False)
data = open(path, "rb").read()

groups, dna, at = [], None, 17
while True:
    code, nr, old, size, count = struct.unpack_from("<4siQqq", data, at)
    at += 32
    if code == b"ENDB":
        break
    body = data[at:at + size]
    at += size
    if code == b"DNA1":
        dna = body
    elif code == b"DATA":
        groups[-1][1].append((nr, old, count, body))
    else:
        groups.append((code, [(nr, old, count, body)]))


def words(d, p, n):
    out = []
    for _ in range(n):
        e = d.index(b"\0", p)
        out.append(d[p:e].decode())
        p = e + 1
    return out, (p + 3) & ~3


n = struct.unpack_from("<i", dna, 8)[0]
members, p = words(dna, 12, n)
n = struct.unpack_from("<i", dna, p + 4)[0]
types, p = words(dna, p + 8, n)
sizes = struct.unpack_from(f"<{n}h", dna, p + 4)
p += 4 + 2 * n + 2 * (n & 1)
structs = []
n = struct.unpack_from("<i", dna, p + 4)[0]
p += 8
for _ in range(n):
    t, m = struct.unpack_from("<hh", dna, p)
    structs.append((types[t], [struct.unpack_from("<hh", dna, p + 4 + 4 * i) for i in range(m)]))
    p += 4 + 4 * m
by_name = {s[0]: s for s in structs}


def fields(name):
    """Name, type, offset and size of each member."""
    at = 0
    for t, m in by_name[name][1]:
        text = members[m]
        count = 1
        for k in re.findall(r"\[(\d+)\]", text):
            count *= int(k)
        size = count * (8 if text.startswith(("*", "(*")) else sizes[t])
        yield text, types[t], at, size
        at += size


def pointers(name, base=0):
    for text, kind, at, size in fields(name):
        if text.startswith(("*", "(*")):
            yield from range(base + at, base + at + size, 8)
        elif kind in by_name:
            for i in range(size // sizes[types.index(kind)]):
                yield from pointers(kind, base + at + i * sizes[types.index(kind)])


offsets = {text: at for text, _, at, _ in fields("bNode")}
rows = []
for code, blocks in groups:
    if code[:2] != b"NT":
        continue
    by_address = {b[1]: b for b in blocks}
    for head in blocks:
        if structs[head[0]][0] != "bNode":
            continue
        order, rows_here = [head[1]], []
        for address in order:
            nr, _, count, body = by_address[address]
            name = structs[nr][0]
            body = bytearray(body)
            for i in range(count if nr else 0):
                for o in pointers(name, i * (len(body) // count)):
                    to = struct.unpack_from("<Q", body, o)[0]
                    linked = address == head[1] and o in (offsets.get("*next"), offsets.get("*prev"), offsets.get("*parent"))
                    if linked or to not in by_address or structs[by_address[to][0]][0] == "bNodeTree":
                        struct.pack_into("<Q", body, o, 0)
                        continue
                    if to not in order:
                        order.append(to)
                    struct.pack_into("<Q", body, o, order.index(to) + 1)
            runs, i = [], 0
            while i < len(body):
                if body[i] == 0:
                    i += 1
                    continue
                j = i
                while j < len(body) and any(body[j:j + 4]):
                    j += 1
                runs.append(f"{i}:{bytes(body[i:j]).hex()}")
                i = j
            rows_here.append(f"{name if nr else '-'} {count} {len(body)} " + " ".join(runs))
        o = offsets["idname[64]"]
        rows.append((bytes(head[3][o:o + 64]).split(b"\0")[0].decode(), "|".join(r.strip() for r in rows_here)))
rows.sort()
missing = {n for names in WANTED.values() for n in names} - {r[0] for r in rows}
with open(target, "w") as f:
    f.write("// SPDX-License-Identifier: GPL-3.0-or-later\n")
    f.write("// Written by tools/gen_new_nodes.py, made by Blender 5.3.1. Do not edit.\n")
    f.write("namespace blendfile\n\n")
    f.write("priv struct NewNode { idname: str, blocks: str }\n\n")
    f.write("/// Nodes with their sockets and settings. Blocks are split by `|`: struct, count, length, then offsets\n")
    f.write("/// and bytes in hex. A pointer holds the number of a block, counted from 1.\n")
    f.write(f"priv const NEW_NODES: [NewNode; {len(rows)}] = [\n")
    for name, text in rows:
        f.write(f'    NewNode {{ idname: "{name}", blocks: "{text}" }},\n')
    f.write("]\n")
print(len(rows), "nodes; missing:", missing or "none")
