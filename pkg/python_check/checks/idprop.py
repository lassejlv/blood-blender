# SPDX-License-Identifier: GPL-3.0-or-later
SETUP = """
import bpy, idprop
c = bpy.data.objects.new("Thing", None); m = bpy.data.materials.new("Mat")
c["b"] = [1, 2]; c["g"] = {"x": 1, "y": [1.5, 2.5], "z": {"deep": "text"}}; c["f"] = 1.25; c["n"] = [{"a": 1}, {"b": 2}]; c["s"] = "text"; c["on"] = True; c["ons"] = [True, False]; c["m"] = m
g = c["g"]
"""
CASES = {
    "IDPropertyArray": """
c["b"], len(c["b"]), c["b"][0], c["b"][-1], c["b"][0:1], c["b"][:], c["b"].to_list(), c["b"].typecode, g["y"].typecode, c["ons"].typecode
list(c["b"]), [x for x in g["y"]], 2 in c["b"], c["ons"][1]
c["b"][0] = 7; c["b"][1] = -3; c["b"].to_list()
g["y"][0:2] = (3, 4); g["y"].to_list()
c["b"][5]
c["b"][5] = 1
c["b"][0] = "a"
c["b"][0:1] = [1, 2]
c["b"]["a"]
c["b"] == [1, 2], c["b"] == c["b"]
memoryview(c["b"]).format, memoryview(g["y"]).tolist(), memoryview(g["y"]).itemsize
c["e"] = []; c["e"], len(c["e"]), c["e"].typecode
c["mix"] = (1, 2.5); c["mix"].to_list()
c["bad"] = (1, "a")
c["bad"] = [None]
c["bad"] = [[1, 2], [3, 4]]
c["str"] = ["a", "b"]; c["str"]
type(c["b"]), c["b"].id_data
""",
    "IDPropertyGroup": """
g, g.name, len(g), g["x"], g["z"]["deep"], "x" in g, "q" in g
g.to_dict()
c["n"], [x.to_dict() for x in c["n"]]
g["new"] = 3; g["z"]["more"] = [1]; g.to_dict()
del g["x"]; g.to_dict()
g.pop("x"), g.pop("nope", 5), g.to_dict()
g.pop("nope")
g.get("x"), g.get("nope"), g.get("nope", 9)
g.update({"x": 5, "k": 6}); g.to_dict()
g.update(3)
g.clear(); len(g)
g["nope"]
g[1]
g[1] = 2
del g["nope"]
g["x"] = None; g.to_dict()
g["x"] = object()
c["d"] = {1: 2}
c["d"] = {"a" * 64: 2}
c["m"], c["f"], c["s"], c["on"]
c["raw"] = b"abc"; c["raw"]
c["big"] = 2 ** 40
c["x" * 64] = 1
list(c.keys()), len(c.values()), c.get("zz", 4), c.pop("f"), "f" in c
c["zz"]
del c["zz"]
c.pop("zz")
c.id_properties_ensure().name, list(c.id_properties_ensure())
c.id_properties_clear(); list(c.keys())
g == g, g == c["g"], type(g), g.id_data
sorted(n for n in dir(g) if n[0] != "_")
""",
    "IDPropertyGroupIterItems": "i = iter(g.items()); type(i).__name__, next(i), len(list(i))",
    "IDPropertyGroupIterKeys": "i = iter(g.keys()); type(i).__name__, next(i), list(i), type(iter(g)).__name__, list(g)",
    "IDPropertyGroupIterValues": "i = iter(g.values()); type(i).__name__, next(i), len(list(i))",
    "IDPropertyGroupViewItems": "v = g.items(); v, len(v), ('x', 1) in v, [k for k, _ in reversed(v)], type(v).__name__",
    "IDPropertyGroupViewKeys": """
v = g.keys(); v, len(v), "x" in v, "q" in v, list(v), list(reversed(v)), type(v).__name__
g.keys().isdisjoint(["x"]), g.keys().isdisjoint(["q"])
""",
    "IDPropertyGroupViewValues": "v = g.values(); v, len(v), 1 in v, list(v)[0], type(v).__name__",
    "IDPropertyUIManager": """
sorted(c.id_properties_ui("b").as_dict().items())
sorted(c.id_properties_ui("f").as_dict().items())
sorted(c.id_properties_ui("s").as_dict().items())
sorted(c.id_properties_ui("on").as_dict().items())
sorted(c.id_properties_ui("m").as_dict().items())
u = c.id_properties_ui("f"); u.update(min=0, max=5, soft_max=2, step=0.5, precision=2, description="d", default=1.5, subtype="ANGLE"); sorted(u.as_dict().items())
u = c.id_properties_ui("b"); u.update(min=3); sorted(u.as_dict().items())
u = c.id_properties_ui("b"); u.update(max=-3); sorted(u.as_dict().items())
u = c.id_properties_ui("b"); u.update(default=[4, 5]); sorted(u.as_dict().items())
u = c.id_properties_ui("b"); u.update(min=3, max=1); 0
u = c.id_properties_ui("f"); u.update(foo=1); 0
u = c.id_properties_ui("f"); u.update(subtype="X"); 0
u = c.id_properties_ui("f"); u.update(min="a"); 0
u = c.id_properties_ui("f"); u.update(min=1); u.clear(); sorted(u.as_dict().items())
c.id_properties_ui("nope")
u = c.id_properties_ui("f"); u.update(max=3); w = c.id_properties_ui("b"); w.update_from(u); 0
type(c.id_properties_ui("b")).__name__
""",
}
