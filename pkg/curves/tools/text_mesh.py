# SPDX-License-Identifier: GPL-3.0-or-later
"""End-to-end FONT meshes. Run Blender 5.3.1 with -t 8 --background --factory-startup."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from legacy_lib import Writer, bpy, curve, evaluated, spline, write_curve, write_mesh

w = Writer("text_mesh.txt")
for name, body, extrude, bevel in (
    ("plain", "Åg", 0.05, 0),
    ("counters", "BO", 0, 0),
    ("accent", "é", 0.12, 0),
    ("overlap", "OO", 0, 0),
    ("underline", "AV", 0.04, 0),
    ("bevel", "A", 0.08, 0.016),
    ("path", "Ao", 0, 0),
    ("hebrew", "אב", 0, 0),
):
    w.case(name)
    text = curve(name, "FONT", "2D", body=body, resolution_u=3, extrude=extrude,
                 bevel_depth=bevel, bevel_resolution=1)
    cu = text.data
    if name == "plain":
        cu.font = bpy.data.fonts.load(os.path.join(os.path.dirname(__file__), "../fixtures/fonts/plain.ttf"))
    if name == "overlap":
        cu.space_character = 0.12
    if name == "underline":
        for fmt in cu.body_format:
            fmt.use_underline = True
        cu.materials.append(bpy.data.materials.new("plain"))
        cu.materials.append(bpy.data.materials.new("accent"))
        cu.body_format[1].material_index = 1
    if name == "path":
        path = curve(use_path=True)
        spline(path.data, "BEZIER", [(0, 0, 0), (1, 0.4, 0), (2, -0.3, 0)], res=5)
        cu.follow_curve = path
        write_curve(w, path)
    w.i("text", [ord(x) for x in body])
    w.i("materials", [fmt.material_index for fmt in cu.body_format])
    w.i("underline", [fmt.use_underline for fmt in cu.body_format])
    w.f("settings", [cu.extrude, cu.bevel_depth, cu.space_character])
    obj = evaluated(text)
    write_mesh(w, obj.to_mesh())
    obj.to_mesh_clear()
w.close()
