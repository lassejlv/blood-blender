# SPDX-License-Identifier: GPL-3.0-or-later
# Part of cases.py: copy and paste, the items of the Bake node, and viewers.

COPY = ["node.clipboard_copy", {}]
check("clipboard_copy", [with_(ROW), with_(picked(ROW, [])), with_(picked(ZONE, ["Start"]))])
check("clipboard_paste", [
    with_(ROW, before=[COPY]), with_(picked(ROW, ["Set Position", "Join-all"]), before=[COPY]), with_(picked(ROW, ["Set Position", "Join-all"]), before=[COPY], props={"offset": [100, 50]}), with_(picked(FRAMES, ["Inner"]), before=[COPY]), with_(picked(FRAMES, ["Inner", "Math", "Clamp"]), before=[COPY], props={"offset": [-40, 0]}),
    with_(picked(ZONE, ["Start"]), before=[COPY]), with_(picked(SHADE, ["Bright", "Hue", "Noise"]), before=[COPY, ["node.delete", {}]]), with_(NESTED, before=[COPY]), with_(NESTED, before=[COPY, ["node.group_edit", {}]]), with_(picked(NESTED, ["Clamp", "Value"]), before=[COPY, ["node.select", {"at": [-150, -8]}], ["node.group_edit", {}]]),
    with_(picked(FACE, ["Group Input", "Math"]), before=[COPY]), with_(picked(ROW, ["Grid"]), before=[COPY, ["node.clipboard_paste", {}], ["node.clipboard_copy", {}]]),
])
bake = lambda active, *items: dict(nodes=[{"t": "GeometryNodeMeshGrid", "n": "Grid", "at": [-300, 0]}, {"t": "GeometryNodeBake", "n": "Bake", "at": [0, 0], "s": 1, "items": {"bake_items": [list(i) for i in items]}, "set": {"active_index": active}}], active="Bake")
BAKES = [bake(0), bake(0, ("GEOMETRY", "Geometry")), bake(1, ("GEOMETRY", "Geometry"), ("FLOAT", "Height"), ("VECTOR", "Way")), bake(2, ("GEOMETRY", "Geometry"), ("FLOAT", "Height"), ("VECTOR", "Way")), bake(0, ("RGBA", "Tint"), ("INT", "Count"))]
check("bake_node_item_add", BAKES + [with_(b, props={"init_from_active": False, "socket_type": t, "item_name": n}) for b in BAKES[1:3] for t, n in (("FLOAT", "Height"), ("BOOLEAN", ""), ("ROTATION", "Turn"))], EXACT)
check("bake_node_item_remove", BAKES, EXACT)
check("bake_node_item_move", [with_(b, props={"direction": d}) for b in BAKES for d in ("UP", "DOWN")], EXACT)

VIEW = with_(ROW, nodes=ROW["nodes"] + [
    {"t": "GeometryNodeViewer", "n": "See", "label": "Look", "at": [40, 260], "items": {"viewer_items": [["GEOMETRY", "Geometry"]]}}, {"t": "GeometryNodeViewer", "n": "See too", "label": "Look too", "at": [240, 260], "set": {"ui_shortcut": 3}, "items": {"viewer_items": [["GEOMETRY", "Geometry"], ["FLOAT", "Value"]]}},
    {"t": "ShaderNodeSeparateXYZ", "n": "Split", "at": [-380, -420]}], links=ROW["links"] + [["Set Position", "Geometry", "See", "Geometry"], ["Split", "X", "See too", "Value"]])
ON = lambda name: ["node.select", {"at": name}]
LINK, SHOW = ["node.link_viewer", {}], ["node.activate_viewer", {}]
check("activate_viewer", [with_(picked(VIEW, ["See"])), with_(picked(VIEW, ["See too"])), with_(picked(VIEW, ["Grid"])), with_(picked(VIEW, [])), with_(picked(VIEW, ["See"]), before=[SHOW])])
check("deactivate_viewer", [with_(picked(VIEW, ["See"])), with_(picked(VIEW, ["See"]), before=[SHOW]), with_(picked(VIEW, ["Grid"]))])
check("toggle_viewer", [with_(picked(VIEW, ["See"])), with_(picked(VIEW, ["See"]), before=[SHOW]), with_(picked(VIEW, ["See too"]), before=[SHOW, ON([80, 256]), ]), with_(picked(VIEW, ["Grid"]))])
# A viewer that is there keeps its place in these: how high it is to find another depends on the values Blender writes into it.
check("link_viewer", [with_(picked(ROW, [n])) for n in ("Grid", "Set Position", "Join-all", "Cube_small", "Group Output")]
      + [with_(picked(ROW, ["Grid"]), before=[LINK]), with_(picked(ROW, ["Grid"]), before=[LINK, LINK]), with_(picked(ROW, []))]
      + [with_(picked(VIEW, [n])) for n in ("Set Position", "Split", "Grid", "Join-all")] + [with_(picked(VIEW, ["Split"]), before=[LINK] * k) for k in (1, 2, 3)]
      + [with_(picked(REROUTES, [n], n)) for n in ("Value", "R1", "Math")] + [with_(picked(NESTED, ["Clamp"])), with_(NESTED, before=[LINK]), with_(NESTED, enter=["Group"])], {"abs": 1.0, "rel": 1e-3})
check("viewer_shortcut_set", [with_(picked(VIEW, [n]), props={"viewer_index": k}) for n, k in (("See", 1), ("See", 3), ("See too", 2), ("Set Position", 4), ("Grid", 5), ("Group Output", 1))] + [with_(picked(VIEW, []), props={"viewer_index": 1})], {"abs": 1.0, "rel": 1e-3})
check("viewer_shortcut_get", [with_(VIEW, props={"viewer_index": k}) for k in (1, 3)] + [with_(picked(VIEW, ["See too"]), before=[SHOW], props={"viewer_index": 3})])
CLICK = [with_(picked(VIEW, ["Grid"]), at=at, before=b, props=p) for at in ([80, 256], [280, 256], [500, -400]) for b in ([], [ON([280, 256])]) for p in ({}, {"deselect_all": True, "clear_viewer": True}, {"select_passthrough": True})]
check("select", CLICK, EXACT)
CHECKS[-1]["name"] = "select-viewer"
# Types the registry needs: "GeometryNodeBake" "ShaderNodeSeparateXYZ"
