# SPDX-License-Identifier: GPL-3.0-or-later
# Part of cases.py: the compositor.

COMP = dict(
    tree="compositor",
    interface=[["OUTPUT", "Image", "NodeSocketColor"], ["INPUT", "Image", "NodeSocketColor"]],
    nodes=[
        {"t": "NodeGroupInput", "n": "Group Input", "at": [-500, 100]},
        {"t": "CompositorNodeBlur", "n": "Blur", "at": [-300, 100]},
        {"t": "CompositorNodeInvert", "n": "Invert", "at": [-100, 100], "s": 1},
        {"t": "CompositorNodeRGB", "n": "RGB", "at": [-500, -120]},
        {"t": "CompositorNodeViewer", "n": "Viewer", "at": [140, -100]},
        {"t": "NodeGroupOutput", "n": "Group Output", "at": [140, 100]},
    ],
    links=[["Group Input", "Image", "Blur", "Image"], ["Blur", "Image", "Invert", "Color"], ["Invert", "Color", "Group Output", "Image"], ["Group Input", "Image", "Viewer", "Image"]],
    active="Invert",
)
SMALL = with_(COMP, size=[64, 32])
check("preview_toggle", [with_(COMP), with_(picked(COMP, ["Blur", "RGB", "Group Output"])), with_({**COMP, "nodes": [{**n, "s": 1, "preview": n["n"] == "Blur"} for n in COMP["nodes"]]})], EXACT)
check("backimage_zoom", [with_(SMALL), with_(SMALL, props={"factor": 0.5}), with_(SMALL, props={"factor": 3.0}, before=[["node.backimage_zoom", {}]])])
check("backimage_fit", [with_(SMALL), with_(SMALL, before=[["node.backimage_zoom", {"factor": 3.0}]]), with_(COMP, size=[40, 90])], {"abs": 1e-3, "rel": 2e-3})
check("backimage_move", [with_(SMALL, drag=[[0, 0], [60, -40]]), with_(SMALL, drag=[[-200, 100], [-240, 180]], before=[["node.backimage_fit", {}]])], {"abs": 1.5, "rel": 1e-3})
check("viewer_border", [with_(SMALL, before=[["node.backimage_fit", {}]], props=b) for b in (dict(xmin=300, xmax=700, ymin=200, ymax=500), dict(xmin=0, xmax=1590, ymin=0, ymax=890), dict(xmin=1, xmax=3, ymin=1, ymax=3))], EXACT)
check("clear_viewer_border", [with_(SMALL, before=[["node.backimage_fit", {}], ["node.viewer_border", dict(xmin=300, xmax=700, ymin=200, ymax=500)]]), with_(SMALL)], EXACT)
window("editor.CompositorNodeTree", [
    does(COMP, ["click", [-430, 94]], ["click", [-230, 94], SHIFT]), does(COMP, ["drag", [[-230, 94], [-200, 200]]]), does(COMP, ["drag", [[-650, 160], [-120, -200]]]), does(COMP, OVER, ["key", "A"], ["key", "M"]), does(COMP, OVER, ["key", "X", SHIFT]),
    does(COMP, ["click", [-230, 94], ["shift", "ctrl"]]), does(COMP, ["click", [-430, -126], ["shift", "ctrl"]]), does(COMP, OVER, ["key", "C", CTRL], ["key", "V", CTRL]), does(COMP, OVER, ["key", "G", CTRL]), does(COMP, ["click", [-430, -126]], OVER, ["key", "DEL"]),
])
for feature, cases in (("link_viewer", [with_(COMP), with_(picked(COMP, ["RGB"])), with_({**COMP, "nodes": COMP["nodes"][:4] + COMP["nodes"][5:], "links": COMP["links"][:3]})]),
                       ("add_color", [with_(COMP, props=p, cursor=[40, 50]) for p in COLORS]), ("add_node", [with_(COMP, props={"type": "CompositorNodeAlphaOver"}), with_(COMP, props={"type": "CompositorNodeRLayers"}), with_(COMP, props={"type": "CompositorNodeViewer"})])):
    check(feature, cases, {"abs": 1.0, "rel": 1e-3})
    CHECKS[-1]["name"] += "-compositor"
check("new_node_tree", [with_(ROW, props={"type": t, "name": n}) for t in ("GeometryNodeTree", "ShaderNodeTree", "CompositorNodeTree") for n in ("NodeTree", "Mine")], EXACT)
check("add_mask", [with_(COMP, make={"masks": ["Matte"]}, props={"name": "Matte"}, cursor=[40, 50])])
STRIPS = dict(tree="compositor", nodes=[{"t": "CompositorNodeRGB", "n": "RGB", "at": [0, 0]}], links=[])
check("new_compositor_sequencer_node_group", [with_(STRIPS, strips=x) for x in ("COLOR", "MODIFIER", "EFFECT0", "EFFECT1", "EFFECT2", "NONE")] + [with_(STRIPS, strips="COLOR", props={"name": "Mine"})], EXACT)
check("duplicate_compositing_modifier_node_group", [with_(STRIPS, strips=x) for x in ("COLOR", "MODIFIER", "NONE")], EXACT)
check("gltf_settings_node_operator", [with_(SHADE), with_(SHADE, before=[["node.gltf_settings_node_operator", {}]]), with_(DEEP, enter=["Group"])], EXACT)

# A node dropped on a link goes into it, and the others make room.
onto = lambda base, a, b, **more: does(base, ["drag", [a, b, [b[0] + 1, b[1]], b]], ["wait", 0.6], **more)
LOOSE = lambda base, *nodes: {**base, "nodes": [{k: v for k, v in n.items() if k != "s"} for n in base["nodes"]] + list(nodes)}
MOVE = {"t": "GeometryNodeTransform", "n": "Move", "at": [-600, -420]}
MATH = {"t": "ShaderNodeMath", "n": "Math", "at": [-600, -420]}
SPREAD = {**ROW, "nodes": [{**n, "at": [n["at"][0] * 2, n["at"][1]]} for n in ROW["nodes"]]}
JOINT = {"t": "NodeReroute", "n": "Dot", "at": [-500, -420]}
FLIP = {"t": "CompositorNodeFlip", "n": "Flip", "at": [-300, -280]}
DROP = [
    onto(LOOSE(ROW, MOVE), [-530, -430], [-420, 130]), onto(LOOSE(ROW, MOVE), [-530, -430], [-420, 130], offset="LEFT"), onto(LOOSE(ROW, MOVE), [-530, -430], [-210, 80]), onto(LOOSE(ROW, MOVE), [-530, -430], [0, 30]),
    onto(LOOSE(SPREAD, MOVE), [-530, -430], [-900, 130]), onto(LOOSE(SPREAD, MOVE), [-530, -430], [-840, 130]), onto(LOOSE(SPREAD, MOVE), [-530, -430], [-840, 130], offset="LEFT"), onto(LOOSE(ROW, MATH), [-530, -430], [-420, 130]),
    onto(LOOSE(ROW, MOVE), [-530, -430], [200, -420]),
    onto(LOOSE(SHADE, MATH), [-530, -430], [-510, 60]), onto(LOOSE(SHADE, MATH), [-530, -430], [-240, 100]), onto(LOOSE(SHADE, {"t": "ShaderNodeEmission", "n": "Glow", "at": [-600, -420]}), [-530, -430], [-240, 100]),
    onto(LOOSE(SHADE, {"t": "ShaderNodeMix", "n": "Mix", "at": [-600, -420], "set": {"data_type": "RGBA"}}), [-530, -430], [-240, 100]),
    onto(LOOSE(COMP, FLIP), [-230, -290], [-160, 70]), onto(LOOSE(COMP, FLIP), [-230, -290], [60, 60], offset="LEFT"),
]
window("op.node.insert_offset", DROP)
