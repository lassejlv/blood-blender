# SPDX-License-Identifier: GPL-3.0-or-later
"""Fixtures for noise/ from the Blender binary: noise.cc through the texture nodes evaluated on the
points of a mesh, and noise_c.cc through mathutils.noise.
~/blender/blender --background --python pkg/geom/tests/gen/noise_binary.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import noise

import fix

R = fix.rng(53)
COUNT = 24
POINTS = [fix.vec(R, 6.0) for _ in range(COUNT - 4)] + [(0.0, 0.0, 0.0), (-1.0, 2.0, 3.0), (250000.5, -3000000.25, 12.5), (1.0e-3, -1.0e-3, 99999.9)]
POINTS = [tuple(fix.f32(c) for c in p) for p in POINTS]
TYPES = ["MULTIFRACTAL", "FBM", "HYBRID_MULTIFRACTAL", "RIDGED_MULTIFRACTAL", "HETERO_TERRAIN"]
METRICS = ["EUCLIDEAN", "MANHATTAN", "CHEBYCHEV", "MINKOWSKI"]
FEATURES = ["F1", "F2", "SMOOTH_F1", "DISTANCE_TO_EDGE", "N_SPHERE_RADIUS"]
BASES = ["BLENDER", "PERLIN_ORIGINAL", "PERLIN_NEW", "VORONOI_F1", "VORONOI_F2", "VORONOI_F3", "VORONOI_F4",
         "VORONOI_F2F1", "VORONOI_CRACKLE", "CELLNOISE"]
DISTANCES = ["DISTANCE", "DISTANCE_SQUARED", "MANHATTAN", "CHEBYCHEV", "MINKOVSKY_HALF", "MINKOVSKY_FOUR", "MINKOVSKY"]

mesh = bpy.data.meshes.new("points")
mesh.from_pydata(POINTS, [], [])
ob = bpy.data.objects.new("points", mesh)
bpy.context.scene.collection.objects.link(ob)
KINDS = {"VALUE": "FLOAT", "VECTOR": "FLOAT_VECTOR", "RGBA": "FLOAT_COLOR"}


def evaluate(kind, props, inputs, outputs):
    """The outputs of one texture node at every point. W is the x of the position plus 0.5."""
    tree = bpy.data.node_groups.new("t", "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    new, link = tree.nodes.new, tree.links.new
    tex, pos = new(kind), new("GeometryNodeInputPosition")
    for k, v in props.items():
        setattr(tex, k, v)
    vector, w = (next((s for s in tex.inputs if s.identifier == k and s.enabled), None) for k in ("Vector", "W"))
    if vector:
        link(pos.outputs[0], vector)
    if w:
        split, add = new("ShaderNodeSeparateXYZ"), new("ShaderNodeMath")
        link(pos.outputs[0], split.inputs[0])
        link(split.outputs[0], add.inputs[0])
        add.inputs[1].default_value = 0.5
        link(add.outputs[0], w)
    for k, v in inputs.items():
        next(s for s in tex.inputs if s.identifier == k).default_value = v
    last = new("NodeGroupInput").outputs[0]
    for name in outputs:
        out, store = tex.outputs[name], new("GeometryNodeStoreNamedAttribute")
        store.data_type = KINDS[out.type]
        store.inputs["Name"].default_value = "o" + name
        link(last, store.inputs["Geometry"])
        link(out, next(s for s in store.inputs if s.name == "Value" and s.enabled))
        last = store.outputs[0]
    link(last, new("NodeGroupOutput").inputs[0])
    mod = ob.modifiers.new("n", "NODES")
    mod.node_group = tree
    data = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    rows = [[] for _ in POINTS]
    for name in outputs:
        for row, x in zip(rows, data.attributes["o" + name].data):
            row.extend([x.value] if hasattr(x, "value") else list(x.vector) if hasattr(x, "vector") else list(x.color)[:3])
    ob.modifiers.remove(mod)
    bpy.data.node_groups.remove(tree)
    return rows


def put(rows):
    for row in rows:
        F.f(*row)


F = fix.Fixture("noise_nodes.txt", "The texture nodes at 24 points; W is x + 0.5")
F.tag("points")
F.vecs(POINTS)
F.tag("white")
for d in range(1, 5):
    put(evaluate("ShaderNodeTexWhiteNoise", {"noise_dimensions": "%dD" % d}, {}, ["Value", "Color"]))
runs = [(d, t, n) for d in range(1, 5) for t in range(5) for n in ((0, 1) if t == 1 else (0,))]
F.tag("noise")
F.i(len(runs))
for n, (d, t, norm) in enumerate(runs):
    q = [fix.f32(x) for x in (R.uniform(0.3, 3), (2.0, R.uniform(0, 5))[n % 2], R.uniform(0, 1), R.uniform(1, 3), R.uniform(-1, 1.5),
                              R.uniform(0, 3), (0.0, R.uniform(-1, 1))[n // 2 % 2])]
    F.i(d, t, norm)
    F.f(*q)
    put(evaluate("ShaderNodeTexNoise", {"noise_dimensions": "%dD" % d, "noise_type": TYPES[t], "normalize": bool(norm)},
                 dict(zip(("Scale", "Detail", "Roughness", "Lacunarity", "Offset", "Gain", "Distortion"), q)), ["Factor", "Color"]))
runs = [(d, f, m) for d in range(1, 5) for f in range(5) for m in (range(4) if d > 1 and f < 3 else (0,))]
F.tag("voronoi")
F.i(len(runs))
for n, (d, f, m) in enumerate(runs):
    norm = n % 2
    q = [fix.f32(x) for x in (R.uniform(0.3, 3), (0.0, R.uniform(0, 3))[n % 3 == 0], R.uniform(0, 1), R.uniform(1, 3), R.uniform(0.05, 1),
                              R.uniform(0.4, 4), (1.0, R.uniform(0, 1))[n % 2])]
    F.i(d, f, m, norm)
    F.f(*q)
    rows = evaluate("ShaderNodeTexVoronoi", {"voronoi_dimensions": "%dD" % d, "feature": FEATURES[f], "distance": METRICS[m], "normalize": bool(norm)},
                    dict(zip(("Scale", "Detail", "Roughness", "Lacunarity", "Smoothness", "Exponent", "Randomness"), q)),
                    ["Radius"] if f == 4 else ["Distance"] if f == 3 else ["Distance", "Color"] + ["Position"] * (d > 1) + ["W"] * (d in (1, 4)))
    put(rows)
F.tag("gabor")
F.i(10)
for n in range(10):
    q = [fix.f32(x) for x in (R.uniform(0.3, 3), R.uniform(0, 5), (0.0, 1.0, R.uniform(0, 1))[n % 3], R.uniform(-3, 3))]
    o = (0.0, 0.0, 1.0) if n == 8 else fix.vec(R, 1.0)
    F.f(*q, *o)
    names = ("Scale", "Frequency", "Anisotropy")
    put(evaluate("ShaderNodeTexGabor", {"gabor_type": "2D"}, dict(zip(names, q), **{"Orientation 2D": q[3]}), ["Value", "Phase", "Intensity"]))
    put(evaluate("ShaderNodeTexGabor", {"gabor_type": "3D"}, dict(zip(names, q), **{"Orientation 3D": o}), ["Value", "Phase", "Intensity"]))
F.save()

F = fix.Fixture("noise_mathutils.txt", "mathutils.noise with every basis and distance")
F.tag("basis")
F.i(200)
for n in range(200):
    p, b, b2 = fix.vec(R, (5.0, 300.0)[n % 5 == 0]), n % 10, R.randrange(10)
    q = [fix.f32(x) for x in (R.uniform(0, 2), R.uniform(0.5, 3), (3.0, R.uniform(0, 5))[n % 3 != 0], R.uniform(-1, 1.5), R.uniform(0, 3))]
    F.f(*p)
    F.i(b, b2)
    F.f(*q)
    k, (h, lac, octaves, offset, gain) = {"noise_basis": BASES[b]}, q
    F.f(noise.noise(p, **k), noise.fractal(p, h, lac, octaves, **k), noise.multi_fractal(p, h, lac, octaves, **k),
        noise.hetero_terrain(p, h, lac, octaves, offset, **k), noise.hybrid_multi_fractal(p, h, lac, octaves, offset, gain, **k),
        noise.ridged_multi_fractal(p, h, lac, octaves, offset, gain, **k),
        noise.variable_lacunarity(p, offset, noise_type1=BASES[b], noise_type2=BASES[b2]), noise.cell(p), *noise.cell_vector(p))
F.tag("voronoi")
F.i(140)
for n in range(140):
    p, e = fix.vec(R, 5.0), fix.f32(R.uniform(0.3, 5))
    F.f(*p)
    F.i(n % 7)
    F.f(e)
    da, pa = noise.voronoi(p, distance_metric=DISTANCES[n % 7], exponent=e)
    F.f(*da, *(c for v in pa for c in v))
F.save()
