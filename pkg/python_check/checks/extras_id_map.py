# SPDX-License-Identifier: GPL-3.0-or-later
import os

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scene.py"), encoding="utf-8").read())
FRESH = True
SETUP = on("""
from bpy_extras import id_map_utils as M
m = D.materials.new("Red"); me = grid(); me.materials.append(m); o = add("A", me); p = add("B", me); q = add("Empty"); p.parent = q; x = p.modifiers.new("Array", "ARRAY"); x.offset_object = o
def names(ids): return sorted((type(i).__name__, i.name) for i in ids)
r = M.get_id_reference_map()
""")
CASES = {
    "bpy": "M.bpy is bpy",
    "get_id_reference_map": """
[names(r.get(i, ())) for i in (o, p, q, me, m)]
sorted((i.name, len(v)) for i, v in r.items() if isinstance(i, (bpy.types.Object, bpy.types.Mesh)))
""",
    "get_all_referenced_ids": """
names(M.get_all_referenced_ids(o, r)), names(M.get_all_referenced_ids(p, r))
names(M.get_all_referenced_ids(m, r)), names(M.get_all_referenced_ids(q, r))
""",
}
