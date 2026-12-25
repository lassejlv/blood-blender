# SPDX-License-Identifier: GPL-3.0-or-later
# Part of cases.py: groups and their interfaces.

HIDDEN = with_(SHADE, nodes=[{**n, **({"hidden": ["Detail", "W"], "in": {"Scale": 7.5, "Roughness": 0.25}} if n["n"] == "Noise" else {})} for n in SHADE["nodes"]])
check("group_make", [
    with_(ROW), with_(picked(ROW, ["Set Position"])), with_(picked(ROW, ["Set Position", "Cube_small"])), with_(picked(ROW, ["Set Position", "Join-all", "Cube.big"])), with_(picked(ROW, ["Grid", "Join-all"])), with_(picked(ROW, ["Group Output"])),
    with_(SHADE), with_(picked(SHADE, ["Shader"])), with_(picked(SHADE, ["Noise", "Bright"])), with_(picked(SHADE, ["Noise", "Voronoi", "Bright", "Hue"])), with_(picked(HIDDEN, ["Noise"])), with_(picked(HIDDEN, ["Noise", "Voronoi"])), with_(picked(SHADE, ["Hue", "Shader"])),
    with_(picked(FRAMES, ["Math", "Clamp"])), with_(picked(FRAMES, ["Inner", "Math", "Clamp"])), with_(picked(FRAMES, ["Math", "Value"])), with_(picked(FRAMES, ["Free"])), with_(picked(FRAMES, ["Math"])), with_(picked(FRAMES, ["Inner"])),
    with_(picked(REROUTES, ["R1"])), with_(picked(REROUTES, ["R1", "R2"])), with_(picked(REROUTES, ["R2", "Math"])), with_(NESTED), with_(picked(NESTED, ["Group", "Clamp"])), with_(picked(NESTED, ["Value", "Group"])),
    with_(picked(ZONE, ["Start", "Move"])), with_(picked(ZONE, ["Start", "Move", "End"])),
    with_({**picked(SHADE, ["Bright", "Hue"]), "links": [l + [int(l[2] in ("Bright", "Shader"))] for l in SHADE["links"]]}),
])
FULL = dict(
    groups={"Tool": dict(
        interface=[["OUTPUT", "Geometry", "NodeSocketGeometry"], ["OUTPUT", "Height", "NodeSocketFloat"], ["INPUT", "Geometry", "NodeSocketGeometry"], ["INPUT", "Offset", "NodeSocketVector", None, {"default_value": [0.5, 0.25, 0.125]}], ["INPUT", "Factor", "NodeSocketFloat", None, {"default_value": 0.75}],
                   ["PANEL", "More"], ["INPUT", "Count", "NodeSocketInt", "More", {"default_value": 5}], ["INPUT", "Flag", "NodeSocketBool", "More", {"default_value": True}]],
        nodes=[{"t": "NodeGroupInput", "n": "Group Input", "at": [-400, 0]}, {"t": "GeometryNodeSetPosition", "n": "Set Position", "at": [-100, 40]}, {"t": "ShaderNodeMath", "n": "Math", "at": [-200, -200]}, {"t": "ShaderNodeMath", "n": "Math2", "at": [0, -220], "in": {"Value": 3.0}}, {"t": "NodeGroupOutput", "n": "Group Output", "at": [240, 0]}],
        links=[["Group Input", "Geometry", "Set Position", "Geometry"], ["Group Input", "Offset", "Set Position", "Offset"], ["Group Input", "Factor", "Math", "Value"], ["Group Input", "Count", "Math", "Value_001"], ["Group Input", "Flag", "Set Position", "Selection"],
               ["Set Position", "Geometry", "Group Output", "Geometry"], ["Math", "Value", "Group Output", "Height"]],
        active="Set Position")},
    interface=[["OUTPUT", "Geometry", "NodeSocketGeometry"]],
    nodes=[{"t": "GeometryNodeMeshGrid", "n": "Grid", "at": [-300, 100]}, {"group": "Tool", "n": "Group", "at": [0, 100], "s": 1, "in": {"Factor": 0.5}}, {"t": "GeometryNodeJoinGeometry", "n": "Join", "at": [200, 100]}, {"t": "GeometryNodeMeshCube", "n": "Cube", "at": [0, -200]}, {"t": "GeometryNodeMeshCube", "n": "Cube2", "at": [0, -400]}, {"t": "NodeGroupOutput", "n": "Out", "at": [420, 100]}],
    links=[["Grid", "Mesh", "Group", "Geometry"], ["Cube", "Mesh", "Join", "Geometry"], ["Group", "Geometry", "Join", "Geometry"], ["Cube2", "Mesh", "Join", "Geometry"], ["Join", "Geometry", "Out", "Geometry"], ["Group", "Height", "Cube", "Vertices X"]],
    active="Group",
)
LINKED = with_(FULL, nodes=FULL["nodes"] + [{"t": "ShaderNodeValue", "n": "Value", "at": [-300, -100]}, {"t": "ShaderNodeMath", "n": "Sum", "at": [-300, -300]}], links=FULL["links"] + [["Value", "Value", "Group", "Factor"], ["Sum", "Value", "Group", "Count"], ["Sum", "Value", "Group", "Flag"]])
check("group_ungroup", [with_(FULL), with_(LINKED), with_(NESTED), with_(picked(NESTED, ["Clamp"])), with_(FULL, nodes=[{**n, **({"p": "F"} if n["n"] == "Group" else {})} for n in FULL["nodes"]] + [{"t": "NodeFrame", "n": "F"}]), with_(picked(FULL, ["Group", "Join"], "Join"))])
check("group_insert", [with_(picked(FULL, ["Cube", "Group"])), with_(picked(FULL, ["Grid", "Group"])), with_(picked(FULL, ["Join", "Group"])), with_(picked(NESTED, ["Value", "Clamp", "Group"])), with_(picked(NESTED, ["Clamp", "Value"]))])
INSIDE = [["node.view_all", {}], ["node.group_edit", {}], ["node.view_all", {}]]
check("group_edit", [with_(FULL), with_(FULL, props={"exit": True}), with_(FULL, enter=["Group"], props={"exit": True}), with_(FULL, enter=["Group"]), with_(picked(FULL, ["Grid"]))])
check("group_separate", [with_(FULL, before=INSIDE + [["node.select_all", {"action": "SELECT"}]]), with_(NESTED, before=INSIDE + [["node.select_all", {"action": "SELECT"}]]), with_(FULL, before=INSIDE), with_(FULL)], {"abs": 1.0, "rel": 2e-3}, sweep=["type"])
check("tree_path_parent", [with_(FULL, enter=["Group"]), with_(NESTED, enter=["Group"], props={"parent_tree_index": 0})])
check("add_empty_group", [with_(ROW, cursor=[33, 44]), with_(SHADE), with_(NESTED, props={"settings": [{"name": "label", "value": "'Mine'"}]})])
check("default_group_width_set", [with_(FULL, enter=["Group"], nodes=[{**n, **({"w": 222} if n["n"] == "Group" else {})} for n in FULL["nodes"]])])

FACE = dict(nodes=[{"t": "NodeGroupInput", "n": "Group Input", "at": [-200, 0]}, {"t": "NodeGroupOutput", "n": "Group Output", "at": [200, 0]}, {"t": "ShaderNodeMath", "n": "Math"}],
            interface=[["OUTPUT", "Height", "NodeSocketFloat"], ["OUTPUT", "Low", "NodeSocketFloat"], ["INPUT", "One", "NodeSocketFloat", None, {"default_value": 0.5}], ["INPUT", "Flag", "NodeSocketBool"], ["PANEL", "More"], ["INPUT", "Two", "NodeSocketInt", "More"], ["INPUT", "Use", "NodeSocketBool", "More"], ["PANEL", "Deep", "More"], ["INPUT", "Three", "NodeSocketVector", "Deep"], ["PANEL", "Last"], ["OUTPUT", "In last", "NodeSocketFloat", "Last"]],
            links=[["Group Input", "One", "Math", "Value"], ["Math", "Value", "Group Output", "Height"], ["Group Input", "Use", "Math", "Value_001"]])
ITEMS = [with_(FACE, item=i) for i in ("Height", "Low", "One", "Flag", "More", "Use", "Deep", "Three", "Last", "In last")]
TOGGLED = [["node.interface_item_make_panel_toggle", {}]]
check("interface_item_new", ITEMS + [dict(tree="geometry")], EXACT, sweep=["item_type"])
check("interface_item_duplicate", ITEMS, EXACT)
check("interface_item_remove", ITEMS + [with_(FACE, item="Use", before=TOGGLED)], EXACT)
check("interface_item_make_panel_toggle", [with_(FACE, item="Use")], EXACT)
check("interface_item_unlink_panel_toggle", [with_(FACE, item="Use", before=TOGGLED)], EXACT)
check("interface_item_new_panel_toggle", [with_(FACE, item=i) for i in ("More", "Deep", "Last")], EXACT)
