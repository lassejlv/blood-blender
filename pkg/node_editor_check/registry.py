# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes registry.blood from pkg/wired: what the checks of the node editor need. The whole program takes too much memory to compile."""
import re
from pathlib import Path

HERE = Path(__file__).parent
used = set(re.findall(r'"((?:CompositorNode|TextureNode|GeometryNode|FunctionNode|ShaderNode|NodeClosure|NodeCombine|NodeSeparate|NodeEvaluate|NodeEnable)\w+)"', "".join(p.read_text() for p in HERE.glob("cases*.py"))))
lines = []
for line in (HERE.parent / "wired/wired.blood").read_text().splitlines():
    m = re.match(r"\s+r\.(?:types\.)?add\w*\((\w+)\.(\w+)\.\w+\(\)\)", line)
    if m and line not in lines and (m[1] in ("node_editor", "value_nodes") or m[2] == "ModifierAdd" or m[1] == "geonodes" and ".node_type" in line and re.match("Node|GeometryNodeGroup", m[2]) or m[2] == "CompositorNodeGroup" or (m[1], m[2]) == ("geonodes", "Nodes") or m[1].startswith(("geonodes", "compositor")) and m[2] in used):
        lines.append(line)
(HERE / "registry.blood").write_text("""// SPDX-License-Identifier: GPL-3.0-or-later
// Written by registry.py.

namespace node_editor_check

priv fn registry() -> ops.Registry {
    let r = ops.Registry.new()
%s
    r
}
""" % "\n".join(lines))
print(len(lines), "types and operators")
