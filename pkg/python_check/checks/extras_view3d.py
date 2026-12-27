# SPDX-License-Identifier: GPL-3.0-or-later
import os

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scene.py"), encoding="utf-8").read())
FRESH = True
SETUP = on("""
from bpy_extras import view3d_utils as M
class R: width, height = 640, 360
class V:
    def __init__(self, kind, where=Matrix.Translation((.3, -.4, -7)) @ Matrix.Rotation(.9, 4, 'X') @ Matrix.Rotation(.5, 4, 'Z')):
        persp = kind == 'PERSP'; self.view_perspective = 'PERSP' if persp else 'ORTHO' if kind == 'ORTHO' else 'CAMERA'; self.is_perspective = kind != 'ORTHO'
        self.view_matrix = where; w = Matrix(((2.2, 0, 0, 0), (0, 3.9, 0, 0), (0, 0, -1.002, -.2), (0, 0, -1, 0))) if self.is_perspective else Matrix(((.2, 0, 0, 0), (0, .35, 0, 0), (0, 0, -.002, 0), (0, 0, 0, 1)))
        self.window_matrix = w; self.perspective_matrix = w @ where; self.view_location = Vector((1, 2, 3)); self.view_distance = 7.0; self.clip_end = 1000.0
r = R(); views = [V(k) for k in ('PERSP', 'ORTHO', 'CAMERA')]; at = [(0, 0), (320, 180), (600, 20.5), (-50, 400)]; points = [(0, 0, 0), (1, 2, 3), (-4, 0, 2), (30, -20, 9)]
""")
CASES = {
    "region_2d_to_vector_3d": """
[[M.region_2d_to_vector_3d(r, v, p) for p in at] for v in views]
""",
    "region_2d_to_origin_3d": """
[[M.region_2d_to_origin_3d(r, v, p) for p in at] for v in views]
[[M.region_2d_to_origin_3d(r, v, p, clamp=c) for p in at] for v in views for c in (5.0, 100.0)]
""",
    "region_2d_to_location_3d": """
[[M.region_2d_to_location_3d(r, v, p, q) for p in at for q in points] for v in views]
""",
    "location_3d_to_region_2d": """
[[M.location_3d_to_region_2d(r, v, q) for q in points] for v in views], M.location_3d_to_region_2d(r, views[0], (0, 0, 100), default="far")
""",
}
