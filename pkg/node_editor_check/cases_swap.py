# SPDX-License-Identifier: GPL-3.0-or-later
# Part of cases.py: other nodes in place of the selected ones.

def to(type, *settings, **more):
    return {"type": type, "settings": [{"name": k, "value": v} for k, v in settings], **more}


MATHS = dict(
    nodes=[
        {"t": "ShaderNodeValue", "n": "Value", "at": [-600, 100]},
        {"t": "ShaderNodeMath", "n": "Math", "at": [-400, 100], "set": {"operation": "MULTIPLY"}, "in": {"Value": 2.5, "Value_001": -0.5}, "label": "Half", "color": [0.3, 0.2, 0.1], "mute": True},
        {"t": "ShaderNodeVectorMath", "n": "Vector", "at": [-200, 100], "in": {"Vector": [1.0, 2.0, 6.0]}},
        {"t": "ShaderNodeMix", "n": "Mix", "at": [0, 100], "set": {"data_type": "RGBA", "blend_type": "ADD"}, "in": {"Factor_Float": 0.3, "A_Color": [0.2, 0.4, 0.6, 1.0]}},
        {"t": "GeometryNodeSwitch", "n": "Switch", "at": [200, 100], "set": {"input_type": "FLOAT"}, "in": {"Switch": True, "False": 3.0, "True": 4.0}},
        {"t": "GeometryNodeIndexSwitch", "n": "Index", "at": [200, -200], "set": {"data_type": "INT"}, "in": {"Index": 1}},
        {"t": "GeometryNodeMenuSwitch", "n": "Menu", "at": [400, -200], "set": {"data_type": "FLOAT"}},
        {"t": "NodeFrame", "n": "Frame"},
        {"t": "ShaderNodeClamp", "n": "Clamp", "at": [400, 100], "p": "Frame"},
    ],
    links=[["Value", "Value", "Math", "Value_001"], ["Math", "Value", "Vector", "Vector_001"], ["Vector", "Vector", "Mix", "B_Color"], ["Math", "Value", "Switch", "True"], ["Switch", "Output", "Clamp", "Value"], ["Value", "Value", "Clamp", "Min"]],
)
BUNDLES = dict(nodes=[{"t": "NodeCombineBundle", "n": "Combine", "at": [0, 0]}, {"t": "NodeSeparateBundle", "n": "Separate", "at": [200, 0]}], links=[["Combine", "Bundle", "Separate", "Bundle"]])
one = lambda base, name, *a, **k: with_(picked(base, [name]), props=to(*a, **k))
check("swap_node", [
    with_(picked(ROW, ["Grid", "Cube.big"]), props=to("GeometryNodeMeshCone")), one(ROW, "Set Position", "GeometryNodeTransform"), one(ROW, "Set Position", "GeometryNodeSetPosition", ("mute", "True")),
    one(ROW, "Join-all", "GeometryNodeRealizeInstances"), one(ROW, "Cube.big", "GeometryNodeMeshGrid"), one(ROW, "Group Output", "GeometryNodeMeshCube"),
    one(MATHS, "Math", "ShaderNodeVectorMath"), one(MATHS, "Math", "FunctionNodeIntegerMath"), one(MATHS, "Math", "FunctionNodeBooleanMath"), one(MATHS, "Vector", "ShaderNodeMath", ("operation", "'POWER'")), one(MATHS, "Math", "ShaderNodeClamp"), one(MATHS, "Value", "FunctionNodeInputColor"),
    one(MATHS, "Mix", "ShaderNodeMath"), one(MATHS, "Clamp", "ShaderNodeMapRange"), one(MATHS, "Clamp", "ShaderNodeClamp", ("inputs[\"Max\"].default_value", "7.0")),
    one(MATHS, "Switch", "GeometryNodeIndexSwitch"), one(MATHS, "Switch", "GeometryNodeMenuSwitch"), one(MATHS, "Index", "GeometryNodeSwitch"), one(MATHS, "Index", "GeometryNodeMenuSwitch"), one(MATHS, "Menu", "GeometryNodeIndexSwitch"), one(MATHS, "Menu", "GeometryNodeSwitch"), one(MATHS, "Switch", "ShaderNodeMath"),
    one(REROUTES, "R1", "ShaderNodeMath"), one(REROUTES, "R2", "ShaderNodeVectorMath"), with_(picked(REROUTES, ["R1", "R2"]), props=to("ShaderNodeClamp")),
    with_(picked(ZONE, ["Start"]), props=to("GeometryNodeTransform")), with_(picked(ZONE, ["Start", "End"]), props=to("GeometryNodeTransform")), with_(picked(ZONE, ["End", "Move"]), props=to("GeometryNodeTransform")),
    with_(NESTED, props=to("ShaderNodeMath")), with_(picked(NESTED, ["Clamp"]), props=to("GeometryNodeGroup")), one(BUNDLES, "Combine", "NodeSeparateBundle"),
    one(SHADE, "Noise", "ShaderNodeTexVoronoi"), one(SHADE, "Voronoi", "ShaderNodeTexNoise"), one(SHADE, "Shader", "ShaderNodeBsdfDiffuse"), with_(picked(SHADE, ["Bright", "Hue"]), props=to("ShaderNodeGamma")), one(SHADE, "Shader", "ShaderNodeEmission"),
    one(SHADE, "Noise", "ShaderNodeCameraData", visible_output="View Distance"), with_(picked(SHADE, ["Noise"]), props=to("ShaderNodeTexNoise", visible_output="Factor")),
])
check("swap_empty_group", [with_(picked(ROW, ["Set Position"])), with_(picked(ROW, ["Grid", "Cube.big"])), with_(NESTED), with_(picked(SHADE, ["Noise"]))])
check("swap_typed_bundle", [with_(picked(ROW, ["Set Position"])), with_(picked(BUNDLES, ["Combine"])), with_(picked(BUNDLES, ["Separate"])), with_(picked(BUNDLES, ["Separate", "Combine"]))])
KINDS = [("GeometryNodeSimulationInput", "GeometryNodeSimulationOutput"), ("GeometryNodeRepeatInput", "GeometryNodeRepeatOutput"), ("GeometryNodeForeachGeometryElementInput", "GeometryNodeForeachGeometryElementOutput"), ("NodeClosureInput", "NodeClosureOutput")]
zones = lambda base, *k, **more: [with_(base, props={"input_node_type": a, "output_node_type": b, **more}) for a, b in (KINDS[i] for i in k)]
check("swap_zone", zones(picked(ROW, ["Set Position"]), 0, 1, 2, 3) + zones(picked(ROW, ["Set Position"]), 1, add_default_geometry_link=True) + zones(picked(ROW, ["Grid"]), 1, add_default_geometry_link=True, offset=[60, 20])
      + zones(picked(ZONE, ["Start"]), 0, 1, 2, 3) + zones(picked(ZONE, ["Start", "End"]), 0, 2, 3) + zones(picked(ZONE, ["Move", "End"]), 0))
