# SPDX-License-Identifier: GPL-3.0-or-later
import os

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scene.py"), encoding="utf-8").read())
FRESH = True
SETUP = on("""
from bpy_extras import node_utils as M
t = D.node_groups.new("G", "ShaderNodeTree"); a = t.nodes.new("ShaderNodeMix"); b = t.nodes.new("ShaderNodeBsdfPrincipled"); v = t.nodes.new("ShaderNodeVectorMath")
g = D.node_groups.new("N", "GeometryNodeTree"); u = D.node_groups.new("U", "ShaderNodeTree"); w = u.nodes.new("ShaderNodeMath")
def link(l): return l and (l.from_node.name, l.from_socket.identifier, l.to_node.name, l.to_socket.identifier, l.is_valid)
""")
CASES = {
    "find_base_socket_type": """
[(s.identifier, M.find_base_socket_type(s)) for s in a.inputs]
[(s.identifier, M.find_base_socket_type(s)) for s in b.inputs]
[M.find_base_socket_type(s) for n in ("GeometryNodeInputIndex", "GeometryNodeInputPosition", "FunctionNodeInputBool", "FunctionNodeInputRotation", "GeometryNodeObjectInfo", "GeometryNodeInputMaterial", "FunctionNodeInputString") for x in [g.nodes.new(n)] for s in [*x.inputs, *x.outputs]]
M.find_base_socket_type(3)
""",
    "connect_sockets": """
link(M.connect_sockets(b.inputs["Roughness"], a.outputs[0])), len(t.links)
link(M.connect_sockets(a.outputs[0], b.inputs["Roughness"])), len(t.links)
said(M.connect_sockets, a.outputs[0], w.inputs[0]), len(t.links), len(u.links)
link(M.connect_sockets(v.outputs[0], b.inputs["Base Color"])), link(M.connect_sockets(a.outputs[0], b.inputs["Base Color"])), len(t.links)
i = g.nodes.new("NodeGroupInput"); s = g.nodes.new("GeometryNodeSetPosition"); link(M.connect_sockets(i.outputs[-1], s.inputs["Offset"])), [(x.name, x.socket_type, x.in_out) for x in g.interface.items_tree]
""",
    "find_node_input": """
M.find_node_input(b, "Roughness").identifier, M.find_node_input(b, "nope"), M.find_node_input(a, "A").identifier
M.find_node_input(3, "x")
""",
}
