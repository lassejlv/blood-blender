# SPDX-License-Identifier: GPL-3.0-or-later
# Part of cases.py: operators that follow the mouse. The places are those of the sockets.

drag = lambda base, a, b, **more: with_(base, drag=[a, [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], b], **more)
OUT = {"Grid": [-460, 166], "Grid uv": [-460, 144], "Cube.big": [-460, -154], "Set Position": [-240, 166], "Cube_small": [-240, -194], "Join-all": [-40, 26]}
IN = {"Set Position": [-380, 166], "Selection": [-380, 144], "Join-all": [-180, 23], "Out": [40, 26], "Extend": [40, 4]}
NEST = {"value": [-260, -34], "in": [-200, -78], "out": [-60, -34], "clamp": [0, -78], "min": [0, -100], "max": [0, -122], "result": [140, -34]}
check("link", [
    drag(ROW, OUT["Cube.big"], IN["Set Position"]), drag(ROW, OUT["Cube.big"], IN["Out"]), drag(ROW, OUT["Grid"], IN["Join-all"]), drag(ROW, OUT["Set Position"], IN["Join-all"]), *(drag(ROW, OUT["Grid"], [-180, y]) for y in (12, 20, 26, 34)), drag(ROW, OUT["Grid uv"], IN["Selection"]), drag(ROW, OUT["Grid uv"], IN["Extend"]),
    drag(ROW, IN["Selection"], OUT["Grid uv"]), drag(ROW, IN["Set Position"], IN["Out"]), drag(ROW, IN["Set Position"], [-420, 300]), drag(ROW, IN["Out"], IN["Set Position"]), drag(ROW, OUT["Set Position"], IN["Set Position"]), drag(ROW, OUT["Grid"], [-400, 400], props={"detach": True}, menu=1),
    drag(ROW, OUT["Set Position"], OUT["Cube.big"], props={"detach": True}), drag(ROW, OUT["Join-all"], OUT["Cube_small"], props={"detach": True}), drag(ROW, OUT["Cube.big"], IN["Set Position"], mods=["alt"]),
    drag(NESTED, NEST["value"], NEST["clamp"]), drag(NESTED, NEST["value"], NEST["min"]), drag(NESTED, NEST["clamp"], NEST["min"]), drag(NESTED, NEST["in"], NEST["max"]), drag(NESTED, NEST["value"], NEST["clamp"], mods=["alt"]), drag(NESTED, NEST["clamp"], NEST["in"], mods=["alt"]), drag(NESTED, NEST["value"], NEST["out"], props={"detach": True}),
    drag(NESTED, NEST["min"], NEST["value"]), drag(NESTED, NEST["out"], NEST["in"]), drag(REROUTES, [-360, 66], [-120, 60]), drag(REROUTES, [-120, 60], [-360, 66]), drag(REROUTES, [-280, 60], [-120, 60], props={"detach": True}),
    drag(with_(FACE, links=[]), [-60, -34], [0, -34]), drag(INPUTS, [-60, -144], [200, -34]),
], EXACT)
check("group_enter_exit", [with_(NESTED, mouse=[-130, -8]), with_(NESTED, mouse=[70, -8]), with_(NESTED, mouse=[-300, 200]), with_(NESTED, enter=["Group"], mouse=[-300, 200]), with_(NESTED, enter=["Group"], mouse=[70, -8])], EXACT)
check("resize", [
    drag(ROW, [-462, 100], [-400, 90]), drag(ROW, [-598, 100], [-650, 100]), drag(ROW, [-598, 100], [-300, 100]), drag(ROW, [-462, 100], [600, 100]), drag(picked(ROW, ["Grid", "Set Position", "Cube_small"]), [-242, 150], [-200, 150]), drag(picked(ROW, ["Grid"]), [-242, 150], [-200, 150]),
    drag(picked(BARE, ["Empty"]), [538, 60], [600, 60]), drag(picked(BARE, ["Empty"]), [400, 199], [400, 240]), drag(picked(BARE, ["Empty"]), [400, -99], [400, 0]), drag(picked(BARE, ["Empty"]), [242, -98], [200, -150]), drag(ROW, [-500, 100], [-400, 100]),
], {"abs": 1.0, "rel": 1e-3})
HERE = {"drag": [[0, -300]], "release": False}
check("find_node", [with_(ROW, type=t, calls={"name": n}, **HERE) for t, n in (("cube.big", "Cube.big"), ("join", "Join-all"), ("group o", "Group Output"))], {"abs": 1.0, "rel": 5e-3})
SHOWN = lambda base, x, y, **more: with_(base, mouse=[x, y], **more)
DEEP = with_(SHADE, groups={"Paint": dict(interface=[["OUTPUT", "Color", "NodeSocketColor"], ["INPUT", "Scale", "NodeSocketFloat"]], nodes=[
    {"t": "NodeGroupInput", "n": "Group Input", "at": [-400, 0]}, {"t": "ShaderNodeTexNoise", "n": "Noise", "at": [-200, 0]}, {"t": "ShaderNodeBrightContrast", "n": "Bright", "at": [0, 0]}, {"t": "NodeGroupOutput", "n": "Group Output", "at": [200, 0]}],
    links=[["Group Input", "Scale", "Noise", "Scale"], ["Noise", "Color", "Bright", "Color"], ["Bright", "Color", "Group Output", "Color"]])},
    nodes=SHADE["nodes"] + [{"group": "Paint", "n": "Group", "at": [-480, 400]}])
SHADER = {"props": {"run_in_geometry_nodes": False}}
check("connect_to_output", [
    SHOWN(SHADE, -650, 194, **SHADER), SHOWN(SHADE, -430, 94, **SHADER), SHOWN(SHADE, -200, 154, **SHADER), SHOWN(SHADE, 100, 154, **SHADER), SHOWN(SHADE, 400, 400, **SHADER), SHOWN(SHADE, -650, 194), with_(SHADE, mouse=[-650, 194], links=SHADE["links"][:-1] + [["Noise", "Factor", "Out", "Surface"]], **SHADER),
    SHOWN({**SHADE, "nodes": SHADE["nodes"][:-1], "links": SHADE["links"][:-1]}, -650, 194, **SHADER), SHOWN(DEEP, -430, 394, **SHADER), SHOWN(DEEP, -150, -6, enter=["Group"], **SHADER), SHOWN(DEEP, 50, -6, enter=["Group"], **SHADER), SHOWN({**SHADE, "tree": "world"}, -650, 194, **SHADER),
    SHOWN(ROW, -550, 194), SHOWN(ROW, -330, 194), SHOWN(ROW, 80, 54), SHOWN(FULL, 50, 94), SHOWN(FULL, 50, -206), SHOWN(FULL, -60, 34, enter=["Group"]), SHOWN(FULL, -150, -206, enter=["Group"]), SHOWN(ROW, -550, 194, **SHADER),
], {"abs": 1e-3, "rel": 1e-6})
