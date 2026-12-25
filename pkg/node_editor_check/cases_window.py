# SPDX-License-Identifier: GPL-3.0-or-later
# Part of cases.py: the editors themselves, with mouse and keys sent to Blender's window and to ours.

does = lambda base, *events, **more: with_(base, events=list(events), **more)
# A tool of the node editor is the same in every mode of it, and the score wants that said.
tool = lambda base, *events: does(base, *events, props={"NODE_EDITOR": "ALL"})
across = [["drag", [[-420, 300], [-420, -300]]]]
window("tool.builtin.links_cut", [tool(ROW, *across), tool(SHADE, ["drag", [[-300, 300], [-290, -300]]]), tool(ROW, ["drag", [[-220, 300], [-220, 100]]], ["drag", [[-420, 300], [-420, -300]]])])
window("tool.builtin.links_mute", [tool(ROW, *across), tool(SHADE, ["drag", [[-300, 300], [-290, -300]]])])
window("tool.builtin.add_reroute", [tool(ROW, *across), tool(FRAMES, ["drag", [[-159, 35], [-121, 35]]])])
SHIFT, CTRL, ALT = ["shift"], ["ctrl"], ["alt"]
OVER = ["move", [100, -300]]
window("editor.GeometryNodeTree", [
    does(ROW, ["click", [-550, 190]], ["click", [-330, 190], SHIFT]), does(ROW, ["click", [-550, 190]], ["click", [400, -400]]), does(ROW, ["drag", [[-550, 190], [-500, 250]]]), does(ROW, ["drag", [[-330, 190], [-300, 300]]]),
    does(ROW, ["drag", [[-700, 260], [-250, -20]]]), does(ROW, ["drag", [[-700, 260], [-250, -20]], "LEFT", SHIFT]), does(ROW, ["drag", [OUT["Cube.big"], [-420, 0], IN["Set Position"]]]), does(ROW, ["drag", [[37, 26], [0, 200], [-20, 260]]]),
    # Blender starts no drag from a simulated right button, so the links cut with it are left to the tools and operators.
    does(ROW, ["drag", [[-462, 100], [-420, 100]]]),
    does(ROW, OVER, ["key", "A"], ["key", "M"]), does(ROW, OVER, ["key", "A"], ["key", "A", ALT]), does(ROW, OVER, ["key", "I", CTRL], ["key", "H"]), does(ROW, OVER, ["key", "X"]), does(picked(ROW, ["Set Position"]), OVER, ["key", "X", SHIFT]), does(picked(ROW, ["Set Position"]), OVER, ["key", "DEL", CTRL]),
    does(picked(ROW, ["Grid", "Cube.big"]), OVER, ["key", "J"]), does(picked(ROW, ["Set Position", "Grid"]), OVER, ["key", "H", CTRL]), does(ROW, OVER, ["key", "L"]), does(ROW, OVER, ["key", "L", SHIFT]), does(picked(ROW, ["Set Position"]), OVER, ["key", "C", CTRL], ["key", "V", CTRL]),
    does(NESTED, OVER, ["key", "TAB"]), does(NESTED, OVER, ["key", "TAB"], ["key", "TAB", CTRL]), does(NESTED, OVER, ["key", "G", ["ctrl", "alt"]]), does(picked(NESTED, ["Clamp", "Value"]), OVER, ["key", "G", CTRL]), does(picked(FRAMES, ["Free", "Outer"]), OVER, ["key", "P", CTRL]), does(picked(FRAMES, ["Math"]), OVER, ["key", "P", ALT]),
    does(FRAMES, ["drag", [[320, 40], [-240, -230]]]), does(picked(INPUTS, ["Group Input", "More In"]), OVER, ["key", "J", CTRL]), does(ROW, ["click", [-550, 190], ["shift", "ctrl"]]), does(picked(VIEW, ["See"]), OVER, ["key", "ONE", CTRL]),
])
window("editor.ShaderNodeTree", [
    does(SHADE, ["click", [-430, 90]], OVER, ["key", "X", CTRL]), does(SHADE, ["click", [-650, 190], ["shift", "ctrl"]]), does(SHADE, ["click", [-650, 190], ["shift", "ctrl"]], ["click", [-650, 190], ["shift", "ctrl"]]), does(SHADE, ["drag", [[-540, 170], [-400, 300], [-260, 82]]]),
    does(SHADE, ["drag", [[-430, 90], [-400, 200]]], ["drag", [[-430, -130], [-460, -200]]]), does(DEEP, ["click", [-430, 390]], OVER, ["key", "TAB"], ["key", "A"], ["key", "M"]), does({**SHADE, "tree": "world"}, ["click", [-430, 90]], OVER, ["key", "M"]), does(SHADE, OVER, ["key", "A"], ["key", "F", CTRL], ["key", "ESC"]),
])
