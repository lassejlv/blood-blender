# SPDX-License-Identifier: GPL-3.0-or-later
"""Noise, trees and random numbers, from Blender's own Python modules."""
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector, bvhtree, kdtree, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fix

f = Fix()
rs = np.random.RandomState(7)

# Noise: every basis, on both sides of zero.
p = (rs.rand(60, 3) * 24 - 12).astype("f4")
f.add("noise.points", "f", p)
BASES = ["BLENDER", "PERLIN_ORIGINAL", "PERLIN_NEW", "VORONOI_F1", "VORONOI_F2", "VORONOI_F3", "VORONOI_F4",
         "VORONOI_F2F1", "VORONOI_CRACKLE", "CELLNOISE"]
for i, b in enumerate(BASES):
    f.add(f"noise.{i}", "f", [noise.noise(Vector(map(float, q)), noise_basis=b) for q in p])
# mathutils adds up its own octaves out of `BLI_noise_generic_noise`, so only the bases are compared.

# kd-tree: a grid gives many ties, which only the same node order breaks the same way.
pts = [(x * 0.5, y * 0.5, z * 0.5) for x in range(8) for y in range(7) for z in range(6)]
pts += [tuple(map(float, q)) for q in (rs.rand(300, 3) * 4).astype("f4")]
tree = kdtree.KDTree(len(pts))
for i, q in enumerate(pts):
    tree.insert(q, i)
tree.balance()
qs = np.concatenate([(rs.rand(40, 3) * 4).astype("f4"), np.array(pts[:40], "f4")])
f.add("kd.points", "f", pts)
f.add("kd.queries", "f", qs)
f.add("kd.nearest", "i", [tree.find(q)[1] for q in qs])
n5 = [tree.find_n(q, 5) for q in qs]
f.add("kd.n5", "i", [[h[1] for h in hs] for hs in n5])
f.add("kd.n5_dist", "f", [[h[2] for h in hs] for hs in n5])
rng = [tree.find_range(q, 0.8) for q in qs]
f.add("kd.range_count", "i", [len(h) for h in rng])
f.add("kd.range", "i", [h[1] for hs in rng for h in hs])

# BVH: nearest point, rays and overlaps of two bumpy meshes.
def blob(sub, seed, offset):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    r = np.random.RandomState(seed)
    co = np.array([v.co[:] for v in bm.verts]) * (1 + 0.3 * r.rand(len(bm.verts), 1)) + offset
    co = co.astype("f4")
    tris = np.array([[v.index for v in t.verts] for t in bm.faces], "i4")
    bm.free()
    return co, tris

for name, sub in (("small", 2), ("large", 4)):
    ca, ta = blob(sub, 1, (0, 0, 0))
    cb, tb = blob(sub, 2, (0.9, 0.2, 0.1))
    va, vb = [list(map(float, c)) for c in ca], [list(map(float, c)) for c in cb]
    a = bvhtree.BVHTree.FromPolygons(va, ta.tolist(), all_triangles=True)
    b = bvhtree.BVHTree.FromPolygons(vb, tb.tolist(), all_triangles=True)
    if name == "small":
        f.add("bvh.verts_a", "f", ca); f.add("bvh.tris_a", "i", ta)
        f.add("bvh.verts_b", "f", cb); f.add("bvh.tris_b", "i", tb)
        q = (rs.rand(80, 3) * 4 - 2).astype("f4")
        f.add("bvh.queries", "f", q)
        near = [a.find_nearest(Vector(map(float, x))) for x in q]
        f.add("bvh.near_tri", "i", [h[2] for h in near])
        f.add("bvh.near_co", "f", [h[0][:] for h in near])
        # The same question to a mesh, which Embree answers: ties go to the lowest triangle.
        me = bpy.data.meshes.new("a")
        me.from_pydata(va, [], ta.tolist())
        mesh = bpy.data.objects.new("a", me)
        bpy.context.collection.objects.link(mesh)
        bpy.context.view_layer.update()
        near = [mesh.closest_point_on_mesh(Vector(map(float, x))) for x in q]
        f.add("bvh.mesh_tri", "i", [h[3] for h in near])
        f.add("bvh.mesh_co", "f", [h[1][:] for h in near])
        d = -q / np.linalg.norm(q, axis=1)[:, None]
        rays = [a.ray_cast(Vector(map(float, x)), Vector(map(float, y))) for x, y in zip(q, d)]
        f.add("bvh.dirs", "f", d)  # not unit length in f32: `ray_cast` normalizes them
        hits = [mesh.ray_cast(Vector(map(float, x)), Vector(map(float, y))) for x, y in zip(q, d)]
        f.add("bvh.cast_tri", "i", [h[3] for h in hits])
        f.add("bvh.cast_co", "f", [h[1][:] for h in hits])
        f.add("bvh.cast_no", "f", [h[2][:] for h in hits])
        f.add("bvh.ray_tri", "i", [-1 if h[2] is None else h[2] for h in rays])
        f.add("bvh.ray_dist", "f", [0 if h[3] is None else h[3] for h in rays])
        f.add("bvh.overlap", "i", a.overlap(b))

# Random numbers: which vertices "select random" picks, for a few seeds and shares.
bpy.ops.mesh.primitive_grid_add(x_subdivisions=11, y_subdivisions=9)
ob = bpy.context.object
f.add("rand.count", "i", [len(ob.data.vertices)])
for seed in (0, 1, 77, 1000):
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="VERT")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.mesh.select_random(ratio=0.35, seed=seed)
    bpy.ops.object.mode_set(mode="OBJECT")
    f.add(f"rand.{seed}", "i", [int(v.select) for v in ob.data.vertices])

f.save("tests/data/base.fix")
