# SPDX-License-Identifier: GPL-3.0-or-later
"""Records meshes that the Mesh Deform modifier binds to a cage and moves with it."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
from common import dump, flat
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

random.seed(8)
from armature_rig import clear, evaluated, matrix, new_object, u, vec


def cage_of(kind):
    bm = bmesh.new()
    if kind == "cube":
        bmesh.ops.create_cube(bm, size=1.6)
    elif kind == "ball":
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1)
    elif kind == "prism":
        bmesh.ops.create_cone(bm, segments=6, radius1=0.9, radius2=0.7, depth=1.8, cap_ends=True)
    else:
        bmesh.ops.create_cube(bm, size=0.8)
        for n in (Vector((1, 0, 0)), Vector((0, 0, 1))):
            bm.faces.ensure_lookup_table()
            bm.normal_update()
            face = max(bm.faces, key=lambda f: f.normal.dot(n) + f.calc_center_median().dot(n))
            out = bmesh.ops.extrude_face_region(bm, geom=[face])
            bmesh.ops.delete(bm, geom=[face], context="FACES")
            bmesh.ops.translate(bm, vec=n * 0.9, verts=[v for v in out["geom"] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if kind != "bent":
        for v in bm.verts:
            v.co += Vector(vec(0.03))
    data = bpy.data.meshes.new("cage")
    bm.to_mesh(data)
    bm.free()
    return new_object("cage", data)


def crossings(tree, p):
    """How often a ray leaves or enters the cage: even for a point outside."""
    count, direction = 0, Vector((0.31, 0.52, 0.8)).normalized()
    while True:
        hit = tree.ray_cast(p, direction)
        if hit[0] is None:
            return count
        count, p = count + 1, hit[0] + direction * 1e-5


cases = []
for n in range(10):
    clear()
    cage = cage_of(["cube", "ball", "prism", "bent"][n % 4])
    mesh = bpy.data.meshes.new("points")
    mesh.from_pydata([vec(0.95) for _ in range(60)], [], [])
    ob = new_object("points", mesh)
    if n % 3 == 1:
        cage.matrix_world = matrix(1, 0.8, 1.2)
        ob.matrix_world = cage.matrix_world @ Matrix.Rotation(0.3, 4, "X")
    group = ob.vertex_groups.new(name="g")
    for i in range(60):
        group.add([i], random.choice([0.0, 1.0, u(0, 1)]), "REPLACE")
    mod = ob.modifiers.new("deform", "MESH_DEFORM")
    mod.object = cage
    mod.precision = 2 + n % 4
    mod.use_dynamic_bind = n % 2 == 1
    if n % 5 == 3:
        mod.vertex_group = "g"
        mod.invert_vertex_group = n == 8
    bpy.context.view_layer.update()
    case = {"kind": n % 4, "precision": mod.precision, "dynamic": mod.use_dynamic_bind, "invert": mod.invert_vertex_group,
            "mask": [v.groups[0].weight for v in mesh.vertices] if mod.vertex_group else [],
            "cage": [x for v in cage.data.vertices for x in v.co], "cage_world": flat(cage.matrix_world), "world": flat(ob.matrix_world),
            "face_offsets": [p.loop_start for p in cage.data.polygons] + [len(cage.data.loops)], "corner_verts": [l.vertex_index for l in cage.data.loops],
            "co": [x for v in mesh.vertices for x in v.co], "moves": []}
    cage.data.calc_loop_triangles()
    case["tris"] = [i for t in cage.data.loop_triangles for i in t.vertices]
    case["tri_faces"] = [t.polygon_index for t in cage.data.loop_triangles]
    bpy.context.view_layer.objects.active = ob
    tree = BVHTree.FromObject(cage, bpy.context.evaluated_depsgraph_get())
    to_cage = cage.matrix_world.inverted() @ ob.matrix_world
    case["outside"] = [crossings(tree, to_cage @ v.co) % 2 == 0 for v in mesh.vertices]
    print(n, bpy.ops.object.meshdeform_bind(modifier="deform"), mod.is_bound)
    for k in range(3):
        for v in cage.data.vertices:
            v.co += Vector(vec(0.3))
        if k == 2:
            cage.matrix_world = matrix(0.5, 0.8, 1.2) @ cage.matrix_world
        cage.data.update()
        got = evaluated(ob)
        case["moves"].append({"cage": [x for v in cage.data.vertices for x in v.co], "cage_world": flat(cage.matrix_world), "co": [x for v in got.data.vertices for x in v.co]})
    cases.append(case)
dump("heat_cage.json", cases)
