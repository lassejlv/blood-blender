# SPDX-License-Identifier: GPL-3.0-or-later
"""blender --background --threads 8 --factory-startup --python manifold.py -- SET OUT [COUNT] [SEED] [-v]

What make_fixtures.py cannot ask for. Eight threads, because the order of the edges of a mesh with 1000
faces or more follows the number of threads.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True

import bpy
import numpy as np
from mathutils import Matrix

import oracle
import shapes


def edges(runner, count, seed):
    """One mesh above and one below the size where Blender numbers edges in another way."""
    for segments, rings in ((34, 31), (12, 8)):
        yield runner.run([oracle.make_mesh("a", *shapes.uv_sphere(segments, rings)),
                          oracle.make_mesh("b", *shapes.scale(shapes.cube(), 0.1))], "INTERSECT", "MANIFOLD")


def random_op(rng):
    return oracle.OPS[int(rng.integers(3))]


def plane(runner, count, seed):
    """Half of the cuts by a single quad, which the solver takes for a plane, the others by a quad that
    is bent or turned the other way, and by pairs that the special case does not cover."""
    for i in range(count):
        rng = np.random.default_rng([seed, i])
        solid = shapes.place(shapes.closed(rng), rng, rng.choice(["free", "grid", "turn"]))
        quad = shapes.grid(1, 1, 0.3, rng if i % 8 == 7 else None)
        quad = shapes.place(quad, rng, rng.choice(["free", "grid", "turn"]))
        pair = [shapes.rounded(solid), shapes.rounded(quad)]
        if i % 16 == 3:
            pair.reverse()
        op = random_op(rng) if i % 8 == 1 else "DIFFERENCE"
        yield runner.run([oracle.make_mesh("m%d" % n, v, f) for n, (v, f) in enumerate(pair)], op, "MANIFOLD")


def moved(runner, count, seed):
    """Operands with transforms: turned, scaled unevenly, mirrored. The first one stays where it is,
    because Python does not get at the inverse that the modifier works with to the last bit."""
    for i in range(count):
        rng = np.random.default_rng([seed, i])
        operands = 2 + i % 3
        meshes = [oracle.make_mesh("m%d" % n, *shapes.rounded(shapes.closed(rng))) for n in range(operands)]
        transforms = [Matrix.Identity(4)]
        for n in range(1, operands):
            t = Matrix(shapes.random_rotation(rng).tolist()).to_4x4()
            for k in range(3):
                s = float(rng.uniform(0.3, 1.5)) * (-1 if rng.random() < 0.15 else 1)
                for r in range(3):
                    t[r][k] *= s
                t[k][3] = float(rng.uniform(-0.7, 0.7))
            transforms.append(t)
        yield runner.run(meshes, random_op(rng), "MANIFOLD", transforms=transforms)


def dense(runner, count, seed):
    """Above the sizes where the library goes parallel or takes another path."""
    for i in range(count):
        rng = np.random.default_rng([seed, i])
        meshes = []
        for n in range(2):
            k = int(rng.integers(0, 4))
            size = int(rng.integers(30, 140))
            s = [lambda: shapes.uv_sphere(2 * size, size), lambda: shapes.torus(2 * size, size),
                 lambda: shapes.uv_sphere(size, 2 * size), lambda: shapes.cylinder(20 * size, 0.7)][k]()
            meshes.append(oracle.make_mesh("m%d" % n, *shapes.rounded(shapes.place(s, rng, rng.choice(["free", "turn"])))))
        yield runner.run(meshes, random_op(rng), "MANIFOLD")


def tangled(rng):
    """Closed, but nothing else is right: corners anywhere or on a small grid, vertices run together,
    and sizes from tiny to huge."""
    v, f = shapes.join(*[shapes.closed(rng, 0) for _ in range(int(rng.integers(1, 3)))])
    p = np.array(v, dtype=float)
    how = int(rng.integers(5))
    if how == 0:
        p = rng.uniform(-1, 1, p.shape)
    elif how == 1:
        p = rng.integers(-2, 3, p.shape) / 2.0
    elif how == 2:
        p += rng.normal(0, 0.3, p.shape)
    elif how == 3:
        p = np.round(p * 2) / 2 + rng.choice([0.0, 1e-7, -1e-7, 1e-6], p.shape)
    at = np.arange(len(p))
    for _ in range(int(rng.integers(0, 4))):
        a, b = rng.integers(len(p), size=2)
        at[at == a] = b
    faces = []
    for face in f:
        face = [int(at[i]) for i in face]
        face = [i for n, i in enumerate(face) if i != face[n - 1]]
        if len(face) >= 3 and len(set(face)) == len(face):
            faces.append(face)
    p *= float(rng.choice([1.0, 1.0, 1.0, 1e-4, 1e4, 1e-18, 1e18]))
    return shapes.rounded(([tuple(q) for q in p.tolist()], faces))


def tangle(runner, count, seed, start=0):
    """Blender itself crashes on about one in 4000 of these."""
    for i in range(start, count):
        rng = np.random.default_rng([seed, i])
        meshes = [oracle.make_mesh("m%d" % n, *tangled(rng)) for n in range(2 + i % 3 // 2)]
        yield runner.run(meshes, random_op(rng), "MANIFOLD")


def crossing(runner, count, seed):
    """Through the Mesh Boolean node, which says which edges run where two operands cross ("isect")."""
    tree = bpy.data.node_groups.new("cut", "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    new = tree.nodes.new
    start, end, info = new("NodeGroupInput"), new("NodeGroupOutput"), new("GeometryNodeObjectInfo")
    cut, store = new("GeometryNodeMeshBoolean"), new("GeometryNodeStoreNamedAttribute")
    cut.operation, cut.solver = "DIFFERENCE", "MANIFOLD"
    store.data_type, store.domain = "BOOLEAN", "EDGE"
    store.inputs["Name"].default_value = "isect"
    for a, b in ((start.outputs[0], cut.inputs["Mesh 1"]), (info.outputs["Geometry"], cut.inputs["Mesh 2"]),
                 (cut.outputs["Mesh"], store.inputs["Geometry"]), (store.outputs[0], end.inputs[0]),
                 (cut.outputs["Intersecting Edges"], store.inputs["Value"])):
        tree.links.new(a, b)
    for i in range(count):
        rng = np.random.default_rng([seed, i])
        kind = ["free", "coplanar", "turn", "nested", "touch", "self"][i % 6]
        meshes = [oracle.make_mesh("m%d" % n, v, f) for n, (v, f) in enumerate(shapes.operands(rng, kind, 2))]
        obs = [bpy.data.objects.new("o%d" % n, me) for n, me in enumerate(meshes)]
        for ob in obs:
            runner.coll.objects.link(ob)
        info.inputs["Object"].default_value = obs[1]
        obs[0].modifiers.new("n", "NODES").node_group = tree
        dg = bpy.context.evaluated_depsgraph_get()
        me = obs[0].evaluated_get(dg).data
        body = [struct.pack("<4Bd", 2, 2, 4, 2, 0.0)]
        for m in meshes:
            body.append(np.eye(4, dtype=np.float32).tobytes() + struct.pack("<I", 0) + oracle.pack_mesh(m))
        body.append(struct.pack("<B", 1) + oracle.pack_mesh(me))
        blob = b"".join(body)
        stats = (len(me.vertices), len(me.edges), len(me.polygons), 0.0)
        for ob in obs:
            bpy.data.objects.remove(ob)
        for m in meshes:
            bpy.data.meshes.remove(m)
        yield struct.pack("<I", len(blob)) + blob, stats


def main(argv):
    verbose = "-v" in argv
    argv = [a for a in argv if a != "-v"]
    count = int(argv[2]) if len(argv) > 2 else 0
    seed = int(argv[3]) if len(argv) > 3 else 1
    cases = []
    for blob, stats in globals()[argv[0]](oracle.Runner(), count, seed):
        cases.append(blob)
        if verbose:
            print("case", len(cases) - 1, stats)
    oracle.write(argv[1], cases)
    print("wrote", argv[1], len(cases), "cases", os.path.getsize(argv[1]), "bytes")


main(sys.argv[sys.argv.index("--") + 1:])
