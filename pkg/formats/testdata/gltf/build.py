# SPDX-License-Identifier: GPL-3.0-or-later
"""glTF files as other programs write them, built from numbers: what Blender's own exporter never
writes, such as sparse and interleaved accessors, strips, matrices and rare extensions."""
import base64
import json
import math
import os
import struct

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
IMAGES = os.path.join(os.path.dirname(HERE), "images")
KIND = {np.int8: 5120, np.uint8: 5121, np.int16: 5122, np.uint16: 5123, np.uint32: 5125, np.float32: 5126}
SHAPE = {1: "SCALAR", 2: "VEC2", 3: "VEC3", 4: "VEC4", 16: "MAT4"}


class File:
    def __init__(self, **more):
        self.j = {"asset": {"version": "2.0", "generator": "blood-blender testdata"}, "buffers": [], "bufferViews": [],
                  "accessors": [], **more}
        self.bin = bytearray()

    def add(self, key, thing):
        self.j.setdefault(key, []).append(thing)
        return len(self.j[key]) - 1

    def view(self, data, **more):
        while len(self.bin) % 4:
            self.bin.append(0)
        at = len(self.bin)
        self.bin += data
        return self.add("bufferViews", {"buffer": 0, "byteOffset": at, "byteLength": len(data), **more})

    def data(self, values, kind=np.float32, **more):
        a = np.array(values, dtype=kind)
        a = a.reshape(len(a), -1)
        return self.add("accessors", {"bufferView": self.view(a.tobytes()), "componentType": KIND[kind], "count": len(a),
                                      "type": SHAPE[a.shape[1]], **more})

    def interleaved(self, *columns):
        """One view for several columns of (values, kind, extra keys)."""
        arrays = [np.array(c[0], dtype=c[1]) for c in columns]
        pad = [(-a[0].nbytes) % 4 for a in arrays]
        rows = b"".join(b"".join(a[i].tobytes() + b"\xee" * p for a, p in zip(arrays, pad)) for i in range(len(arrays[0])))
        view = self.view(rows, byteStride=len(rows) // len(arrays[0]))
        out, at = [], 0
        for a, p, c in zip(arrays, pad, columns):
            out.append(self.add("accessors", {"bufferView": view, "byteOffset": at, "componentType": KIND[c[1]], "count": len(a),
                                              "type": SHAPE[a.reshape(len(a), -1).shape[1]], **c[2]}))
            at += a[0].nbytes + p
        return out

    def sparse(self, count, places, values, base=None, index=np.uint16, kind=np.float32, **more):
        v = np.array(values, dtype=kind).reshape(len(places), -1)
        a = {"componentType": KIND[kind], "count": count, "type": SHAPE[v.shape[1]], "sparse": {
            "count": len(places), "indices": {"bufferView": self.view(np.array(places, dtype=index).tobytes()), "componentType": KIND[index]},
            "values": {"bufferView": self.view(v.tobytes())}}, **more}
        if base is not None:
            a["bufferView"] = self.view(np.array(base, dtype=kind).tobytes())
        return self.add("accessors", a)

    def mesh(self, name, *primitives, **more):
        return self.add("meshes", {"name": name, "primitives": list(primitives), **more})

    def node(self, name=None, **more):
        return self.add("nodes", ({"name": name} if name else {}) | more)

    def clean(self):
        j = {k: v for k, v in self.j.items() if v != []}
        used = set(j.get("extensionsUsed", [])) | set(find_extensions(j))
        if used:
            j["extensionsUsed"] = sorted(used)
        return j

    def save(self, path):
        j = self.clean()
        path = os.path.join(HERE, "in", path)
        if path.endswith(".glb"):
            while len(self.bin) % 4:
                self.bin.append(0)
            j["buffers"] = [{"byteLength": len(self.bin)}]
            text = json.dumps(j, separators=(",", ":")).encode()
            text += b" " * (-len(text) % 4)
            with open(path, "wb") as f:
                f.write(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(text) + len(self.bin), len(text), b"JSON") + text)
                f.write(struct.pack("<I4s", len(self.bin), b"BIN\0") + self.bin)
            return
        if self.bin:
            j["buffers"] = [{"byteLength": len(self.bin), "uri": "data:application/octet-stream;base64," + base64.b64encode(self.bin).decode()}]
        with open(path, "w") as f:
            json.dump(j, f, separators=(",", ":"))


def find_extensions(x):
    if isinstance(x, dict):
        for k, v in x.items():
            if k == "extensions":
                yield from v
            if k != "extras":
                yield from find_extensions(v)
    elif isinstance(x, list):
        for v in x:
            yield from find_extensions(v)


def turn(axis, angle):
    a = np.array(axis, dtype=float)
    a = a / np.linalg.norm(a) * math.sin(angle / 2)
    return [*a.tolist(), math.cos(angle / 2)]


def grid(n, size=1.0, bend=0.0):
    """A square of n by n quads: positions, normals, uvs, triangles."""
    p, uv, tri = [], [], []
    for y in range(n + 1):
        for x in range(n + 1):
            u, v = x / n, y / n
            p.append((u * size, bend * math.sin(u * 3) * math.cos(v * 2), v * size))
            uv.append((u, v * 1.5))
    for y in range(n):
        for x in range(n):
            a = y * (n + 1) + x
            tri += [a, a + n + 1, a + 1, a + 1, a + n + 1, a + n + 2]
    p = np.array(p, dtype=np.float32)
    normals = np.zeros_like(p)
    for i in range(0, len(tri), 3):
        a, b, c = (p[k] for k in tri[i:i + 3])
        for k in tri[i:i + 3]:
            normals[k] += np.cross(b - a, c - a)
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    return p, normals, uv, tri


CUBE = [((1, 0, 0), (0, 1, 0)), ((-1, 0, 0), (0, 1, 0)), ((0, 1, 0), (0, 0, 1)), ((0, -1, 0), (0, 0, 1)), ((0, 0, 1), (0, 1, 0)), ((0, 0, -1), (0, 1, 0))]


def cube():
    p, n, uv, tri = [], [], [], []
    for normal, up in CUBE:
        side = np.cross(up, normal)
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            p.append(np.array(normal) + a * side + b * np.array(up))
            n.append(normal)
            uv.append((a * 0.5 + 0.5, 0.5 - b * 0.5))
        k = len(p) - 4
        tri += [k, k + 1, k + 2, k, k + 2, k + 3]
    return p, n, uv, tri


def shapes():
    """Every kind of primitive and accessor."""
    f = File()
    red = f.add("materials", {"name": "Red", "pbrMetallicRoughness": {"baseColorFactor": [1, 0.1, 0.1, 1], "metallicFactor": 0, "roughnessFactor": 0.4}})
    blue = f.add("materials", {"name": "Blue", "doubleSided": True, "pbrMetallicRoughness": {"baseColorFactor": [0.1, 0.1, 1, 1]}})
    f.add("materials", {"name": "Never used"})
    p, n, uv, tri = cube()
    a, b, c = f.interleaved((p, np.float32, {}), (n, np.float32, {}), (uv, np.float32, {}))
    everything = [f.node("Box", mesh=f.mesh("Box", {"attributes": {"POSITION": a, "NORMAL": b, "TEXCOORD_0": c}, "indices": f.data(tri, np.uint8), "material": red}))]
    # Four primitives with two materials, shared and unshared vertices, and some without a material.
    p, n, uv, tri = grid(4, 2.0, 0.3)
    pos, nor, tex = f.data(p), f.data(n), f.data(uv)
    heat = f.data([i * 0.25 for i in range(len(p))])
    kind = f.data([i % 7 for i in range(len(p))], np.uint8)
    wind = f.data([(i, -i, 0.5) for i in range(len(p))])
    tint = f.data([((i * 9) % 256, 40, 200, 255) for i in range(len(p))], np.uint8, normalized=True)
    pair = f.data([(i * 0.5, 2 - i) for i in range(len(p))])
    odd = f.data([i for i in range(len(p))], np.uint16)
    everything.append(f.node("Quilt", mesh=f.mesh(
        "Quilt",
        {"attributes": {"POSITION": pos, "NORMAL": nor, "TEXCOORD_0": tex, "_HEAT": heat, "_KIND": kind}, "indices": f.data(tri[:24], np.uint16), "material": red},
        {"attributes": {"POSITION": pos, "NORMAL": nor, "_WIND": wind, "_HEAT": heat}, "indices": f.data(tri[24:48], np.uint32), "material": blue},
        {"attributes": {"POSITION": pos, "TEXCOORD_0": tex, "TEXCOORD_1": tex, "_TINT": tint, "_PAIR": pair, "_ODD": odd}, "indices": f.data(tri[48:72], np.uint32), "material": red},
        {"attributes": {"POSITION": pos, "NORMAL": nor}, "indices": f.data(tri[72:], np.uint32)})))
    # Colours of each type, on corners and on vertices.
    rgb = f.data([(i / 25, 1 - i / 25, 0.2) for i in range(len(p))])
    rgba = f.data([(i * 2621, 65535 - i * 2621, 9000, 40000) for i in range(len(p))], np.uint16, normalized=True)
    everything.append(f.node("Painted", mesh=f.mesh(
        "Painted", {"attributes": {"POSITION": pos, "COLOR_0": rgb, "COLOR_1": rgba}, "indices": f.data(tri[:48], np.uint16)},
        {"attributes": {"POSITION": pos, "COLOR_0": rgba}, "indices": f.data(tri[48:], np.uint16), "material": blue},
        {"attributes": {"POSITION": pos}, "indices": f.data(tri[:6], np.uint16), "material": blue})))
    ring = [(math.cos(k), math.sin(k), 0.1 * k) for k in range(7)]
    where = f.data(ring)
    everything.append(f.node("Modes", mesh=f.mesh("Modes", *(
        {"attributes": {"POSITION": where, "COLOR_0": f.data([(k / 7, 0, 1 - k / 7, 1) for k in range(7)])} if mode == 3 else {"POSITION": where}, "mode": mode, **({"indices": f.data([0, 1, 2, 3, 4, 6], np.uint8)} if mode in (1, 4) else {})}
        for mode in range(7)))))
    everything.append(f.node("Lines", mesh=f.mesh("Lines", {"attributes": {"POSITION": where}, "indices": f.data([0, 2, 2, 4, 6, 1], np.uint8), "mode": 1})))
    everything.append(f.node("Dots", mesh=f.mesh("Dots", {"attributes": {"POSITION": where, "_RADIUS": f.data([0.1 * k for k in range(7)])}, "mode": 0})))
    # KHR_mesh_quantization and sparse accessors.
    small = f.data([(x * 100, y * 120, z * 127) for x, y, z in ring], np.int8, normalized=True)
    big = f.data([(x * 1000, y * 1000, z * 1000) for x, y, z in ring], np.int16)
    fan = f.data([0, 1, 2, 3, 4, 5, 6], np.uint8)
    everything.append(f.node("Quantized", scale=[0.01] * 3, mesh=f.mesh("Quantized", {"attributes": {"POSITION": big, "NORMAL": small}, "mode": 6, "indices": fan})))
    everything.append(f.node("Sparse", mesh=f.mesh(
        "Sparse", {"attributes": {"POSITION": f.sparse(7, [1, 3, 6], [(9, 1, 1), (0, 8, 0), (0, 0, 7)], ring)}, "mode": 5},
        {"attributes": {"POSITION": f.sparse(6, [0, 2, 5], [(1, 1, 1), (2, 0, 0), (0, 3, 0)], index=np.uint32)}, "mode": 4})))
    # Flat and smooth faces, a zero normal, faces that repeat.
    q = [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1), (0.5, 1, 0.5)]
    up = [(0, 1, 0)] * 4 + [(0, 0, 0)]
    everything.append(f.node("Broken", mesh=f.mesh("Broken", {"attributes": {"POSITION": f.data(q), "NORMAL": f.data(up)}, "indices": f.data(
        [0, 2, 1, 0, 3, 2, 0, 2, 1, 1, 1, 2, 0, 1, 4, 1, 2, 4, 2, 0, 1], np.uint16)})))
    f.add("scenes", {"nodes": everything})
    f.j["scene"] = 0
    f.j["extensionsUsed"] = ["KHR_mesh_quantization"]
    f.save("shapes.gltf")


def tree():
    """Hierarchies, matrices, cameras, lights, copies, several scenes, extras."""
    f = File()
    p, n, uv, tri = cube()
    box = f.mesh("Box", {"attributes": {"POSITION": f.data(p), "NORMAL": f.data(n)}, "indices": f.data(tri, np.uint16)})
    f.j["extensions"] = {"KHR_lights_punctual": {"lights": [
        {"type": "directional", "name": "Sun", "intensity": 3.5, "color": [1, 0.9, 0.7]},
        {"type": "point", "intensity": 120, "extras": {"bulb": "old"}},
        {"type": "spot", "name": "Lamp", "intensity": 50, "spot": {"innerConeAngle": 0.3, "outerConeAngle": 0.6}},
        {"type": "spot", "name": "Plain spot", "spot": {}}, {"type": "point", "name": "No strength"}]}}
    light = lambda i: {"extensions": {"KHR_lights_punctual": {"light": i}}}
    f.j["cameras"] = [{"type": "perspective", "name": "Eye", "perspective": {"yfov": 0.7, "znear": 0.05, "zfar": 90, "aspectRatio": 1.5}, "extras": {"iso": 400}},
                      {"type": "perspective", "perspective": {"yfov": 1.1, "znear": 0.2}},
                      {"type": "orthographic", "name": "Flat", "orthographic": {"xmag": 2.5, "ymag": 4, "znear": 0.01, "zfar": 20}}]
    m = np.eye(4)
    m[:3, :3] = np.array([[0, 0, 2], [0, 3, 0], [-1, 0, 0]])
    m[:3, 3] = (1, 2, 3)
    kids = [f.node("Turned", rotation=turn((1, 2, 3), 0.8), translation=[1, 0, 0], mesh=box),
            f.node("Mirrored", scale=[-1, 2, 0.5], mesh=box), f.node(matrix=m.T.reshape(-1).tolist(), mesh=box),
            f.node("Eye", camera=0, translation=[0, 5, 0], children=[f.node("On the camera", mesh=box, translation=[0, 0, -2])]),
            f.node(camera=1), f.node("Flat", camera=2, rotation=turn((0, 1, 0), 1.0))]
    kids += [f.node("Light %d" % i, translation=[i, 1, 0], rotation=turn((1, 0, 1), 0.3 * i), **light(i)) for i in range(5)]
    kids.append(f.node("Everything", mesh=box, camera=0, translation=[0, 0, 4], **light(1)))
    kids.append(f.node("Turned", mesh=box, translation=[-3, 0, 0]))
    spread = [(k, 0, k * k) for k in range(4)]
    kids.append(f.node("Copies", mesh=box, scale=[0.5] * 3, extensions={"EXT_mesh_gpu_instancing": {"attributes": {
        "TRANSLATION": f.data(spread), "ROTATION": f.data([turn((0, 1, 0), k) for k in range(4)]), "SCALE": f.data([(1, 1 + k, 1) for k in range(4)])}}}))
    root = f.node("Root", translation=[0, 0.5, 0], scale=[2, 2, 2], children=kids, extras={
        "whole": 7, "real": 2.5, "one": 1.0, "yes": True, "word": "text", "list": [1, 2, 3], "reals": [0.5, 1, 2], "mixed": [1, "a", None, 2.5], "nothing": None,
        "tree": {"a": 1, "b": [1, 2], "c": {"d": "e"}}, "large": 5000000000, "empty": [], "words": ["x", "it's"], "flags": [True, False], "objects": [{"a": 1}, {"a": 2}]})
    f.add("scenes", {"name": "Main", "nodes": [root], "extras": {"mood": "calm"}})
    f.j["scene"] = 0
    f.save("tree.gltf")
    f.add("scenes", {"name": "Second", "nodes": [f.node("Elsewhere", mesh=box, children=[f.node("Below")])]})
    f.add("scenes", {"nodes": [f.node("Third", mesh=box)]})
    f.node("Orphan", mesh=box)
    f.save("scenes.glb")


def bound(joints, parents, places):
    """Inverse bind matrices, as columns, of joints given by (translation, rotation) in their parents."""
    world, out = {}, []
    for j in joints:
        t, q = places[j]
        x, y, z, w = q
        m = np.eye(4)
        m[:3, :3] = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
        m[:3, 3] = t
        world[j] = world.get(parents[j], np.eye(4)) @ m
        out.append(np.linalg.inv(world[j]).T.reshape(-1))
    return out


def skin(bent):
    """Three armatures: a chain with a fork, a skin whose root is a joint of nothing, and nodes that are
    several things at once. `bent` moves the nodes away from the bind pose."""
    f = File()
    none = [0, 0, 0, 1]
    places = {0: ([0, 0, 0], turn((0, 0, 1), 0.2)), 1: ([0, 1, 0], turn((1, 0, 0), 0.4)), 2: ([0, 1.5, 0], none), 3: ([0.5, 1, 0], turn((0, 1, 1), 0.9)), 4: ([0, 0.7, 0.1], none)}
    parents = {0: None, 1: 0, 2: 1, 3: 1, 4: 3}
    pose = lambda i: {"translation": [x + (0.1 * i if bent else 0) for x in places[i][0]], "rotation": turn((1, 1, 0), 0.3 * i) if bent else places[i][1]}
    f.node("Hip", children=[1], extras={"joint": 1}, **pose(0))
    f.node("Spine", children=[2, 3], **pose(1))
    f.node("Head", scale=[1, 1.5, 1], **pose(2))
    f.node("Arm", children=[4, 5], **pose(3))
    f.node("Hand", **pose(4))
    p, n, uv, tri = cube()
    box = f.mesh("Tool", {"attributes": {"POSITION": f.data(np.array(p) * 0.1), "NORMAL": f.data(n)}, "indices": f.data(tri, np.uint16)})
    f.node("Tool", mesh=box, translation=[0, 0.3, 0])
    p, n, uv, tri = grid(5, 3.0, 0.2)
    joints = [((i + k) % 5 for k in range(4)) for i in range(len(p))]
    w = np.array([((i % 3) + 1, i % 2, (i % 5) * 0.5, 0) for i in range(len(p))], dtype=np.float32)
    w /= w.sum(axis=1, keepdims=True)
    attributes = {"POSITION": f.data(p), "NORMAL": f.data(n), "JOINTS_0": f.data([list(j) for j in joints], np.uint8), "WEIGHTS_0": f.data(w)}
    body = f.mesh("Body", {"attributes": attributes, "indices": f.data(tri, np.uint16)})
    lost = f.mesh("Lost", {"attributes": {**attributes, "WEIGHTS_0": f.data(np.where(np.arange(len(p))[:, None] % 4 == 0, 0, w)), "JOINTS_1": f.data([(4, 3, 2, 1)] * len(p), np.uint16),
                                          "WEIGHTS_1": f.data([(0, 25, 0, 25) if i % 4 else (0, 0, 0, 0) for i in range(len(p))], np.uint8, normalized=True)}, "indices": f.data(tri, np.uint16)})
    f.add("skins", {"name": "Rig", "joints": [0, 1, 2, 3, 4], "inverseBindMatrices": f.data(bound([0, 1, 2, 3, 4], parents, places), np.float32)})
    first = f.node("Person", children=[0], translation=[1, 0, 0], scale=[2, 2, 2])
    figure = f.node("Figure", mesh=body, skin=0, translation=[100, 0, 0])
    # A skin whose armature has to be made, and a skinned node with a child.
    a, b = f.node("A", translation=[0, 2, 0]), f.node("B", translation=[0.4, 0.2, 0.1])
    f.j["nodes"][a]["children"] = [b]
    f.add("skins", {"joints": [a, b], "skeleton": a})
    c = f.node("Child")
    loose = f.node("Loose", mesh=body, skin=0, children=[c])
    q = f.data(np.array(p) * 0.3)
    pair = f.mesh("Pair", {"attributes": {"POSITION": q, "JOINTS_0": f.data([(0, 1, 0, 0)] * len(p), np.uint8), "WEIGHTS_0": f.data([(0.25, 0.75, 0, 0)] * len(p))}, "indices": f.data(tri, np.uint16)})
    second = f.node("Pair", mesh=pair, skin=1)
    third = f.node("Lost", mesh=lost, skin=0)
    f.add("scenes", {"nodes": [first, figure, a, loose, second, third]})
    f.j["scene"] = 0
    keys = f.data([0, 0.5, 1.25])
    turns = f.data([turn((1, 0, 0), 0), [-x for x in turn((1, 0, 0), 1)], turn((0, 1, 0), 2)])
    moves = f.data([(0, 0, 0), (0, 1, 0), (1, 2, 3)])
    sizes = f.data([(1, 1, 1), (1, 2, 1), (2, 2, 3)])
    flat = lambda rows: f.data([x for r in rows for x in ((0.1,) * len(r), r, (-0.2,) * len(r))])
    f.add("animations", {"name": "Wave", "samplers": [
        {"input": keys, "output": turns}, {"input": keys, "output": moves, "interpolation": "STEP"}, {"input": keys, "output": sizes},
        {"input": keys, "output": flat([turn((1, 0, 0), k) for k in range(3)]), "interpolation": "CUBICSPLINE"},
        {"input": f.data([0, 0.25, 0.75, 1, 2]), "output": flat([(k, k * k, 1 - k) for k in range(5)]), "interpolation": "CUBICSPLINE"}],
        "channels": [{"sampler": s, "target": {"node": n, "path": w}} for s, n, w in (
            (0, 3, "rotation"), (1, 1, "translation"), (2, 2, "scale"), (3, 0, "rotation"), (4, 4, "translation"), (1, 5, "translation"), (0, 5, "rotation"),
            (4, first, "translation"), (0, first, "rotation"), (2, first, "scale"), (0, b, "rotation"))]})
    f.add("animations", {"name": "Wave", "samplers": [{"input": keys, "output": moves}], "channels": [
        {"sampler": 0, "target": {"node": figure if not bent else c, "path": "translation"}}, {"sampler": 0, "target": {"node": figure if not bent else c, "path": "translation"}}]})
    f.add("animations", {"samplers": [{"input": keys, "output": moves}], "channels": [{"sampler": 0, "target": {"node": a, "path": "translation"}}]})
    f.save("bent.glb" if bent else "skin.glb")


def morph():
    """Shape keys: names from three places, targets without positions, weights on nodes, animated."""
    f = File()
    p, n, uv, tri = grid(3, 1.0, 0.1)
    up = f.data([(0, k * 0.1, 0) for k in range(len(p))], name="Up by name")
    side = f.sparse(len(p), [2, 5, 6], [(1, 0, 0), (0.5, 0, 0), (0.25, 0, 1)])
    first = {"attributes": {"POSITION": f.data(p), "NORMAL": f.data(n)}, "indices": f.data(tri[:27], np.uint16), "targets": [{"POSITION": up}, {"NORMAL": up}, {"POSITION": side}]}
    second = {"attributes": first["attributes"], "indices": f.data(tri[27:], np.uint16), "targets": [{"POSITION": side}, {"NORMAL": up}, {"POSITION": up}]}
    named = f.mesh("Named", first, second, weights=[0.25, 0.5, -0.75], extras={"targetNames": ["Smile", "Skip", "Smile"], "more": 3})
    plain = f.mesh("Plain", first)
    nodes = [f.node("One", mesh=named), f.node("Two", mesh=named, weights=[2, 0, 0.5]), f.node("Three", mesh=named), f.node("Four", mesh=plain), f.node("Five", mesh=named, translation=[2, 0, 0]),
             f.node("Six", mesh=named, translation=[3, 0, 0])]
    keys = f.data([0, 1, 2.5, 3])
    f.add("scenes", {"nodes": nodes})
    values = [math.sin(k) for k in range(12)]
    cubic = [x for k in range(4) for x in (0, 0, 0, *values[k * 3:k * 3 + 3], 0, 0, 0)]
    f.add("animations", {"name": "Talk", "samplers": [{"input": keys, "output": f.data(values)}, {"input": keys, "output": f.data(cubic), "interpolation": "CUBICSPLINE"},
                                                     {"input": keys, "output": f.data([int(abs(v) * 255) for v in values], np.uint8, normalized=True), "interpolation": "STEP"}],
                         "channels": [{"sampler": s, "target": {"node": nodes[i], "path": "weights"}} for s, i in ((0, 3), (1, 4), (2, 5))]})
    f.save("morph.gltf")


def materials():
    """Every extension with and without textures, transforms and samplers."""
    f = File()
    png = {n: open(os.path.join(IMAGES, n + ".png"), "rb").read() for n in ("color", "rough", "metal", "normal")}
    f.j["images"] = [{"uri": "../../images/color.png"}, {"name": "Rough", "uri": "../../images/rough.png"}, {"name": "Packed", "bufferView": f.view(png["metal"]), "mimeType": "image/png"},
                     {"uri": "data:image/png;base64," + base64.b64encode(png["normal"]).decode()}, {"name": "Missing", "uri": "nowhere.png"}, {"name": "Again", "uri": "../../images/color.png"}]
    f.j["samplers"] = [{"wrapS": 33071, "wrapT": 33071, "magFilter": 9728, "minFilter": 9984}, {"wrapS": 33648, "wrapT": 33648, "magFilter": 9729, "minFilter": 9728},
                       {"wrapS": 33648, "wrapT": 10497}, {"wrapS": 33071, "wrapT": 33648, "minFilter": 9728}]
    f.j["textures"] = [{"source": 0}, {"source": 1, "sampler": 0}, {"source": 2, "sampler": 1}, {"source": 3, "sampler": 2}, {"source": 4, "sampler": 3}, {"source": 5}, {"sampler": 0}]
    moved = {"extensions": {"KHR_texture_transform": {"offset": [0.25, 0.5], "rotation": 0.6, "scale": [2, 3]}}}
    second = {"texCoord": 1}
    both = {"texCoord": 0, "extensions": {"KHR_texture_transform": {"scale": [0.5, 0.5], "texCoord": 1}}}
    ext = lambda **e: {"extensions": {k: v for k, v in e.items()}}
    pbr = lambda **p: {"pbrMetallicRoughness": p}
    made = {
        "Empty": {}, "Base": pbr(baseColorFactor=[0.5, 0.25, 0.125, 0.75], metallicFactor=0.3, roughnessFactor=0.7),
        "Blend": {"alphaMode": "BLEND", **pbr(baseColorFactor=[1, 1, 1, 0.4])}, "Mask": {"alphaMode": "MASK", "alphaCutoff": 0.3, **pbr(baseColorFactor=[1, 0, 1, 0.4])},
        "Map": pbr(baseColorTexture={"index": 0}), "Map factor": {"doubleSided": True, **pbr(baseColorTexture={"index": 1, **moved}, baseColorFactor=[0.5, 1, 1, 1])},
        "Map blend": {"alphaMode": "BLEND", **pbr(baseColorTexture={"index": 2}, baseColorFactor=[1, 1, 1, 0.5])},
        "Map mask": {"alphaMode": "MASK", "alphaCutoff": 0.2, **pbr(baseColorTexture={"index": 3, **second}, baseColorFactor=[1, 0.5, 1, 0.9])},
        "Map cutoff 0": {"alphaMode": "MASK", "alphaCutoff": 0, **pbr(baseColorTexture={"index": 0})}, "Map cutoff 2": {"alphaMode": "MASK", "alphaCutoff": 2, **pbr(baseColorTexture={"index": 0})},
        "Metal": pbr(metallicRoughnessTexture={"index": 2, **both}), "Metal factor": pbr(metallicRoughnessTexture={"index": 1}, metallicFactor=0.5, roughnessFactor=0.25),
        "Bumps": {"normalTexture": {"index": 3, "scale": 0.6, **second}, "occlusionTexture": {"index": 1, "strength": 0.7}}, "Shade": {"occlusionTexture": {"index": 2}},
        "Glow": {"emissiveFactor": [0.5, 0.5, 0.5], **ext(KHR_materials_emissive_strength={"emissiveStrength": 6})}, "Glow color": {"emissiveFactor": [0.5, 0.25, 0.75]},
        "Glow map": {"emissiveFactor": [0.5, 0.25, 0.75], "emissiveTexture": {"index": 0}, **ext(KHR_materials_emissive_strength={"emissiveStrength": 2})},
        "Glow map plain": {"emissiveFactor": [1, 1, 1], "emissiveTexture": {"index": 4}}, "No image": pbr(baseColorTexture={"index": 6}, metallicFactor=0),
        "Coat": ext(KHR_materials_clearcoat={"clearcoatFactor": 0.8}), "Coat rough": ext(KHR_materials_clearcoat={"clearcoatFactor": 0.8, "clearcoatRoughnessFactor": 0.4}),
        "Coat maps": ext(KHR_materials_clearcoat={"clearcoatFactor": 0.8, "clearcoatTexture": {"index": 1}, "clearcoatRoughnessFactor": 1, "clearcoatRoughnessTexture": {"index": 2}, "clearcoatNormalTexture": {"index": 3, "scale": 0.5}}),
        "Glass": ext(KHR_materials_transmission={"transmissionFactor": 0.9}, KHR_materials_ior={"ior": 1.33}, KHR_materials_dispersion={"dispersion": 0.4},
                     KHR_materials_volume={"thicknessFactor": 0.5, "attenuationDistance": 2.5, "attenuationColor": [0.2, 0.9, 0.4]}),
        "Glass maps": ext(KHR_materials_transmission={"transmissionFactor": 1, "transmissionTexture": {"index": 1}}, KHR_materials_volume={"thicknessFactor": 0.5, "thicknessTexture": {"index": 2}}),
        "Thin": ext(KHR_materials_volume={"attenuationColor": [0.2, 0.9, 0.4]}),
        "Specular": ext(KHR_materials_specular={"specularFactor": 0.6, "specularColorFactor": [0.9, 0.5, 0.1]}),
        "Specular maps": ext(KHR_materials_specular={"specularTexture": {"index": 0}, "specularFactor": 0.5, "specularColorTexture": {"index": 5}, "specularColorFactor": [0.9, 0.5, 0.1]}),
        "Sheen": ext(KHR_materials_sheen={"sheenColorFactor": [0.3, 0.6, 0.9], "sheenRoughnessFactor": 0.35}),
        "Sheen maps": ext(KHR_materials_sheen={"sheenColorFactor": [1, 1, 1], "sheenColorTexture": {"index": 0}, "sheenRoughnessFactor": 0.35, "sheenRoughnessTexture": {"index": 0}}),
        "Brushed": ext(KHR_materials_anisotropy={"anisotropyStrength": 0.6, "anisotropyRotation": 1.2}),
        "Brushed map": ext(KHR_materials_anisotropy={"anisotropyStrength": 0.6, "anisotropyRotation": 1.2, "anisotropyTexture": {"index": 3}}),
        "Film": ext(KHR_materials_iridescence={"iridescenceFactor": 0.7, "iridescenceIor": 1.6, "iridescenceThicknessMinimum": 150}),
        "Film maps": ext(KHR_materials_iridescence={"iridescenceFactor": 0.7, "iridescenceTexture": {"index": 1}, "iridescenceThicknessMinimum": 150, "iridescenceThicknessTexture": {"index": 2}}),
        "Unlit": {**pbr(baseColorFactor=[0.2, 0.4, 0.6, 1]), **ext(KHR_materials_unlit={})}, "Unlit map": {"alphaMode": "BLEND", **pbr(baseColorTexture={"index": 0}, baseColorFactor=[0.2, 0.4, 0.6, 0.5]), **ext(KHR_materials_unlit={})},
        "Gloss": ext(KHR_materials_pbrSpecularGlossiness={"diffuseFactor": [0.1, 0.2, 0.3, 1], "specularFactor": [0.4, 0.5, 0.6], "glossinessFactor": 0.7}),
        "Gloss maps": ext(KHR_materials_pbrSpecularGlossiness={"diffuseTexture": {"index": 0}, "specularFactor": [0.4, 0.5, 0.6], "glossinessFactor": 0.7, "specularGlossinessTexture": {"index": 1}}),
        "Notes": {"extras": {"author": "me", "size": 3}},
    }
    p, n, uv, tri = cube()
    a = {"POSITION": f.data(p), "NORMAL": f.data(n), "TEXCOORD_0": f.data(uv), "TEXCOORD_1": f.data(uv)}
    paint = {**a, "COLOR_0": f.data([(k / 24, 0.5, 1 - k / 24, 0.5) for k in range(24)])}
    corners = f.data(tri, np.uint8)
    nodes = []
    for i, (name, m) in enumerate(made.items()):
        f.add("materials", {"name": name, **m})
        nodes.append(f.node(name, translation=[i % 8 * 3, i // 8 * 3, 0], mesh=f.mesh(name, {"attributes": a, "indices": corners, "material": i})))
    at = lambda name: list(made).index(name)
    nodes.append(f.node("Painted", mesh=f.mesh("Painted", *({"attributes": paint, "indices": corners, "material": at(m)} for m in ("Base", "Blend", "Map", "Map blend", "Unlit", "Mask")),
                                               {"attributes": paint, "indices": corners}, {"attributes": a, "indices": corners, "material": at("Base")})))
    f.j["extensions"] = {"KHR_materials_variants": {"variants": [{"name": "Day"}, {"name": "Night"}]}}
    choice = {"KHR_materials_variants": {"mappings": [{"material": at("Glow"), "variants": [1]}, {"material": at("Base"), "variants": [0]}]}}
    nodes.append(f.node("Choice", mesh=f.mesh("Choice", {"attributes": a, "indices": corners, "material": at("Base"), "extensions": choice}, {"attributes": a, "indices": corners, "material": at("Base")})))
    f.add("scenes", {"nodes": nodes})
    f.save("materials.gltf")


def pointers():
    """KHR_animation_pointer on what the scene can hold."""
    f = File()
    p, n, uv, tri = cube()
    tex = f.add("textures", {"source": f.add("images", {"bufferView": f.view(open(os.path.join(IMAGES, "color.png"), "rb").read()), "mimeType": "image/png", "name": "color"})})
    f.j["materials"] = [{"name": "Plain", "emissiveFactor": [0.1, 0.2, 0.3], "extensions": {"KHR_materials_emissive_strength": {"emissiveStrength": 2}}, "pbrMetallicRoughness": {"baseColorFactor": [1, 0, 0, 1]}},
                        {"name": "Mapped", "alphaMode": "BLEND", "pbrMetallicRoughness": {"baseColorTexture": {"index": tex}, "metallicRoughnessTexture": {"index": tex}}},
                        {"name": "Never used", "pbrMetallicRoughness": {"metallicFactor": 0}}]
    f.j["cameras"] = [{"type": "perspective", "name": "Eye", "perspective": {"yfov": 0.7, "znear": 0.05, "zfar": 90}}, {"type": "orthographic", "name": "Flat", "orthographic": {"xmag": 2.5, "ymag": 4, "znear": 0.01, "zfar": 20}}]
    f.j["extensions"] = {"KHR_lights_punctual": {"lights": [{"type": "spot", "name": "Lamp", "intensity": 50, "spot": {"innerConeAngle": 0.3, "outerConeAngle": 0.6}}]}}
    a = {"POSITION": f.data(p), "NORMAL": f.data(n), "TEXCOORD_0": f.data(uv)}
    nodes = [f.node("Box %d" % i, mesh=f.mesh("Box %d" % i, {"attributes": a, "indices": f.data(tri, np.uint8), "material": i})) for i in (0, 1)]
    nodes += [f.node("Eye", camera=0), f.node("Flat", camera=1), f.node("Lamp", extensions={"KHR_lights_punctual": {"light": 0}})]
    f.add("scenes", {"nodes": nodes})
    keys = f.data([0, 1, 2])
    one = lambda *v: f.data(v)
    moves = {"/nodes/0/translation": f.data([(0, 0, 0), (1, 2, 3), (3, 2, 1)]), "/nodes/1/rotation": f.data([turn((0, 1, 0), k) for k in range(3)]),
             "/cameras/0/perspective/yfov": one(0.5, 0.7, 1), "/cameras/0/perspective/znear": one(0.1, 0.2, 0.3), "/cameras/0/perspective/zfar": one(10, 20, 30),
             "/cameras/1/orthographic/xmag": one(1, 6, 2), "/cameras/1/orthographic/ymag": one(3, 4, 5),
             "/extensions/KHR_lights_punctual/lights/0/color": f.data([(1, 0, 0), (0, 1, 0), (0, 0, 1)]),
             "/materials/0/pbrMetallicRoughness/baseColorFactor": f.data([(1, 0, 0, 1), (0, 1, 0, 0.5), (0, 0, 1, 0.2)]), "/materials/0/pbrMetallicRoughness/metallicFactor": one(0, 0.5, 1),
             "/materials/0/pbrMetallicRoughness/roughnessFactor": one(1, 0.5, 0), "/materials/0/emissiveFactor": f.data([(1, 0, 0), (0, 1, 0), (0, 0, 1)]),
             "/materials/0/extensions/KHR_materials_emissive_strength/emissiveStrength": one(1, 5, 9),
             "/materials/1/pbrMetallicRoughness/baseColorFactor": f.data([(1, 0, 0, 1), (0, 1, 0, 0.5), (0, 0, 1, 0.2)]), "/materials/1/pbrMetallicRoughness/roughnessFactor": one(1, 0.5, 0)}
    f.add("animations", {"name": "All", "samplers": [{"input": keys, "output": v} for v in moves.values()],
                         "channels": [{"sampler": i, "target": {"path": "pointer", "extensions": {"KHR_animation_pointer": {"pointer": p}}}} for i, p in enumerate(moves)]})
    f.save("pointers.glb")


def splats():
    f = File()
    rng = np.random.default_rng(7)
    prefix = "KHR_gaussian_splatting:"
    n = 6
    a = {"POSITION": f.data(rng.random((n, 3))), prefix + "ROTATION": f.data([turn((1, k, 2), k) for k in range(n)]), prefix + "SCALE": f.data(rng.random((n, 3))), prefix + "OPACITY": f.data(rng.random(n))}
    for d in range(4):
        for c in range(2 * d + 1):
            a[prefix + "SH_DEGREE_%d_COEF_%d" % (d, c)] = f.data(rng.random((n, 3)))
    f.add("scenes", {"nodes": [f.node("Splats", mesh=f.mesh("Splats", {"attributes": a, "mode": 0, "extensions": {"KHR_gaussian_splatting": {"kernel": "ellipse", "colorSpace": "srgb_rec709_display"}}}))]})
    f.save("splats.glb")


def all_files():
    os.makedirs(os.path.join(HERE, "in"), exist_ok=True)
    shapes()
    tree()
    skin(False)
    skin(True)
    morph()
    materials()
    pointers()
    splats()
