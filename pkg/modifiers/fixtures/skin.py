# SPDX-License-Identifier: GPL-3.0-or-later
"""~/blender/blender -b -P pkg/modifiers/fixtures/skin.py"""
import json
import sys
from pathlib import Path

import bpy

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / "tools/parity/oracle"))
import items

for name, points, edges, roots in [
    ("skin_path", [(0,0,0), (2,0,0), (2,0,1), (0,2,1)], [(0,1), (1,2)], [0,3]),
    ("skin_line", [(1,1,-1), (1,1,2)], [(0,1)], [0]),
    ("skin_point", [(0.5,0,0)], [], [0]),
]:
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, edges, [])
    for kind, key, values in [
        ("FLOAT2", "skin_modifier_radius", [(0.25,0.125) for _ in points]),
        ("BOOLEAN", "skin_modifier_root", [i in roots for i in range(len(points))]),
        ("BOOLEAN", "skin_modifier_loose", [i == 1 for i in range(len(points))]),
    ]:
        attr = mesh.attributes.new(key, kind, "POINT")
        for entry, value in zip(attr.data, values):
            if kind == "FLOAT2":
                entry.vector = value
            else:
                entry.value = value
    data = items.mesh(mesh, items.Writer(".", name))
    for key, value in data["attributes"].items():
        value["type"] = mesh.attributes[key].data_type
    Path(__file__).with_name(name + ".json").write_text(json.dumps(data) + "\n")
