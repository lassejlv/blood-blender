# SPDX-License-Identifier: GPL-3.0-or-later
"""fixtures/knots.txt: NURBS curves with their own knots, which only get into Blender through an OBJ file."""
import os
import random
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fixture_lib import *

w = Writer("knots.txt")
r = random.Random(3)
folder = tempfile.mkdtemp()
for i, (n, order) in enumerate([(4, 4), (5, 3), (6, 4), (7, 4), (8, 3), (9, 5), (6, 2), (10, 4)] * 2):
    knots = [0.0]
    for _ in range(n + order - 1):
        knots.append(round(knots[-1] + r.choice([0, 0.5, 1, 1, 1.75]), 4))
    if i % 2:
        knots[:order] = [knots[order - 1]] * order
        knots[-order:] = [knots[n]] * order
    if knots[n] <= knots[order - 1]:
        continue  # nothing to evaluate, and Blender reads outside its arrays
    pts = spread(i, n)
    path = os.path.join(folder, "k%d.obj" % i)  # Blender caches files by name
    with open(path, "w") as f:
        for p in pts:
            f.write("v %r %r %r %r\n" % (*p, 1.0))
        f.write("g c\ncstype rat bspline\ndeg %d\ncurv %r %r %s\nparm u %s\nend\n" % (
            order - 1, knots[order - 1], knots[n], " ".join(str(k + 1) for k in range(n)), " ".join(map(str, knots))))
    ob = bpy.data.objects.new("empty", bpy.data.meshes.new("empty"))
    bpy.context.scene.collection.objects.link(ob)
    t = Tree(ob)
    g = t.node("GeometryNodeRealizeInstances", t.node("GeometryNodeImportOBJ", inputs={"Path": path}).outputs[0]).outputs[0]
    curves = t.run(g).curves
    if list(get(curves, "knots_mode")) != [4]:
        continue  # Blender found these knots to be of a kind it knows
    w.case("knots_%d" % i)
    write_curves(w, curves)
    w.f("custom", knots)
    for key, reverse in (("e_positions", False), ("r_positions", True)):
        t = Tree(ob)
        g = t.node("GeometryNodeRealizeInstances", t.node("GeometryNodeImportOBJ", inputs={"Path": path}).outputs[0]).outputs[0]
        if reverse:
            g = t.node("GeometryNodeReverseCurve", g).outputs[0]
        # Resample Curve crashes Blender 5.3.1 when a curve has its own knots; a wire mesh shows the same points
        mesh = t.run(t.node("GeometryNodeCurveToMesh", g).outputs[0]).mesh
        v = np.zeros(len(mesh.vertices) * 3, np.float32)
        mesh.vertices.foreach_get("co", v)
        w.f(key, v)
w.close()
