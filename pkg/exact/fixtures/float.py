# SPDX-License-Identifier: GPL-3.0-or-later
"""What the Float solver makes of transforms, materials, thresholds, flags and attributes of every type,
through the modifier, the Mesh Boolean node and edit mode. Load pin_edges.so (see pin_edges.c) or the
order of the results will not repeat.

    blender --background --factory-startup --python float.py -- modifier|node|edit COUNT SEED OUT [KIND]

modifier, node:
    "BXT1"  u32 cases, each: f32 threshold, u8 1 for the node, then a case as in oracle.py
edit:
    "BXE1"  u32 cases, each: f32 threshold, u8 use_self, u8 separate, i8 operation (-1 none), u8 found any
            the mesh, i8[faces] sides, the result, u32 count and the edges Blender selected as cuts
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

import oracle
import shapes


class Shown:
    """An attribute or mesh with the internal attributes (hidden, selected) in view of pack_mesh."""
    SKIP = (".edge_verts", ".corner_vert", ".corner_edge")

    def __init__(self, x):
        self.x = x

    def __getattr__(self, name):
        if name == "is_internal":
            return False
        if name == "attributes":
            return [Shown(a) for a in self.x.attributes if a.name not in Shown.SKIP]
        return getattr(self.x, name)


def random_values(rng, kind, n):
    code, prop, width, dtype = oracle.TYPES[kind]
    if kind == "INT":
        return rng.integers(-2**31, 2**31, n) if rng.random() < 0.3 else rng.integers(-99, 99, n)
    if kind == "INT8":
        return rng.integers(-128, 128, n)
    if kind == "BOOLEAN":
        return rng.random(n) < 0.5
    if kind == "INT32_2D":
        return rng.integers(-99, 99, 2 * n)
    if kind == "QUATERNION":
        q = rng.normal(size=(n, 4))
        return (q / np.linalg.norm(q, axis=1, keepdims=True)).ravel()
    if kind in ("BYTE_COLOR", "FLOAT_COLOR"):
        return rng.random(4 * n)
    return rng.normal(size=width * n)


def dress(me, rng, base):
    """Random attributes. The same few names, so that operands clash in type and domain."""
    sizes = {"POINT": len(me.vertices), "EDGE": len(me.edges), "FACE": len(me.polygons), "CORNER": len(me.loops)}
    oracle.tag_attrs(me, rng, base)
    names = ["a%d" % i for i in range(12)]
    kinds = list(oracle.TYPES)
    for i, name in enumerate(names):
        if rng.random() < 0.5:
            continue
        kind, domain = kinds[i % len(kinds)], oracle.DOMAINS[(i // 3 + i) % 4]
        if rng.random() < 0.15:
            kind = str(rng.choice(kinds))
        if rng.random() < 0.15:
            domain = str(rng.choice(oracle.DOMAINS))
        a = me.attributes.new(name, kind, domain)
        a.data.foreach_set(oracle.TYPES[kind][1], random_values(rng, kind, sizes[domain]).astype(
            bool if kind == "BOOLEAN" else np.float32 if oracle.TYPES[kind][3] in (np.float32, np.uint8) else np.int32))
    for name, domain in (("sharp_edge", "EDGE"), ("uv_seam", "EDGE"), ("sharp_face", "FACE"), (".hide_edge", "EDGE")):
        if rng.random() < 0.3 and sizes[domain] and name not in me.attributes:
            a = me.attributes.new(name, "BOOLEAN", domain)
            a.data.foreach_set("value", rng.random(sizes[domain]) < 0.3)


def loosen(s, rng):
    """Some vertices and edges without faces."""
    v, f = list(s[0]), s[1]
    edges = []
    if rng.random() < 0.25:
        n = len(v)
        extra = rng.uniform(-1, 1, (int(rng.integers(1, 5)), 3)).astype(np.float32)
        v += [tuple(map(float, p)) for p in extra]
        for i in range(n, len(v) - 1):
            edges.append((i, i + 1) if rng.random() < 0.7 else (i, int(rng.integers(n))))
    return v, f, edges


def meshes_of(rng, kind, count):
    out = []
    for n, s in enumerate(shapes.operands(rng, kind, count)):
        v, f, e = loosen(s, rng)
        me = oracle.make_mesh("m%d" % n, v, f, (), e)
        dress(me, rng, n + 1)
        out.append(me)
    return out


def random_matrix(rng):
    if rng.random() < 0.3:
        return Matrix.Identity(4)
    size = [float(x) for x in rng.uniform(0.5, 1.5, 3)]
    if rng.random() < 0.4:
        size = [size[0]] * 3
    if rng.random() < 0.3:
        size[int(rng.integers(3))] *= -1
    turn = Euler([float(x) for x in rng.uniform(-3, 3, 3)])
    return Matrix.LocRotScale(Vector([float(x) for x in rng.uniform(-0.6, 0.6, 3)]), turn, Vector(size))


def give_materials(me, rng, pool):
    for _ in range(int(rng.integers(0, 4))):
        me.materials.append(pool[int(rng.integers(len(pool)))])


def modifier_remap(a, b):
    """BKE_object_material_remap_calc, and what the modifier does without slots."""
    if not len(b.materials):
        return []
    to = {}
    for i, m in enumerate(a.materials):
        to.setdefault(m, i)
    out = [i if i < len(a.materials) else 0 for i in range(len(b.materials))]
    for i, m in enumerate(b.materials):
        if not (i < len(a.materials) and a.materials[i] == m) and m in to:
            out[i] = to[m]
    return out


def node_remaps(meshes, difference):
    order, out = [], []
    def index(m):
        if m not in order:
            order.append(m)
        return order.index(m)
    for n, me in enumerate(meshes):
        if n == 0 and difference:
            for m in (list(me.materials) or [None]):
                index(m)
            out.append([])
        else:
            out.append([index(m) if m else -1 for m in me.materials])
    return out


def node_group(obs, op):
    g = bpy.data.node_groups.new("b", "GeometryNodeTree")
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    b = g.nodes.new("GeometryNodeMeshBoolean")
    b.operation, b.solver = op, "FLOAT"
    out = g.nodes.new("NodeGroupOutput")
    several = [s for s in b.inputs if s.is_multi_input][0]
    links = []
    for n, ob in enumerate(obs):
        if n == 0 and op == "DIFFERENCE":
            g.links.new(g.nodes.new("NodeGroupInput").outputs[0], b.inputs[0])
            continue
        info = g.nodes.new("GeometryNodeObjectInfo")
        info.transform_space = "RELATIVE"
        info.inputs["Object"].default_value = ob
        info.inputs["As Instance"].default_value = True
        links.append(info.outputs["Geometry"])
    # The node reads its links from the last one made to the first.
    for s in reversed(links):
        g.links.new(s, several)
    g.links.new(b.outputs[0], out.inputs[0])
    return g


def solid_case(runner, rng, kind, node, pool):
    count = 2 if rng.random() < 0.6 else int(rng.integers(3, 5))
    meshes = meshes_of(rng, kind, count)
    for me in meshes:
        give_materials(me, rng, pool)
    op = oracle.OPS[int(rng.integers(3))]
    if op == "INTERSECT" and count > 2 and not node:
        op = "UNION"
    threshold = 1e-6 if node or rng.random() < 0.5 else float(rng.choice([0.0, 1e-7, 1e-5, 1e-4, 1e-3, 0.01]))
    places = [Matrix.Identity(4)] + [random_matrix(rng) for _ in meshes[1:]]
    obs = []
    for n, me in enumerate(meshes):
        ob = bpy.data.objects.new("o%03d" % n, me)
        ob.matrix_world = places[n]
        runner.coll.objects.link(ob)
        obs.append(ob)
    host = obs[0]
    group = None
    if node:
        group = node_group(obs, op)
        if op != "DIFFERENCE":
            host = bpy.data.objects.new("host", bpy.data.meshes.new("empty"))
            runner.coll.objects.link(host)
        md = host.modifiers.new("n", "NODES")
        md.node_group = group
    else:
        md = host.modifiers.new("b", "BOOLEAN")
        md.operation, md.solver, md.double_threshold = op, "FLOAT", threshold
        if count == 2:
            md.object = obs[1]
        else:
            for ob in obs[1:]:
                runner.extra.objects.link(ob)
            md.operand_type, md.collection = "COLLECTION", runner.extra
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    ev = host.evaluated_get(dg)
    remaps = node_remaps(meshes, op == "DIFFERENCE") if node else [[]] + [modifier_remap(meshes[0], m) for m in meshes[1:]]
    body = [struct.pack("<4Bd", oracle.OPS.index(op), 1, 0, count, ev.modifiers[0].execution_time)]
    for n, me in enumerate(meshes):
        body.append(np.array(obs[n].evaluated_get(dg).matrix_world, np.float32).tobytes())
        body.append(struct.pack("<I%dh" % len(remaps[n]), len(remaps[n]), *remaps[n]))
        body.append(oracle.pack_mesh(Shown(me)))
    body.append(struct.pack("<B", 1) + oracle.pack_mesh(Shown(ev.data)))
    blob = b"".join(body)
    for ob in obs + ([host] if host not in obs else []):
        data = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(data)
    if group:
        bpy.data.node_groups.remove(group)
    return struct.pack("<fBI", threshold, node, len(blob)) + blob


def edit_case(runner, rng, kind):
    parts = shapes.operands(rng, kind, 2)
    v, f, e = loosen(shapes.join(*parts), rng)
    me = oracle.make_mesh("e", v, f, (), e)
    dress(me, rng, 1)
    first = len(parts[0][1])
    nf = len(me.polygons)
    use_self = rng.random() < 0.4
    select = np.ones(nf, bool) if use_self and rng.random() < 0.6 else np.arange(nf) >= first
    hide = rng.random(nf) < 0.1 if rng.random() < 0.2 else np.zeros(nf, bool)
    select &= ~hide
    op = -1 if use_self or rng.random() < 0.5 else int(rng.integers(3))
    swap = op >= 0 and rng.random() < 0.3
    separate = op < 0 and rng.random() < 0.4
    threshold = 1e-6 if rng.random() < 0.6 else float(rng.choice([0.0, 1e-5, 1e-4, 1e-3]))
    if use_self:
        sides = np.where(select, 0, -1)
    else:
        sides = np.where(hide, -1, np.where(select, 0 if swap else 1, 1 if swap else 0))
    me.vertices.foreach_set("select", np.zeros(len(me.vertices), bool))
    me.edges.foreach_set("select", np.zeros(len(me.edges), bool))
    me.polygons.foreach_set("select", select)
    me.polygons.foreach_set("hide", hide)
    before = oracle.pack_mesh(me)
    ob = bpy.data.objects.new("edit", me)
    runner.coll.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.context.tool_settings.mesh_select_mode = (False, True, False)
    # When anything was cut, Blender selects the cut edges and nothing else.
    bpy.ops.object.mode_set(mode="EDIT")
    if op < 0:
        bpy.ops.mesh.intersect(mode="SELECT" if use_self else "SELECT_UNSELECT",
                               separate_mode="ALL" if separate else "NONE", threshold=threshold, solver="FLOAT")
    else:
        bpy.ops.mesh.intersect_boolean(operation=("INTERSECT", "UNION", "DIFFERENCE")[op], use_swap=swap,
                                       threshold=threshold, solver="FLOAT")
    bpy.ops.object.mode_set(mode="OBJECT")
    cuts = np.empty(len(me.edges), bool)
    me.edges.foreach_get("select", cuts)
    cuts = np.nonzero(cuts)[0].astype(np.uint32)
    after = oracle.pack_mesh(me)
    if not select.any():
        after = before
    blob = struct.pack("<fBBbB", threshold, use_self, separate, op, after != before)
    blob += before + sides.astype(np.int8).tobytes() + after + struct.pack("<I", len(cuts)) + cuts.tobytes()
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    return blob


def main(argv):
    what, count, seed, out = argv[0], int(argv[1]), int(argv[2]), argv[3]
    runner = oracle.Runner()
    pool = [bpy.data.materials.new("mat%d" % i) for i in range(4)]
    cases = []
    for i in range(count):
        rng = np.random.default_rng([seed, i])
        kind = argv[4] if len(argv) > 4 else shapes.KINDS[i % len(shapes.KINDS)]
        cases.append(edit_case(runner, rng, kind) if what == "edit" else solid_case(runner, rng, kind, what == "node", pool))
    with open(out, "wb") as f:
        f.write((b"BXE1" if what == "edit" else b"BXT1") + struct.pack("<I", count) + b"".join(cases))
    print("wrote", out, count, os.path.getsize(out))


main(sys.argv[sys.argv.index("--") + 1:])
