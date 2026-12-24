# SPDX-License-Identifier: GPL-3.0-or-later
"""~/blender/blender -b --factory-startup -P pkg/modifiers/fixtures/weights.py"""
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / "tools/parity/oracle"))
import items

mesh = items.make_mesh(str(root / "tools/parity/fixtures/cube.json"))
weight = mesh.attributes.new("bevel_weight_vert", "FLOAT", "POINT")
for v, w in zip(mesh.vertices, weight.data):
    w.value = 0.75 if v.co.z > 0 else 0.0
sharp = mesh.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
for e, flag in zip(mesh.edges, sharp.data):
    flag.value = all(mesh.vertices[i].co.z > 0 for i in e.vertices)
result = items.mesh(mesh, items.Writer(".", "weighted"))
result["attributes"]["sharp_edge"]["type"] = "BOOLEAN"
Path(__file__).with_name("weighted.json").write_text(json.dumps(result) + "\n")

mesh = items.make_mesh(str(root / "tools/parity/fixtures/cube.json"))
for name, factor in (("bevel_weight_edge", 0.5), ("roundover", 0.75)):
    weight = mesh.attributes.new(name, "FLOAT", "EDGE")
    for e, w in zip(mesh.edges, weight.data):
        w.value = factor if all(mesh.vertices[i].co.z > 0 for i in e.vertices) else 0
result = items.mesh(mesh, items.Writer(".", "edge_weight"))
Path(__file__).with_name("edge_weight.json").write_text(json.dumps(result) + "\n")
