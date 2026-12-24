# SPDX-License-Identifier: GPL-3.0-or-later
"""fixtures/sweep.txt: the Curve to Mesh node, with caps, scales, miter limits and attributes."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fixture_lib import *


def curves(r, kinds, counts, name, extra):
    specs = []
    for kind in kinds:
        n = r.choice(counts)
        pts = spread(r.randint(0, 9999), n, 0.3 if name == "profile" else 1.0)
        if name == "profile":
            pts = [(x, y, 0) for x, y, _ in pts]
        s = dict(type=kind, points=pts, cyclic=r.random() > 0.5, res=r.choice([1, 2, 3]), normal_mode=r.randint(0, 1),
                 tilt=[r.uniform(-1, 1) for _ in range(n)], order=3, knots=r.choice([0, 1]))
        if kind == "BEZIER":
            s.update(tl=[r.randint(0, 3) for _ in range(n)], tr=[r.randint(0, 3) for _ in range(n)],
                     left=[[c + r.uniform(-0.3, 0.1) for c in p] for p in pts],
                     right=[[c + r.uniform(-0.1, 0.3) for c in p] for p in pts])
        specs.append(s)
    ob = make_curves(specs, name)
    data = ob.data
    n, k = len(data.points), len(data.curves)
    if extra:
        letter = name[0]
        put(data, letter + "_point", "FLOAT", "POINT", [r.uniform(-3, 3) for _ in range(n)])
        put(data, letter + "_curve", "INT", "CURVE", [r.randint(0, 99) for _ in range(k)])
        put(data, "material_index", "INT", "CURVE", [r.randint(0, 3) for _ in range(k)])
        put(data, "sharp_face", "BOOLEAN", "POINT", [r.random() > 0.5 for _ in range(n)])
    return ob


ATTRIBUTES = [("m_point", "f"), ("m_curve", "i"), ("p_point", "f"), ("p_curve", "i"), ("material_index", "i"),
              ("sharp_face", "i"), ("sharp_edge", "i")]
w = Writer("sweep.txt")


def write(name, r, main, profile, caps, scaled, miter):
    main.data.name = "main"
    t = Tree(main)
    scale = 1.0
    if scaled:
        put(main.data, "scale", "FLOAT", "POINT", [r.uniform(0.2, 2) for _ in range(len(main.data.points))])
        scale = t.field("scale")
    inputs = {"Scale": scale, "Fill Caps": caps, "Miter Scale": miter is not None}
    if miter is not None:
        inputs["Miter Scale Limit"] = miter
    if profile:
        info = t.node("GeometryNodeObjectInfo", inputs={"Object": profile})
        inputs["Profile Curve"] = next(o for o in info.outputs if o.type == "GEOMETRY")
    mesh = t.run(t.node("GeometryNodeCurveToMesh", t.input, inputs).outputs[0]).mesh
    v = np.zeros(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", v)
    if not np.isfinite(v).all():
        print("skipped", name, "not finite in Blender", (~np.isfinite(v)).sum(), "of", len(v), miter, scaled, [c.points_length for c in main.data.curves])
        return
    w.case(name)
    write_curves(w, main.data, "m_", [("m_point", "f"), ("m_curve", "i"), ("material_index", "i"), ("sharp_face", "i")])
    if profile:
        write_curves(w, profile.data, "p_", [("p_point", "f"), ("p_curve", "i"), ("material_index", "i"), ("sharp_face", "i")])
    w.i("caps", [caps])
    w.f("scale", get(main.data, "scale") if scaled else [1])
    w.f("miter", [] if miter is None else [miter])
    e = np.zeros(len(mesh.edges) * 2, np.int32)
    mesh.edges.foreach_get("vertices", e)
    f = np.zeros(len(mesh.polygons), np.int32)
    mesh.polygons.foreach_get("loop_start", f)
    cv = np.zeros(len(mesh.loops), np.int32)
    mesh.loops.foreach_get("vertex_index", cv)
    ce = np.zeros(len(mesh.loops), np.int32)
    mesh.loops.foreach_get("edge_index", ce)
    w.f("positions", v)
    w.i("edges", e)
    w.i("faces", list(f) + [len(cv)])
    w.i("corner_verts", cv)
    w.i("corner_edges", ce)
    for key, kind in ATTRIBUTES:
        a = get(mesh, key)
        if a is not None:
            (w.i if kind == "i" else w.f)("o_" + key, a)


ALL = ("POLY", "CATMULL_ROM", "BEZIER", "NURBS")
for seed in range(int(os.environ.get("SEEDS", "10"))):
    r = random.Random(seed)
    extra = seed % 3 != 2
    main = curves(r, r.sample(ALL, r.choice([1, 2, 4])), (1, 2, 3, 4), "main", extra)
    profile = curves(r, r.sample(ALL, r.choice([1, 2])), (2, 3, 4) if seed % 5 else (1, 3), "profile", extra)
    write("sweep_%d" % seed, r, main, profile, r.random() > 0.4, r.random() > 0.5,
          r.choice([None, 0.5, 2.0, 3.0, 4.0]))
write("wire", r, curves(r, ALL, (1, 2, 4), "main", True), None, False, False, None)
w.close()
