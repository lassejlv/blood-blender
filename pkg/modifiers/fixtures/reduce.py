# SPDX-License-Identifier: GPL-3.0-or-later
"""~/blender/blender -b -P pkg/modifiers/fixtures/reduce.py"""
import json
import sys
from pathlib import Path

import bpy

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / "tools/parity/oracle"))
import drivers
import items

drivers.start()
grid = items.make_mesh(str(root / "tools/parity/fixtures/grid.json"))
obj = drivers.add_object("lattice", grid)
reduce = obj.modifiers.new("simplify", "DECIMATE")
reduce.decimate_type = "UNSUBDIV"
reduce.iterations = 2
wire = obj.modifiers.new("struts", "WIREFRAME")
wire.use_boundary = True
wire.use_crease = True
result = drivers.evaluated(obj).data
counts = [len(result.vertices), len(result.edges), len(result.polygons), len(result.loops),
          sum(a.value > 0 for a in result.attributes["crease_edge"].data)]
Path(__file__).with_name("reduce.json").write_text(json.dumps(counts) + "\n")
