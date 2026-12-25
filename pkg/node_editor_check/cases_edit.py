# SPDX-License-Identifier: GPL-3.0-or-later
# Part of cases.py: changing nodes and links.

REROUTES = dict(
    nodes=[
        {"t": "ShaderNodeValue", "n": "Value", "at": [-500, 100]},
        {"t": "NodeReroute", "n": "R1", "at": [-280, 60]},
        {"t": "NodeReroute", "n": "R2", "at": [-120, 60]},
        {"t": "ShaderNodeMath", "n": "Math", "at": [0, 160]},
        {"t": "ShaderNodeMath", "n": "Math2", "at": [0, -100]},
    ],
    links=[["Value", "Value", "R1", "Input"], ["R1", "Output", "R2", "Input"], ["R2", "Output", "Math", "Value"], ["R2", "Output", "Math2", "Value"]],
)
ZONE = dict(
    nodes=[
        {"t": "GeometryNodeRepeatInput", "n": "Start", "at": [-300, 100]},
        {"t": "GeometryNodeRepeatOutput", "n": "End", "at": [200, 100]},
        {"t": "GeometryNodeSetPosition", "n": "Move", "at": [-60, 100]},
    ],
    pairs=[["Start", "End"]],
    links=[["Start", "Geometry", "Move", "Geometry"], ["Move", "Geometry", "End", "Geometry"]],
)
NESTED = dict(
    groups={"Inner": dict(interface=[["OUTPUT", "Out", "NodeSocketFloat"], ["INPUT", "In", "NodeSocketFloat"]], nodes=[
        {"t": "NodeGroupInput", "n": "Group Input", "at": [-200, 0]}, {"t": "ShaderNodeMath", "n": "Double", "at": [0, 0], "set": {"operation": "MULTIPLY"}, "in": {"Value_001": 2.0}}, {"t": "NodeGroupOutput", "n": "Group Output", "at": [200, 0]}],
        links=[["Group Input", "In", "Double", "Value"], ["Double", "Value", "Group Output", "Out"]], active="Double")},
    nodes=[{"t": "ShaderNodeValue", "n": "Value", "at": [-400, 0]}, {"group": "Inner", "n": "Group", "at": [-200, 0], "s": 1}, {"t": "ShaderNodeClamp", "n": "Clamp", "at": [0, 0]}],
    links=[["Value", "Value", "Group", "In"], ["Group", "Out", "Clamp", "Value"]], active="Group",
)

check("delete", [with_(ROW), with_(picked(ROW, ["Join-all", "Cube.big"])), with_(picked(FRAMES, ["Inner"])), with_(picked(FRAMES, ["Outer", "Inner"])), with_(picked(ZONE, ["Start"])), with_(picked(SHADE, ["Hue", "Shader"]))])
check("delete_reconnect", [with_(picked(ROW, ["Set Position"])), with_(picked(ROW, ["Join-all"])), with_(SHADE), with_(picked(SHADE, ["Bright", "Hue"])), with_(picked(SHADE, ["Shader"])), with_(picked(REROUTES, ["R1", "R2"])), with_(picked(FRAMES, ["Clamp"]))])
check("links_detach", [with_(picked(ROW, ["Set Position"])), with_(SHADE), with_(picked(SHADE, ["Shader", "Noise"])), with_(picked(REROUTES, ["R2"]))])
check("duplicate", [
    with_(ROW), with_(picked(ROW, ["Set Position", "Join-all"])), with_(picked(ROW, ["Set Position", "Join-all"]), props={"keep_inputs": True}), with_(picked(FRAMES, ["Inner"])), with_(picked(FRAMES, ["Inner", "Math", "Clamp"])),
    with_(picked(FRAMES, ["Math", "Free"]), props={"keep_inputs": True}), with_(picked(ZONE, ["Start"])), with_(NESTED), with_(NESTED, props={"linked": False}), with_(SHADE),
])
check("mute_toggle", [with_(ROW), with_(picked(SHADE, ["Bright", "Out", "Noise"])), with_(picked(ROW, ["Group Output", "Grid"])), with_({**SHADE, "nodes": [{**n, "mute": n["n"] == "Bright", "s": 1} for n in SHADE["nodes"]]})], EXACT)
check("hide_toggle", [with_(ROW), with_(picked(SHADE, ["Bright", "Noise"])), with_({**SHADE, "nodes": [{**n, "hide": n["n"] == "Bright", "s": 1} for n in SHADE["nodes"]]}), with_({**SHADE, "nodes": [{**n, "hide": True, "s": 1} for n in SHADE["nodes"]]})], EXACT)
check("options_toggle", [with_(ROW), with_(picked(SHADE, ["Noise", "Bright", "Voronoi"])), with_({**SHADE, "nodes": [{**n, "options": n["n"] != "Noise", "s": 1} for n in SHADE["nodes"]]}), with_({**SHADE, "nodes": [{**n, "options": False, "s": 1} for n in SHADE["nodes"]]})], EXACT)
check("hide_socket_toggle", [with_(picked(ROW, ["Set Position", "Grid"])), with_(picked(SHADE, ["Shader", "Noise"])), with_({**SHADE, "nodes": [{**n, "s": 1, **({"hidden": ["W"]} if n["n"] == "Noise" else {})} for n in SHADE["nodes"]]})], EXACT)
check("collapse_hide_unused_toggle", [with_(picked(ROW, ["Set Position", "Grid"])), with_(picked(SHADE, ["Shader", "Noise"])), with_({**SHADE, "nodes": [{**n, "s": 1, **({"hidden": ["W"], "hide": True} if n["n"] == "Noise" else {})} for n in SHADE["nodes"]]})], EXACT)
check("node_copy_color", [with_(picked(ROW, ["Grid", "Cube.big", "Set Position"])), with_(picked(ROW, ["Set Position", "Cube.big", "Grid"])), with_(picked(ROW, ["Cube_small", "Set Position"]))], {"abs": 1e-6, "rel": 0})
check("links_cut", [with_(ROW, path=[[-420, 300], [-420, -300]]), with_(ROW, path=[[-220, 300], [-220, 0], [-200, -300]]), with_(SHADE, path=[[-300, 300], [-290, -300]]), with_(REROUTES, path=[[-200, 200], [-200, 0]]), with_(ROW, path=[[-420, 300], [-420, 280]])], EXACT)
check("links_mute", [with_(ROW, path=[[-220, 300], [-220, 0], [-200, -300]]), with_(REROUTES, path=[[-200, 200], [-200, 0]]), with_(REROUTES, path=[[-60, 200], [-60, 75]]), with_({**REROUTES, "links": [l + [1] for l in REROUTES["links"]]}, path=[[-60, 200], [-60, 75]]), with_(SHADE, path=[[-300, 300], [-290, -300]])], EXACT)
check("link_make", [
    with_({**ROW, "links": []}, **{"nodes": picked(ROW, ["Grid", "Set Position"])["nodes"]}), with_({**picked(ROW, ["Grid", "Set Position", "Join-all", "Group Output"]), "links": []}), with_({**picked(ROW, ["Cube.big", "Set Position"])}, props={"replace": True}), with_({**picked(ROW, ["Cube.big", "Set Position"])}),
    with_({**picked(SHADE, ["Noise", "Shader"]), "links": []}), with_({**picked(SHADE, ["Voronoi", "Hue", "Shader"]), "links": []}), with_({**picked(REROUTES, ["Value", "R1", "Math"]), "links": []}),
    with_({**picked(SHADE, ["Noise", "Shader"], "Noise"), "links": []}, before=[["node.select", {"at": [-260, 82], "socket_select": True, "extend": True}], ["node.select", {"at": [-260, 60], "socket_select": True, "extend": True}]]),
])
check("add_node", [
    with_(ROW, props={"type": "GeometryNodeRealizeInstances"}), with_(SHADE, props={"type": "ShaderNodeBsdfGlossy"}),
    with_(ROW, cursor=[120, -80], props={"type": "GeometryNodeMeshCone"}), with_(ROW, props={"type": "ShaderNodeMath", "settings": [{"name": "operation", "value": "'MULTIPLY'"}, {"name": "inputs[\"Value\"].default_value", "value": "1.0"}]}),
    with_(SHADE, props={"type": "ShaderNodeMix", "settings": [{"name": "data_type", "value": "'RGBA'"}, {"name": "blend_type", "value": "'SCREEN'"}]}), with_(SHADE, props={"type": "ShaderNodeCameraData", "visible_output": "View Distance"}),
    with_(ROW, props={"type": "ShaderNodeVectorMath", "settings": [{"name": "inputs[\"Vector\"].default_value", "value": "(1.0, 2.0, 3.0)"}]}), with_(SHADE, props={"type": "ShaderNodeOutputMaterial"}), with_(ROW, props={"type": "ShaderNodeTexVoronoi"}),
])
LINKS = with_({**SHADE, "links": SHADE["links"][:1] + SHADE["links"][2:3]})
check("new_geometry_nodes_modifier", [dict(none=1, objects=1), with_(ROW, objects=1)])
check("new_geometry_node_group_assign", [with_(ROW, objects=1)])
check("new_geometry_node_group_tool", [dict(none=1, sub="TOOL")])
