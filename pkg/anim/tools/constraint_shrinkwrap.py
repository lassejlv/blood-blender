# SPDX-License-Identifier: GPL-3.0-or-later
"""Records Shrinkwrap on small meshes: closed and open, smooth, flat and with custom normals.

Near the open edges of a mesh, Target Normal Project in Blender 5.3.1 gives another result on each
run: `shrinkwrap_build_boundary_data` (shrinkwrap.cc) sums directions into an `Array` that it never
clears. The recorded numbers are those with cleared memory. To get them, run Blender with a library
in LD_PRELOAD whose malloc, memalign, aligned_alloc and posix_memalign fill what they return with
zeros."""
import os
import random
import sys

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import dump, flat
from constraint_common import *

random.seed(21)
bpy.ops.wm.read_factory_settings(use_empty=True)
layer = bpy.context.view_layer
KEYS = [1, 11, 21, 31, 41]

mother = link("mother")
owner = [link("owner", mode="YXZ"), link("owner0", mode="YXZ")]
kid = [link("kid", parent=mother), link("kid0")]
kid[1].parent, kid[1].matrix_parent_inverse = mother, kid[0].matrix_parent_inverse
hero = rig("hero", [{"name": "root"}, {"name": "leaf", "parent": "root", "inherit_scale": "ALIGNED"}], parent=mother, twins=2)
custom = link("custom", mode="ZXY")


def mesh_object(name, make, smooth):
    bm = bmesh.new()
    make(bm)
    for v in bm.verts:
        v.co += Vector(vec(-0.2, 0.2))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = smooth(p.index)
    return link(name, mesh)


meshes = [
    mesh_object("ball", lambda bm: bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.5), lambda i: True),
    mesh_object("sheet", lambda bm: bmesh.ops.create_grid(bm, x_segments=4, y_segments=3, size=2), lambda i: True),
    mesh_object("box", lambda bm: bmesh.ops.create_cube(bm, size=2.5), lambda i: False),
    mesh_object("mixed", lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=6, v_segments=4, radius=1.7), lambda i: i % 3 > 0),
    mesh_object("custom", lambda bm: bmesh.ops.create_grid(bm, x_segments=2, y_segments=2, size=2), lambda i: True),
]
m = meshes[4].data
m.normals_split_custom_set([Vector(vec(-1, 1)).normalized() for _ in m.loops])

for pair in (owner, kid, hero, [custom], [mother]):
    animate(pair, KEYS, 2.0)
for name in ("root", "leaf"):
    animate([ob.pose.bones[name] for ob in hero], KEYS, 1.0, (0.7, 1.4))
for i, ob in enumerate(meshes):
    animate([ob], KEYS, 0.7, flip=i == 2)


def describe(ob):
    m = ob.evaluated_get(layer.depsgraph).data
    m.calc_loop_triangles()
    rec = {
        "positions": [list(v.co) for v in m.vertices], "vert_normals": [list(v.vector) for v in m.vertex_normals],
        "corner_verts": [l.vertex_index for l in m.loops], "corner_edges": [l.edge_index for l in m.loops],
        "edges": [list(e.vertices) for e in m.edges], "corner_tris": [list(t.loops) for t in m.loop_triangles],
        "tri_faces": [t.polygon_index for t in m.loop_triangles], "face_normals": [list(v.vector) for v in m.polygon_normals],
        "sharp_faces": [], "corner_normals": [],
    }
    if "sharp_face" in m.attributes:
        rec["sharp_faces"] = [a.value for a in m.attributes["sharp_face"].data]
    if m.normals_domain == "CORNER":
        rec["corner_normals"] = [list(v.vector) for v in m.corner_normals]
    return rec


learn_defaults(custom)
KINDS = ["NEAREST_SURFACE", "PROJECT", "NEAREST_VERTEX", "TARGET_PROJECT"]
scenes, cases = [], []
for n, frame in enumerate([3, 14, 26, 37]):
    bpy.context.scene.frame_set(frame)
    scene = Scene()
    for i in range(120):
        name = ["", "", "root", "leaf"][i % 4]
        pair = owner if i % 8 < 4 else kid
        item = hero[0].pose.bones[name] if name else pair[0]
        ob = meshes[i % 5]
        con = item.constraints.new("SHRINKWRAP")
        con.target = ob
        shuffle(con, {"distance": (-0.4, 0.8), "project_limit": (0.5, 6)}, ("project_axis_space",))
        con.project_axis_space = random.choice(["WORLD", "CUSTOM", "LOCAL"] + (["POSE", "LOCAL_WITH_PARENT"] if name else []))
        con.shrinkwrap_type = KINDS[(i + n + i // 4) % 4]
        con.owner_space = random.choice(["WORLD", "WORLD", "LOCAL", "CUSTOM"])
        con.space_object = custom
        if i % 3 == 0:
            con.distance = 0
        if i % 4 < 3:
            con.project_limit = 0
        if i % 6 == 0:
            con.influence = 0.6
        if con.shrinkwrap_type == "PROJECT" and i % 5 < 3:
            con.use_project_opposite, con.cull_face = True, random.choice(["OFF", "OFF", "FRONT", "BACK"])
        twin = scene.target(hero[1], name) if name else scene.target(pair[1])
        case = {"scene": n, "mesh": i % 5, "stack": [settings(con)], "owner": twin, "targets": [[scene.target(ob)]], "space": scene.target(custom)}
        layer.update()
        assert con.is_valid
        case["got"] = flat(hero[0].evaluated_get(layer.depsgraph).pose.bones[name].matrix if name else pair[0].evaluated_get(layer.depsgraph).matrix_world)
        cases.append(case)
        item.constraints.remove(con)
    scenes.append(scene.dump())
dump("constraint_shrinkwrap.json", {"meshes": [describe(ob) for ob in meshes], "scenes": scenes, "cases": cases})
