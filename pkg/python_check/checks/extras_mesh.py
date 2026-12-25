# SPDX-License-Identifier: GPL-3.0-or-later
import os

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scene.py"), encoding="utf-8").read())
FRESH = True
SETUP = on("""
from bpy_extras import mesh_utils as M
import random
me = grid("M", 5, 4, 9); two = D.meshes.new("Two"); two.from_pydata([(x + 5 * k, y, 0) for k in (0, 1) for y in (0, 1) for x in (0, 1)], [(0, 3)], [(0, 1, 3), (4, 5, 7, 6)])
ring = [(math.cos(i * .9) * (1 + .5 * (i % 2)), math.sin(i * .9) * (1 + .5 * (i % 2)), .1 * i) for i in range(7)]
""")
CASES = {
    "edge_face_count": """
M.edge_face_count(me), M.edge_face_count(two)
""",
    "edge_face_count_dict": """
M.edge_face_count_dict(me), M.edge_face_count_dict(two)
""",
    "edge_loops_from_edges": """
M.edge_loops_from_edges(me), M.edge_loops_from_edges(two)
M.edge_loops_from_edges(me, [me.edges[i] for i in (0, 2, 5, 7, 9)])
M.edge_loops_from_edges(me, [e for e, n in zip(me.edges, M.edge_face_count(me)) if n == 1])
""",
    "mesh_linked_triangles": """
[[(t.index, tuple(t.vertices)) for t in i] for i in M.mesh_linked_triangles(two)], [[t.index for t in i] for i in M.mesh_linked_triangles(me)]
""",
    "mesh_linked_uv_islands": """
M.mesh_linked_uv_islands(me), M.mesh_linked_uv_islands(grid("Q", 3, 3))
M.mesh_linked_uv_islands(two)
""",
    "ngon_tessellate": """
M.ngon_tessellate(ring, list(range(7))), M.ngon_tessellate(ring, list(range(7)), fix_loops=False)
M.ngon_tessellate(me, [0, 1, 2, 8, 7, 6]), M.ngon_tessellate(ring, [0, 1, 2]), M.ngon_tessellate(ring, [])
said(M.ngon_tessellate, ring + [ring[0], ring[3]], [0, 1, 2, 7, 4, 5, 3, 8])
""",
    "triangle_random_points": """
me.calc_loop_triangles(); random.seed(4); M.triangle_random_points(2, me.loop_triangles)
random.seed(1); M.triangle_random_points(3, [two.loop_triangles[1]])
""",
}
