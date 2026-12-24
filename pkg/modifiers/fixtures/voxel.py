# SPDX-License-Identifier: GPL-3.0-or-later
"""~/blender/blender -b -P pkg/modifiers/fixtures/voxel.py"""
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / "tools/parity/oracle"))
import items

mesh = items.make_mesh(str(root / "tools/parity/fixtures/cube.json"))
field = mesh.attributes.new("slope", "FLOAT", "POINT")
for value, v in zip(field.data, mesh.vertices):
    value.value = 0.25*v.co.x + v.co.y
uv = mesh.attributes.new("map", "FLOAT2", "CORNER")
for value, loop in zip(uv.data, mesh.loops):
    value.vector = mesh.vertices[loop.vertex_index].co.xz
material = mesh.attributes.new("material_index", "INT", "FACE")
for i, value in enumerate(material.data):
    value.value = i % 2
result = items.mesh(mesh, items.Writer(".", "voxel"))
for name, spec in result["attributes"].items():
    spec["type"] = mesh.attributes[name].data_type
Path(__file__).with_name("voxel.json").write_text(json.dumps(result) + "\n")
