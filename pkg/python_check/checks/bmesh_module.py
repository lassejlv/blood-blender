# SPDX-License-Identifier: GPL-3.0-or-later
import os

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bmesh_types.py"), encoding="utf-8").read().split("NAMES = ")[0])
FRESH = True
SETUP += """
o = bpy.data.objects.new("O", bpy.data.meshes.new("M")); c.to_mesh(o.data); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.objects.active = o; o.select_set(True)
edit = lambda: bpy.ops.object.mode_set(mode='EDIT')
leave = lambda: bpy.ops.object.mode_set(mode='OBJECT')
"""
CASES = {
    "new": "k = bmesh.new(); len(k.verts), k.is_valid, k.select_mode, bmesh.new(use_operators=False).is_wrapped",
    "from_edit_mesh": """
bmesh.from_edit_mesh(o.data)
bmesh.from_edit_mesh(3)
edit(); k = bmesh.from_edit_mesh(o.data); r = (len(k.verts), k.is_wrapped, bmesh.from_edit_mesh(o.data) is k); leave(); r
edit(); k = bmesh.from_edit_mesh(o.data); k.verts.ensure_lookup_table(); k.verts[0].co.z = 5; k.verts.new((7, 7, 7)); leave(); [tuple(x.co) for x in o.data.vertices]
""",
    "update_edit_mesh": """
bmesh.update_edit_mesh(o.data)
edit(); k = bmesh.from_edit_mesh(o.data); k.faces.ensure_lookup_table(); k.faces.remove(k.faces[0]); bmesh.update_edit_mesh(o.data); leave(); len(o.data.polygons)
edit(); bmesh.update_edit_mesh(o.data, loop_triangles=False, destructive=False); leave(); len(o.data.polygons)
""",
    "ops": "len([n for n in dir(bmesh.ops) if n[0] != '_']), type(bmesh.ops.bevel).__name__",
    "types": "sorted(n for n in dir(bmesh.types) if n[0] != '_')",
    "utils": "sorted(n for n in dir(bmesh.utils) if n[0] != '_')",
    "geometry": "sorted(n for n in dir(bmesh.geometry) if n[0] != '_')",
}
