# SPDX-License-Identifier: GPL-3.0-or-later
import os

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scene.py"), encoding="utf-8").read())
FRESH = True
SETUP = on("""
from bpy_extras import object_utils as M
import sys
cam = add("Cam", D.cameras.new("Cam")); cam.location = (3, -4, 2); cam.rotation_euler = (1.1, 0, .6); C.view_layer.update()
class Op:
    align, location, rotation, scale = 'WORLD', Vector((1, 2, 3)), Euler((.1, .2, .3)), Vector((1, 2, 1))
    def report(self, kind, text): print(kind, text)
    class properties:
        @staticmethod
        def is_property_set(n): return False
def told(o): return o.name, o.type, o.data and o.data.name, near(o.matrix_world), o.select_get(), C.view_layer.objects.active == o, [c.name for c in o.users_collection]
""")
CASES = {
    "bpy": "M.bpy is bpy",
    "EnumProperty": "M.EnumProperty is bpy.props.EnumProperty",
    "FloatVectorProperty": "M.FloatVectorProperty is bpy.props.FloatVectorProperty",
    "annotations": "bool(M.annotations.compiler_flag)",
    "AddObjectHelper": """
sorted(M.AddObjectHelper.__annotations__), M.AddObjectHelper.poll(C)
""",
    "add_object_align_init": """
near(M.add_object_align_init(C, None))
near(M.add_object_align_init(C, Op()))
S.cursor.location = (4, 5, 6); near(M.add_object_align_init(C, None))
""",
    "object_data_add": """
told(M.object_data_add(C, grid()))
S.cursor.location = (4, 5, 6); told(M.object_data_add(C, grid("Q"), name="Other"))
told(M.object_data_add(C, None, name="Nothing"))
told(M.object_data_add(C, grid("W"), operator=Op()))
""",
    "object_add_grid_scale": """
M.object_add_grid_scale(C)
""",
    "object_add_grid_scale_apply_operator": """
M.object_add_grid_scale_apply_operator(Op(), C)
""",
    "object_report_if_active_shape_key_is_locked": """
o = add("G", grid()); said(M.object_report_if_active_shape_key_is_locked, o, Op())
o = add("G", grid()); o.shape_key_add(name="Basis"); k = o.shape_key_add(name="Up"); o.active_shape_key_index = 1; k.lock_shape = True; said(M.object_report_if_active_shape_key_is_locked, o, Op())
""",
    "world_to_camera_view": """
[M.world_to_camera_view(S, cam, Vector(p)) for p in ((0, 0, 0), (1, 2, 3), (-4, 5, .5), (3, -4, 2.5))]
cam.data.type = 'ORTHO'; cam.data.ortho_scale = 7; [M.world_to_camera_view(S, cam, Vector(p)) for p in ((0, 0, 0), (1, 2, 3))]
cam.data.shift_x = .2; cam.data.lens = 80; S.render.resolution_x = 500; [M.world_to_camera_view(S, cam, Vector(p)) for p in ((0, 0, 0), (1, 2, 3))]
""",
}
