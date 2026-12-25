# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes table_structure.blood from Blender 5.3.1: which sockets of the nodes hold fields, grids and lists.
    blender -b --factory-startup -P pkg/node_editor/tools/structure.py
"""
from pathlib import Path

import bpy

CODE = {"SINGLE": "S", "FIELD": "F", "GRID": "G", "LIST": "L", "DYNAMIC": "D"}
NUMBERS = ("VALUE", "INT", "BOOLEAN", "VECTOR", "RGBA", "ROTATION", "MATRIX")
tree = bpy.data.node_groups.new("Tree", "GeometryNodeTree")
position = tree.nodes.new("GeometryNodeInputPosition")
split = tree.nodes.new("NodeSeparateBundle")
split.bundle_items.new("VECTOR", "v")
update = bpy.context.view_layer.update
kinds = lambda node: {s.identifier: CODE[s.inferred_structure_type] for s in node.outputs if s.enabled}
rows = []
for name in sorted(dir(bpy.types)):
    if not name.startswith(("GeometryNode", "FunctionNode", "ShaderNode", "NodeEnable")):
        continue
    try:
        node = tree.nodes.new(name)
    except RuntimeError:
        continue
    if not hasattr(node, "pair_with_output") and not name.endswith("Group"):
        update()
        free = kinds(node)
        numbers = [s for s in node.inputs if s.enabled and s.type in NUMBERS]
        for s in numbers:
            tree.links.new(position.outputs[0], s)
        update()
        fed = kinds(node)
        want = {}
        for s in numbers:
            tree.links.new(split.outputs[0], s)
            update()
            want[s.identifier] = CODE[split.outputs[0].inferred_structure_type]
        out = [f"{k}={free[k]}{fed[k]}" for k in free if free[k] + fed[k] != "SS"]
        into = [f"{k}={v}" for k, v in want.items() if v != "D"]
        if out or into:
            rows.append("\t".join((name, "|".join(out), "|".join(into))))
    tree.nodes.remove(node)
Path(__file__).resolve().parents[1].joinpath("table_structure.blood").write_text('''// SPDX-License-Identifier: GPL-3.0-or-later
// Written by tools/structure.py from Blender 5.3.1.

namespace node_editor

/// The structure of sockets, one node type on each line. An output has two letters: what it holds when nothing is
/// linked, and what it holds when all numbers it depends on are fields. One that is always a single value is left
/// out. An input has a letter when it takes no other structure.
const STRUCTURES: str = "%s"
''' % "\\n".join(rows).replace("\t", "\\t"))
print(len(rows), "node types")
