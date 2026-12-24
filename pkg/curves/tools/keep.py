# SPDX-License-Identifier: GPL-3.0-or-later
"""fixtures/keep.txt: deleting points and curves, bounding boxes, mesh edges to curves."""
import os
import random
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fixture_lib import *

w = Writer("keep.txt")
r = random.Random(11)
KINDS = ("POLY", "CATMULL_ROM", "BEZIER", "NURBS")
for case in range(int(os.environ.get("SEEDS", "3"))):
    specs = []
    for i in range(8):
        n = r.randint(1, 6)
        specs.append(dict(type=r.choice(KINDS), points=spread(r.randint(0, 9999), n), cyclic=r.random() > 0.5, res=3,
                          order=r.choice([2, 3, 4]), knots=0, radius=[r.uniform(0, 0.5) for _ in range(n)],
                          tilt=[r.random() for _ in range(n)], weights=[r.uniform(0.5, 2) for _ in range(n)],
                          tl=[r.randint(0, 3) for _ in range(n)], tr=[r.randint(0, 3) for _ in range(n)]))
    ob = make_curves(specs)
    n, k = len(ob.data.points), len(ob.data.curves)
    put(ob.data, "a_float", "FLOAT", "POINT", [r.random() for _ in range(n)])
    put(ob.data, "a_curve", "FLOAT", "CURVE", [r.random() for _ in range(k)])
    extra = [("a_float", "f"), ("a_curve", "f")]
    for domain, name, num in (("POINT", "points", n), ("CURVE", "curves", k)):
        gone = [r.random() > 0.6 for _ in range(num)]
        put(ob.data, "gone_" + name, "BOOLEAN", domain, gone)
        t = Tree(ob)
        left = t.run(t.node("GeometryNodeDeleteGeometry", t.input, {"Selection": t.field("gone_" + name, "BOOLEAN")}, domain=domain).outputs[0]).curves
        if left is None:
            continue
        w.case("keep_" + name)
        write_curves(w, ob.data, extra=extra)
        w.i("gone", gone)
        write_curves(w, left, "o_", extra=extra)
    for use in (False, True):
        t = Tree(ob)
        box = t.node("GeometryNodeBoundBox", t.input, {"Use Radius": use})
        g = t.node("GeometryNodeMeshLine", inputs={"Count": 1}).outputs[0]
        g = t.store(t.store(g, "lo", box.outputs["Min"], "FLOAT_VECTOR"), "hi", box.outputs["Max"], "FLOAT_VECTOR")
        mesh = t.run(g).mesh
        w.case("bounds_radius" if use else "bounds")
        write_curves(w, ob.data)
        w.f("box", np.concatenate([get(mesh, "lo"), get(mesh, "hi")]))

    verts = r.randint(8, 24)
    edges = set()
    while len(edges) < verts * (0.7 + 0.2 * (case % 3)):
        a, b = r.randrange(verts), r.randrange(verts)
        if a != b and (b, a) not in edges:
            edges.add((a, b))
    if case % 3 == 0:  # two loops and a chain, which random edges rarely make
        edges = [(0, 1), (1, 2), (2, 0), (4, 3), (4, 5), (6, 5), (6, 3)] + [(i, i + 1) for i in range(7, verts - 1)]
    mesh = bpy.data.meshes.new("e")
    mesh.from_pydata(spread(case, verts), sorted(edges, key=lambda e: r.random()), [])
    ob = bpy.data.objects.new("e", mesh)
    bpy.context.scene.collection.objects.link(ob)
    t = Tree(ob)
    curves = t.run(t.node("GeometryNodeMeshToCurve", t.input).outputs[0]).curves
    e = np.zeros(len(mesh.edges) * 2, np.int32)
    mesh.edges.foreach_get("vertices", e)
    w.case("edges")
    w.f("positions", [c for p in spread(case, verts) for c in p])
    w.i("edges", e)
    write_curves(w, curves, "o_")

# deleting points of a curve with its own knots, order 4 and 3, which Blender supports
folder = tempfile.mkdtemp()
for i, (n, order) in enumerate([(7, 4), (9, 4), (8, 3), (10, 3)]):
    knots = [0.0]
    for _ in range(n + order - 1):
        knots.append(round(knots[-1] + r.choice([0.5, 1, 1.75]), 4))
    path = os.path.join(folder, "k%d.obj" % i)
    pts = spread(i, n)
    with open(path, "w") as f:
        for p in pts:
            f.write("v %r %r %r 1.0\n" % p)
        f.write("g c\ncstype rat bspline\ndeg %d\ncurv %r %r %s\nparm u %s\nend\n" % (
            order - 1, knots[order - 1], knots[n], " ".join(str(k + 1) for k in range(n)), " ".join(map(str, knots))))
    ob = bpy.data.objects.new("empty", bpy.data.meshes.new("empty"))
    bpy.context.scene.collection.objects.link(ob)
    gone = [i % 2, n // 2]
    for delete in (False, True):
        t = Tree(ob)
        g = t.node("GeometryNodeRealizeInstances", t.node("GeometryNodeImportOBJ", inputs={"Path": path}).outputs[0]).outputs[0]
        if delete:
            index = t.node("GeometryNodeInputIndex").outputs[0]
            tests = [t.node("FunctionNodeCompare", inputs={0: index, 1: x}, data_type="INT", operation="EQUAL").outputs[0] for x in gone]
            either = t.node("FunctionNodeBooleanMath", inputs={0: tests[0], 1: tests[1]}, operation="OR").outputs[0]
            g = t.node("GeometryNodeDeleteGeometry", g, {"Selection": either}, domain="POINT").outputs[0]
            mesh = t.run(t.node("GeometryNodeCurveToMesh", g).outputs[0]).mesh
            v = np.zeros(len(mesh.vertices) * 3, np.float32)
            mesh.vertices.foreach_get("co", v)
            w.i("gone", [k in gone for k in range(n)])
            w.f("e_positions", v)
        else:
            w.case("keep_knots")
            write_curves(w, t.run(g).curves)
            w.f("custom", knots)
w.close()
