# SPDX-License-Identifier: GPL-3.0-or-later
# Part of cases.py: frames, reroutes, zones and nodes for other things.

BARE = {**FRAMES, "nodes": [*FRAMES["nodes"], {"t": "NodeFrame", "n": "Empty", "at": [240, 200], "w": 300, "h": 300}]}
check("join", [with_(ROW), with_(picked(ROW, ["Grid", "Set Position", "Cube.big"])), with_(picked(FRAMES, ["Math", "Clamp"])), with_(picked(FRAMES, ["Math", "Value"])), with_(picked(FRAMES, ["Inner", "Math", "Free"])), with_(picked(FRAMES, ["Outer", "Inner", "Math"])), with_(picked(ROW, []))])
check("parent_set", [with_(picked(FRAMES, ["Free", "Outer"])), with_(picked(FRAMES, ["Free", "Value", "Inner"])), with_(picked(FRAMES, ["Free", "Math"])), with_(picked(FRAMES, ["Inner"], "Outer"))])  # Outer into Inner, which it holds, hangs Blender.
check("detach", [with_(picked(FRAMES, ["Math"])), with_(picked(FRAMES, ["Inner", "Math"])), with_(picked(FRAMES, ["Value", "Clamp", "Free"])), with_(picked(FRAMES, ["Free"])), with_(picked(FRAMES, ["Outer", "Inner", "Math", "Clamp", "Value"]))])
check("attach", [with_(picked(BARE, ["Free"]), mouse=[300, 0]), with_(picked(FRAMES, ["Free"]), mouse=[-440, -200]), with_(picked(FRAMES, ["Free", "Value"]), mouse=[-200, 110]), with_(picked(FRAMES, ["Math"]), mouse=[-440, -200]), with_(picked(FRAMES, ["Free"]), mouse=[700, 300]), with_(picked(FRAMES, ["Outer"]), mouse=[-200, 110])])
INPUTS = with_(FACE, nodes=FACE["nodes"] + [
    {"t": "NodeGroupInput", "n": "More In", "at": [-200, -300], "hidden": ["Socket_2", "Socket_3"]}, {"t": "NodeGroupInput", "n": "Third", "at": [-400, -300]}, {"t": "ShaderNodeMath", "n": "Sum", "at": [100, -300]}, {"t": "GeometryNodeJoinGeometry", "n": "Many", "at": [100, -500]}],
    links=FACE["links"] + [["More In", "Two", "Sum", "Value"], ["Third", "One", "Sum", "Value_001"]])
check("join_nodes", [with_(picked(INPUTS, ["Group Input", "More In"])), with_(picked(INPUTS, ["More In", "Third", "Group Input"])), with_(picked(INPUTS, ["More In", "Third"], "Math")), with_(picked(INPUTS, ["Math", "Third"])), with_(picked(INPUTS, ["Third"])),
                     with_({**picked(INPUTS, ["Group Input", "More In", "Third"]), "nodes": [{**n, "s": 1, **({"hidden": ["Socket_2", "Socket_6"]} if n["t"] == "NodeGroupInput" else {})} for n in INPUTS["nodes"] if n["t"] == "NodeGroupInput"] + [n for n in INPUTS["nodes"] if n["t"] != "NodeGroupInput"], "links": []})])
check("add_reroute", [with_(ROW, path=[[-420, 300], [-420, -300]]), with_(ROW, path=[[-260, 100], [-170, 100], [-170, -100], [-260, -100]]), with_(SHADE, path=[[-300, 300], [-290, -300]]), with_(REROUTES, path=[[-60, 200], [-60, -50]]), with_(REROUTES, path=[[-200, 200], [-200, 0]]),
                      with_({**REROUTES, "links": [l + [1] for l in REROUTES["links"]]}, path=[[-60, 200], [-60, 75]]), with_(FRAMES, path=[[-200, 35], [-100, 35]]), with_(ROW, path=[[-420, 300], [-420, 280]])], {"abs": 1.0, "rel": 1e-3})
THINGS = {"objects": ["Lamp", "Tree"], "collections": ["Rocks"], "materials": ["Moss"], "images": ["Bark"]}
check("add_group", [with_(NESTED, props={"name": "Inner"}, cursor=[40, 50]), with_(NESTED, props={"name": "Inner", "show_datablock_in_node": False}), with_(NESTED, props={"name": "Inner"}, enter=["Group"]), with_(FULL, props={"name": "Tool"})])
check("add_object", [with_(ROW, make=THINGS, props={"name": "Lamp"}, cursor=[40, 50])])
check("add_collection", [with_(ROW, make=THINGS, props={"name": "Rocks"}, cursor=[40, 50])])
check("add_material", [with_(ROW, make=THINGS, props={"name": "Moss"}, cursor=[40, 50])])
check("add_image", [with_(b, props=p, cursor=[40, 50]) for b in (ROW, SHADE, {**SHADE, "tree": "world"}) for p in ({"directory": "PKG/geonodes_scene/files", "files": [{"name": "rgb.png"}]}, {"directory": "PKG/geonodes_scene/files/", "files": [{"name": "rgb.png"}, {"name": "none.png"}, {"name": "grey.png"}]})])
COLORS = [{"color": [0.2, 0.5, 0.7, 0.4]}, {"color": [0.2, 0.03, 0.7, 0.4], "gamma": True}, {"color": [0.2, 0.5, 0.7, 0.4], "has_alpha": True}]
check("add_color", [with_(b, props=p, cursor=[40, 50]) for b in (ROW, SHADE) for p in COLORS], {"abs": 1e-3, "rel": 1e-5})
check("add_import_node", [with_(ROW, props={"directory": "/tmp/things", "files": [{"name": n} for n in names]}, cursor=[40, 50]) for names in (["a.csv"], ["a.obj", "c.stl", "d.txt"], ["b.ply"], ["a.vdb", "b.png", "c.txt"], ["b.png"], [])])
check("add_group_input_node", [with_(FACE, item=i, cursor=[40, 50]) for i in ("One", "More", "Deep", "Two")] + [with_(FACE, item="More", props={"all_panel_contents": True}), with_(FACE, item="More", before=[["node.interface_item_new_panel_toggle", {}]]), with_(FACE, item="One", props={"only_selected_sockets": False}),
                               with_(FACE, item="More", before=[["node.interface_item_new_panel_toggle", {}]], props={"all_panel_contents": True})])
ZONES = [with_(ROW, cursor=[40, 50]), with_(ROW, props={"offset": [80, 30]}), with_(ROW, props={"settings": [{"name": "label", "value": "'Loop'"}]})]
for name in ("simulation", "repeat", "foreach_geometry_element", "closure"):
    check("add_%s_zone" % name, ZONES)
check("add_zone", [with_(ROW, cursor=[40, 50], props={"input_node_type": "GeometryNodeRepeatInput", "output_node_type": "GeometryNodeRepeatOutput", "add_default_geometry_link": l}) for l in (False, True)] + [with_(SHADE, props={"input_node_type": "NodeClosureInput", "output_node_type": "NodeClosureOutput"})])
check("add_typed_bundle", [with_(ROW, cursor=[40, 50]), with_(SHADE)])
# Types the registry needs: "GeometryNodeSimulationInput" "GeometryNodeSimulationOutput" "GeometryNodeForeachGeometryElementInput" "GeometryNodeForeachGeometryElementOutput" "NodeClosureInput" "NodeClosureOutput" "NodeCombineBundle"
# "GeometryNodeObjectInfo" "GeometryNodeCollectionInfo" "GeometryNodeInputMaterial" "GeometryNodeImageTexture" "ShaderNodeTexImage" "ShaderNodeTexEnvironment" "FunctionNodeInputColor" "ShaderNodeRGB"
# "GeometryNodeImportCSV" "GeometryNodeImportOBJ" "GeometryNodeImportPLY" "GeometryNodeImportSTL" "GeometryNodeImportVDB" "GeometryNodeImportText"
