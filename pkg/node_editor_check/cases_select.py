# SPDX-License-Identifier: GPL-3.0-or-later
# Part of cases.py: choosing nodes, and the view.

check("select_all", [with_(ROW), with_(picked(ROW, []), props={"action": "TOGGLE"}), with_(ROW, props={"action": "SELECT"}), with_(ROW, props={"action": "DESELECT"}), with_(SHADE, props={"action": "INVERT"})])
check("select", [
    with_(ROW, at=[-330, 150]), with_(ROW, at=[-330, 150], props={"extend": True}), with_(picked(ROW, ["Grid", "Set Position"], "Set Position"), at=[-330, 150], props={"toggle": True}),
    with_(ROW, at=[-330, 150], props={"toggle": True}), with_(ROW, at=[-560, 150], props={"deselect": True}), with_(ROW, at=[-20, 340], props={"deselect_all": True}), with_(ROW, at=[-20, 340]),
    with_(picked(ROW, ["Grid", "Set Position"]), at=[-560, 150], props={"select_passthrough": True}), with_(FRAMES, at=[-60, 40]), with_(FRAMES, at=[-425, -120]), with_(FRAMES, at=[-325, 20]),
    with_(ROW, at=[-459, 166], props={"socket_select": True}), with_(ROW, at=[-381, 0], props={"socket_select": True}),
])
check("select_box", [
    with_(ROW, box=[-420, -300, -150, 260]), with_(ROW, box=[-420, -300, -150, 260], props={"mode": "ADD"}), with_(picked(ROW, ["Grid", "Set Position", "Join-all"]), box=[-420, -300, -300, 260], props={"mode": "SUB"}),
    with_(ROW, box=[300, 300, 400, 400]), with_(FRAMES, box=[-310, -20, -140, 70]), with_(FRAMES, box=[-600, 40, -380, 60]),
])
check("select_circle", [
    with_(ROW, circle=[-300, 140, 60]), with_(ROW, circle=[-300, 140, 60], props={"mode": "ADD"}), with_(picked(ROW, ["Grid", "Set Position"]), circle=[-550, 140, 30], props={"mode": "SUB"}),
    with_(FRAMES, circle=[-200, 30, 40]), with_(FRAMES, circle=[-455, 0, 15]),
])
check("select_lasso", [
    with_(ROW, path=[[-460, 300], [-100, 300], [-100, -20], [-460, -20]]), with_(ROW, path=[[-460, 300], [-100, 300], [-100, -20], [-460, -20]], props={"mode": "ADD"}),
    with_(picked(ROW, ["Grid", "Set Position"]), path=[[-460, 300], [-100, 300], [-280, -20]], props={"mode": "SUB"}), with_(ROW, path=[[-200, 80], [-40, 80], [-120, -200]]),
    with_(FRAMES, path=[[-470, 60], [-430, 60], [-430, 20], [-470, 20]]),
])
check("select_linked_to", [with_(ROW), with_(picked(ROW, ["Set Position", "Cube.big"])), with_(SHADE), with_(picked(ROW, []))], EXACT)
check("select_linked_from", [with_(ROW), with_(picked(ROW, ["Join-all"])), with_(picked(SHADE, ["Shader"])), with_(picked(ROW, []))], EXACT)
NAMES = with_(ROW, nodes=[{**n, "n": m} for n, m in zip(ROW["nodes"], ("Cube.big", "Cube_small", "Grid-big", "x.big", "Cube", "big"))], links=[], active="Cube.big")
check("select_grouped", [with_(ROW), with_(picked(ROW, ["Cube.big"])), with_(picked(ROW, ["Set Position"])), with_(picked(ROW, ["Cube_small"]), props={"extend": True}), with_(NAMES), with_(NAMES, active="big"), with_(NAMES, active="Cube")], EXACT, sweep=["type"])
check("select_same_type_step", [with_(picked(ROW, ["Cube.big"])), with_(picked(ROW, ["Cube.big"]), props={"prev": True}), with_(picked(ROW, ["Cube_small"]), props={"prev": True}), with_(picked(ROW, ["Cube_small"])), with_(FRAMES, active="Math"), with_(ROW, active="Grid")], {"abs": 1.0, "rel": 2e-3})
check("view_all", [with_(ROW), with_(FRAMES), with_(SHADE)], {"abs": 1.0, "rel": 2e-3})
check("view_selected", [with_(ROW), with_(picked(ROW, ["Join-all", "Cube.big"])), with_(picked(ROW, []))], {"abs": 1.0, "rel": 2e-3})
