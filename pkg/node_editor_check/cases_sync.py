# SPDX-License-Identifier: GPL-3.0-or-later
# Part of cases.py: bundles and closures that take their sockets from what they are linked to.

def bundle(kind, name, at, *slots, **more):
    return {"t": "Node%sBundle" % kind, "n": name, "at": at, "items": {"bundle_items": list(slots)}, **more}


def closure(name, at, ins=(), outs=(), **more):
    """The two ends of a closure zone."""
    return [{"t": "NodeClosureInput", "n": name + " In", "at": at}, {"t": "NodeClosureOutput", "n": name, "at": [at[0] + 300, at[1]], "items": {"input_items": list(ins), "output_items": list(outs)}, **more}]


def call(name, at, ins=(), outs=(), **more):
    return {"t": "NodeEvaluateClosure", "n": name, "at": at, "items": {"input_items": list(ins), "output_items": list(outs)}, **more}


sync = lambda nodes, links, pairs=(), **more: with_({"interface": [["OUTPUT", "Geometry", "NodeSocketGeometry"]], "nodes": nodes, "links": links, "pairs": list(pairs), "active": nodes[0]["n"]}, **more)
A, B, G = ["FLOAT", "a"], ["VECTOR", "b"], ["GEOMETRY", "g"]
ON = {"s": 1}
DEF = {"set": {"define_signature": True}}
JOINED = [["One", "Bundle", "Two", "Bundle"]]
VALUE = {"t": "ShaderNodeValue", "n": "Value", "at": [-500, 300]}
TO_SUM = lambda key: ["Two", key, "Sum", "Value"]
SUM = {"t": "ShaderNodeMath", "n": "Sum", "at": [400, 200]}
WIRE = [["One", "Closure", "Two", "Closure"]]
PAIR = [["One In", "One"]]
INSIDE = {"Pack": dict(interface=[["OUTPUT", "Packed", "NodeSocketBundle"]], nodes=[bundle("Combine", "Deep", [0, 0], A, G), {"t": "NodeGroupOutput", "n": "Group Output", "at": [300, 0]}], links=[["Deep", "Bundle", "Group Output", "Packed"]]),
          "Unpack": dict(interface=[["INPUT", "Packed", "NodeSocketBundle"]], nodes=[{"t": "NodeGroupInput", "n": "Group Input", "at": [-300, 0]}, bundle("Separate", "Deep", [0, 0], B, A)], links=[["Group Input", "Packed", "Deep", "Bundle"]])}
SYNC = [
    sync([bundle("Combine", "One", [0, 0], A, B, G), bundle("Separate", "Two", [300, 0], **ON)], JOINED),
    sync([bundle("Combine", "One", [0, 0], **ON), bundle("Separate", "Two", [300, 0], A, B)], JOINED),
    # What stays keeps its links.
    sync([bundle("Combine", "One", [0, 0], B, A, G), bundle("Separate", "Two", [200, 0], A, ["INT", "gone"], **ON), SUM], JOINED + [TO_SUM("a")]),
    sync([bundle("Combine", "One", [0, 0], A, B), bundle("Separate", "Two", [300, 0], A, B, **ON)], JOINED),
    sync([bundle("Combine", "One", [0, 0], A, **ON), bundle("Separate", "Two", [300, 0], A, B), bundle("Separate", "Three", [300, -200], G, A)], JOINED + [["One", "Bundle", "Three", "Bundle"]]),
    sync([bundle("Combine", "One", [0, 0], **ON), bundle("Separate", "Two", [300, 0], A), bundle("Separate", "Three", [300, -200], ["INT", "a"])], JOINED + [["One", "Bundle", "Three", "Bundle"]]),
    sync([bundle("Combine", "One", [0, 0], A), bundle("Separate", "Two", [300, 0], B, **ON)], []),
    sync([bundle("Combine", "One", [0, 0], A), {"t": "NodeReroute", "n": "Dot", "at": [200, 0]}, bundle("Separate", "Two", [300, 0], B, **ON)], [["One", "Bundle", "Dot", "Input"], ["Dot", "Output", "Two", "Bundle"]]),
    sync([bundle("Combine", "One", [0, 0], ["FLOAT", "a", "FIELD"], ["VECTOR", "b", "SINGLE"], **DEF), bundle("Separate", "Two", [300, 0], **ON)], JOINED),
    sync([bundle("Combine", "One", [0, 0], ["FLOAT", "a", "FIELD"], ["VECTOR", "b", "SINGLE"]), bundle("Separate", "Two", [300, 0], **ON)], JOINED),
    sync([bundle("Combine", "One", [0, 0], A, B, **DEF), bundle("Separate", "Two", [300, 0], **ON), VALUE], JOINED + [["Value", "Value", "One", "a"]]),
    sync([bundle("Combine", "One", [0, 0], A, B, G, **DEF), bundle("Separate", "Two", [300, 0], **ON), {"t": "GeometryNodeInputPosition", "n": "Where", "at": [-600, 0]}, {"t": "ShaderNodeVectorMath", "n": "Twice", "at": [-300, 0]}], JOINED + [["Where", "Position", "Twice", "Vector"], ["Twice", "Vector", "One", "b"], ["Where", "Position", "One", "a"]]),
    sync([bundle("Combine", "One", [0, 0], **ON), bundle("Separate", "Two", [300, 0], A, B, **DEF), {"t": "GeometryNodeSetPosition", "n": "Put", "at": [600, 0]}], JOINED + [["Two", "b", "Put", "Position"]]),
    sync([*closure("One", [0, 0], [A, B], [A, B], **DEF), call("Two", [600, 0], **ON), {"t": "GeometryNodeInputPosition", "n": "Where", "at": [100, 300]}], WIRE + [["One In", "a", "One", "a"], ["Where", "Position", "One", "b"]], PAIR),
    sync([bundle("Combine", "One", [0, 0], A), bundle("Combine", "More", [0, -200], B, A), {"t": "NodeJoinBundle", "n": "Join", "at": [200, 0]}, bundle("Separate", "Two", [400, 0], **ON)], [["One", "Bundle", "Join", "Bundle"], ["More", "Bundle", "Join", "Bundle"], ["Join", "Bundle", "Two", "Bundle"]]),
    # A bundle in a bundle.
    sync([bundle("Combine", "Core", [-300, 0], A, G), bundle("Combine", "One", [0, 0], ["BUNDLE", "core"]), bundle("Separate", "Two", [300, 0], ["BUNDLE", "core"]), bundle("Separate", "Last", [600, 0], **ON)], JOINED + [["Core", "Bundle", "One", "core"], ["Two", "core", "Last", "Bundle"]]),
    sync([bundle("Combine", "Core", [-300, 0], **ON), bundle("Combine", "One", [0, 0], ["BUNDLE", "core"]), bundle("Separate", "Two", [300, 0], ["BUNDLE", "core"]), bundle("Separate", "Last", [600, 0], A, G)], JOINED + [["Core", "Bundle", "One", "core"], ["Two", "core", "Last", "Bundle"]]),
    # Into a group and out of one.
    sync([{"group": "Pack", "n": "In", "at": [0, 0]}, bundle("Separate", "Two", [300, 0], **ON)], [["In", "Packed", "Two", "Bundle"]], groups=INSIDE),
    sync([bundle("Combine", "One", [0, 0], **ON), {"group": "Unpack", "n": "Out", "at": [300, 0]}], [["One", "Bundle", "Out", "Packed"]], groups=INSIDE),
    sync([bundle("Combine", "One", [0, 0], G, B), {"group": "Unpack", "n": "Out", "at": [300, 0]}], [["One", "Bundle", "Out", "Packed"]], groups=INSIDE, enter=["Out"], props={"node_name": "Deep"}),
    # Closures.
    sync([*closure("One", [0, 0], s=1), call("Two", [600, 0], [A, B], [A, G])], WIRE, PAIR),
    sync([*closure("One", [0, 0], [B, A], [G, A]), call("Two", [600, 0], **ON)], WIRE, PAIR),
    sync([*closure("One", [0, 0], [B], [B]), call("Two", [600, 0], [A], [A, B], **ON)], WIRE, PAIR),
    sync([*closure("One", [0, 0], [B], [], s=1), call("Two", [600, 0], [A, B], [A, B], **DEF)], WIRE, PAIR),
    sync([*closure("One", [0, 0], [["FLOAT", "a", "FIELD"]], [["FLOAT", "a", "FIELD"]], **DEF), call("Two", [600, 0], **ON)], WIRE, PAIR),
    sync([*closure("One", [0, 0], [["INT", "Index"]], [A, B]), {"t": "GeometryNodeClosureToList", "n": "Two", "at": [600, 0], "s": 1}], WIRE, PAIR),
    sync([*closure("One", [0, 0], s=1), {"t": "GeometryNodeClosureToList", "n": "Two", "at": [600, 0], "items": {"list_items": [A, B]}}], WIRE, PAIR),
    # A bundle that goes through a closure, and one that is made and used in it.
    sync([*closure("One", [0, 0], [["BUNDLE", "in"]], []), call("Two", [600, 0], [["BUNDLE", "in"]], []), bundle("Combine", "Made", [300, 300], A, B), bundle("Separate", "Used", [150, -200], **ON)], WIRE + [["Made", "Bundle", "Two", "in"], ["One In", "in", "Used", "Bundle"]], PAIR),
    sync([*closure("One", [0, 0], [], [["BUNDLE", "out"]]), call("Two", [600, 0], [], [["BUNDLE", "out"]]), bundle("Combine", "Made", [150, -200], A, B), bundle("Separate", "Used", [900, 0], **ON)], WIRE + [["Made", "Bundle", "One", "out"], ["Two", "out", "Used", "Bundle"]], PAIR),
    sync([bundle("Combine", "One", [0, 0], A), bundle("Separate", "Two", [300, 0]), bundle("Separate", "Three", [300, -200], **ON)], JOINED, props={"node_name": "Two"}),
    sync([bundle("Combine", "One", [0, 0], A), bundle("Separate", "Two", [300, 0], **ON), bundle("Separate", "Three", [300, -200], **ON)], JOINED + [["One", "Bundle", "Three", "Bundle"]]),
    {**sync([bundle("Combine", "One", [0, 0], A, ["SHADER", "s"]), bundle("Separate", "Two", [300, 0], **ON)], JOINED), "tree": "shader", "interface": []},
] + [sync([bundle("Combine", "One", [0, 0], ["STRING", "Type"], **ON, **{"in": {"Type": t}})], []) for t in (
    "Blender.Collider.Mesh", "Blender.CollisionContacts", "Blender.Damping", "Blender.Constraint.PinPosition", "Blender.Constraint.PinRotation", "Blender.Constraint.RodStretchShear", "Blender.Constraint.RodBendTwist",
    "Blender.Constraint.EdgeLength", "Blender.Constraint.CrossEdgeLength", "Blender.Force", "Blender.CustomEffector.Geometry", "Blender.CustomEffector.World", "Blender.XPBDSolverData", "Mine")]
check("sockets_sync", SYNC, EXACT)

# Node groups by name, and marked as assets.
SWAPPED = {**ROW, "groups": INSIDE | {"Wide": dict(interface=[["OUTPUT", "Geometry", "NodeSocketGeometry"], ["INPUT", "Geometry", "NodeSocketGeometry"], ["INPUT", "Offset", "NodeSocketVector"]], nodes=[], links=[])}, "assets": ["Wide", "Pack"]}
ASSET = lambda name: {"asset_library_type": "LOCAL", "relative_asset_identifier": "NodeTree/" + name}
check("add_group_asset", [with_(SWAPPED, mouse=[120, -200], confirm=True, props=ASSET(n)) for n in ("Wide", "Pack")], {"abs": 1.5, "rel": 1e-3})
check("swap_group_asset", [with_(picked(SWAPPED, p), invoke=[120, -200], props=ASSET("Wide")) for p in (["Set Position"], ["Grid", "Cube.big"], ["Join-all"])])
BY_NAME = [{"name": "node_tree", "value": 'bpy.data.node_groups["Wide"]'}]
for feature, more in (("add_node", {}), ("swap_node", {})):
    check(feature, [with_(picked(SWAPPED, ["Set Position"]), props={"type": "GeometryNodeGroup", "settings": BY_NAME})], {"abs": 1.0, "rel": 1e-3})
    CHECKS[-1]["name"] += "-group"

# The nodes of textures.
TEX = dict(
    tree="texture",
    nodes=[
        {"t": "TextureNodeCoordinates", "n": "Coordinates", "at": [-700, 100]},
        {"t": "TextureNodeRotate", "n": "Rotate", "at": [-500, 100]},
        {"t": "TextureNodeChecker", "n": "Checker", "at": [-300, 100], "s": 1},
        {"t": "TextureNodeMath", "n": "Math", "at": [-500, -120], "set": {"operation": "SINE"}},
        {"t": "TextureNodeMixRGB", "n": "Mix", "at": [-80, 100], "set": {"blend_type": "MULTIPLY"}},
        {"t": "TextureNodeOutput", "n": "Output", "at": [160, 100]},
    ],
    links=[["Coordinates", "Coordinates", "Rotate", "Color"], ["Checker", "Color", "Mix", "Color1"], ["Mix", "Color", "Output", "Color"]],
    active="Checker",
)
window("editor.TextureNodeTree", [
    does(TEX, ["click", [-430, 94]], ["click", [-230, 94], SHIFT]), does(TEX, ["drag", [[-230, 94], [-240, 200]]]), does(TEX, ["drag", [[-760, 160], [-420, -220]]]), does(TEX, OVER, ["key", "A"], ["key", "M"]), does(TEX, OVER, ["key", "X"]),
    does(picked(TEX, ["Mix"]), OVER, ["key", "X", SHIFT]), does(TEX, OVER, ["key", "G", CTRL]), does(TEX, OVER, ["key", "C", CTRL], ["key", "V", CTRL]), does(picked(TEX, ["Math", "Mix"]), OVER, ["key", "J"]), does(TEX, OVER, ["key", "L"]), does(TEX, OVER, ["key", "H"]),
    onto(LOOSE(TEX, {"t": "TextureNodeInvert", "n": "Flip", "at": [-300, -280]}), [-230, -290], [-130, 70]),
])
for feature, cases in (("add_node", [with_(TEX, props={"type": t}) for t in ("TextureNodeTexVoronoi", "TextureNodeCombineColor", "TextureNodeBricks", "TextureNodeCurveRGB", "TextureNodeValToRGB", "NodeGroupInput")]),
                       ("swap_node", [with_(TEX, props={"type": "TextureNodeBricks"}), with_(picked(TEX, ["Math"]), props={"type": "TextureNodeMixRGB"})])):
    check(feature, cases, {"abs": 1.0, "rel": 1e-3})
    CHECKS[-1]["name"] += "-texture"
