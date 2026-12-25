# SPDX-License-Identifier: GPL-3.0-or-later
import os

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bmesh_types.py"), encoding="utf-8").read().split("NAMES = ")[0])
FRESH = True
ALL = """
G = bmesh.geometry; [G.intersect_face_point(f, p) for p in ((1.5, 0.5, 0), (1.5, 0.5, 9), (0.5, 0.5, 0), (1, 0, 0), (2.01, 0.5, 0))]
bmesh.geometry.intersect_face_point(v, (0, 0, 0))
bmesh.geometry.intersect_face_point(f, (0, 0))
[round(q.calc_area(), 5) for q in b.faces], f.calc_area()
"""
