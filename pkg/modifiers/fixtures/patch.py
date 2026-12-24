# SPDX-License-Identifier: GPL-3.0-or-later
"""~/blender/blender -b -P pkg/modifiers/fixtures/patch.py"""
import json
import sys
from pathlib import Path

import bpy

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / "tools/parity/oracle"))
import items

mesh = bpy.data.meshes.new("bent grid")
points = [(x, y, (x*x - y*y + x*y)/16) for y in range(-2,3) for x in range(-2,3)]
faces = [(i, i+1, i+6, i+5) for i in range(20) if i%5 != 4]
mesh.from_pydata(points, [], faces, shade_flat=False)
Path(__file__).with_name("patch.json").write_text(json.dumps(items.mesh(mesh, items.Writer(".", "patch"))) + "\n")
