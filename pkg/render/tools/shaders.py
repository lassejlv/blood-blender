# SPDX-License-Identifier: GPL-3.0-or-later
"""Live shader checks. Run under Blender to serialize the input graphs, without rendering answers."""
import itertools
import json
from pathlib import Path
import sys

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "pkg/trace/tools"), str(ROOT / "pkg/shade/tests/ref")]
import export as x
from dump_graph import dump


NODES = (
    "Background Emission Holdout BsdfDiffuse BsdfTranslucent BsdfTransparent BsdfAnisotropic "
    "BsdfGlass BsdfRefraction BsdfSheen BsdfToon BsdfMetallic MixShader AddShader "
    "BrightContrast HueSaturation Invert RGBToBW RGB Wavelength Normal Fresnel LayerWeight "
    "NewGeometry CameraData LightPath ObjectInfo TexCoord UVMap Mapping CombineColor SeparateColor "
    "Bump Wireframe LightFalloff VolumeAbsorption VolumeScatter VolumeCoefficients VolumePrincipled "
    "TexImage TexEnvironment AmbientOcclusion Bevel Raycast "
    "Tangent NormalMap Displacement VectorDisplacement VertexColor VectorTransform TexIES TexSky "
    "OutputWorld OutputLight OutputMaterial BsdfRayPortal"
).split()

IES = ROOT / "pkg/shade/tests/data/ies/c_single.ies"
COLORS = [[0.1, 0.8, 0.3, 1], [0.5, 0.9, 0.6, 1], [0.9, 0.25, 0.4, 1], [0.3, 0.2, 0.6, 1]]

TEXELS = [
    channel
    for y in range(3)
    for x in range(4)
    for channel in ((x + 1) / 4, (y + 1) / 4, ((x * 3 + y) % 5) / 4, 1.0)
]


def setup(kind):
    s = x.reset(20, 14, 16)
    s.world = x.world((0.14, 0.26, 0.5), 0.8)
    x.add_camera((0, 0, 3), (0, 0, 0), lens=35).rotation_euler = (0, 0, 0)
    if kind == "TexEnvironment":
        bpy.context.view_layer.update()
        return s.world
    volume = kind.startswith("Volume")
    probe = kind in {"AmbientOcclusion", "Bevel", "Raycast"}
    plane = x.add("cube" if volume or probe else "plane", x.diffuse((0.4, 0.25, 0.15)), size=1.75)
    if probe:
        x.add("cube", x.diffuse((0.0, 0.0, 0.0)), at=(-0.31, 0.24, 1.12), size=0.44)
    if kind == "BsdfRayPortal":
        x.add("cube", x.emission((0.31, 0.16, 0.44)), at=(3.0, 0.0, -0.7), size=0.72)
    if kind == "TexImage":
        for v in plane.data.vertices:
            v.co.z = 0.5 * v.co.x - 0.3 * v.co.y
        plane.data.update()
    if kind == "VertexColor":
        paint = plane.data.color_attributes.new(name="Swatch", type="FLOAT_COLOR", domain="POINT")
        for v, color in zip(paint.data, COLORS):
            v.color = color
    if volume:
        s.cycles.volume_biased = True
        s.cycles.volume_bounces = 2
    plane.pass_index = 7
    lamp = x.add_light("POINT", 65, at=(-1, 0.6, 1.7), shadow_soft_size=0.24)
    bpy.context.view_layer.update()
    if kind == "OutputLight":
        return lamp.data
    return s.world if kind in {"Background", "OutputWorld"} else plane.data.materials[0]


def configure(owner, kind, props, texels=None, socket=None):
    t = owner.node_tree
    t.nodes.clear()
    world = kind in {"Background", "TexEnvironment", "OutputWorld"}
    if kind.startswith("Output"):
        for i, target in enumerate(("ALL", props["target"])):
            output = t.nodes.new("ShaderNode" + kind)
            output.target = target
            output.is_active_output = True
            color = (0.24, 0.65, 0.38, 1) if i else (0.8, 0.16, 0.5, 1)
            n = x.node(t, "ShaderNodeBackground" if world else "ShaderNodeEmission", Color=color, Strength=0.72)
            t.links.new(n.outputs[0], output.inputs["Surface"])
        return dump(t)
    output = t.nodes.new("ShaderNodeOutputWorld" if world else "ShaderNodeOutputMaterial")
    n = t.nodes.new("ShaderNode" + kind)
    for key, value in props.items():
        setattr(n, key, value)
    color = (0.26, 0.56, 0.12, 1.0)
    if texels:
        n.image = bpy.data.images.new("Lattice", 4, 3, float_buffer=True)
        n.image.pixels[:] = texels
    if kind == "TexImage":
        n.projection_blend = 0.82
        coords = t.nodes.new("ShaderNodeTexCoord")
        mapping = t.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (1.6, 1.4, 1.0)
        mapping.inputs["Location"].default_value = (-0.31, -0.27, 0.36)
        mapping.inputs["Rotation"].default_value = (0.28, -0.18, 0.13)
        t.links.new(coords.outputs["UV"], mapping.inputs["Vector"])
        t.links.new(mapping.outputs[0], n.inputs[0])
    if kind == "AmbientOcclusion":
        n.inputs["Color"].default_value = color
        n.inputs["Distance"].default_value = 0.9
    if kind == "Bevel":
        n.inputs["Radius"].default_value = 0.4
    if kind == "BsdfRayPortal":
        pos = t.nodes.new("ShaderNodeCombineXYZ")
        pos.inputs["X"].default_value = 3.0
        direction = t.nodes.new("ShaderNodeCombineXYZ")
        direction.inputs["Z"].default_value = -1.0
        t.links.new(pos.outputs[0], n.inputs["Position"])
        t.links.new(direction.outputs[0], n.inputs["Direction"])
    if kind == "Raycast":
        d = t.nodes.new("ShaderNodeCombineXYZ")
        d.inputs["Z"].default_value = -1.0 if n.only_local else 1.0
        t.links.new(d.outputs[0], n.inputs["Direction"])
        n.inputs["Length"].default_value = 2.5
    if kind == "VertexColor":
        n.layer_name = "Swatch"
    if kind == "NormalMap":
        n.inputs["Color"].default_value = (0.32, 0.66, 0.93, 1.0)
        n.inputs["Strength"].default_value = 0.72
    if kind == "Displacement":
        n.inputs["Height"].default_value = 0.79
        n.inputs["Scale"].default_value = 0.42
    if kind == "VectorDisplacement":
        n.inputs["Vector"].default_value = (0.57, 0.72, 0.66, 1)
        n.inputs["Scale"].default_value = 0.63
    if kind == "VectorTransform":
        n.inputs["Vector"].default_value = (0.34, 0.52, 0.76)
    if kind == "TexIES":
        if n.mode == "INTERNAL":
            n.ies = bpy.data.texts.new("Photometry")
            n.ies.write(IES.read_text())
        else:
            n.filepath = str(IES)
        n.inputs["Strength"].default_value = 0.8
    if kind in {"TexSky", "TexIES"}:
        coords = t.nodes.new("ShaderNodeTexCoord")
        mapping = t.nodes.new("ShaderNodeMapping")
        mapping.inputs["Location"].default_value = (-0.4, -0.3, 0.62)
        t.links.new(coords.outputs["UV"], mapping.inputs["Vector"])
        t.links.new(mapping.outputs[0], n.inputs[0])
    if kind == "TexSky":
        n.sun_disc = False
        n.sun_elevation = 0.45
    if kind.startswith("Volume"):
        if kind == "VolumeCoefficients":
            n.inputs["Absorption Coefficients"].default_value = (0.1, 0.15, 0.2)
            n.inputs["Scatter Coefficients"].default_value = (0.21, 0.28, 0.34)
        else:
            n.inputs["Color"].default_value = color
            n.inputs["Density"].default_value = 0.44
        t.links.new(n.outputs[0], output.inputs["Volume"])
        return dump(t)
    if kind.startswith("Bsdf"):
        if "Color" in n.inputs:
            n.inputs["Color"].default_value = color
        if "Base Color" in n.inputs:
            n.inputs["Base Color"].default_value = color
        if "Roughness" in n.inputs:
            n.inputs["Roughness"].default_value = 0.34
        if "IOR" in n.inputs and n.inputs["IOR"].type == "VALUE":
            n.inputs["IOR"].default_value = 1.42
    if kind in {"Background", "Emission"}:
        n.inputs["Color"].default_value = color
        n.inputs["Strength"].default_value = 1.7
    if kind in {"MixShader", "AddShader"}:
        a = x.node(t, "ShaderNodeBsdfDiffuse", Color=color)
        b = x.node(t, "ShaderNodeBsdfTransparent", Color=(0.7, 0.9, 0.4, 1))
        t.links.new(a.outputs[0], n.inputs[-2])
        t.links.new(b.outputs[0], n.inputs[-1])
        if kind == "MixShader":
            n.inputs[0].default_value = 0.28
    result = n.outputs[0]
    if socket is not None:
        result = n.outputs[socket]
    if kind == "AmbientOcclusion" and n.inside:
        result = n.outputs["AO"]
    if result.type != "SHADER":
        if kind in {"BrightContrast", "HueSaturation", "Invert", "RGBToBW", "SeparateColor"}:
            n.inputs["Color"].default_value = color
        if kind == "BrightContrast":
            n.inputs["Bright"].default_value = 0.07
            n.inputs["Contrast"].default_value = 0.25
        if kind == "HueSaturation":
            n.inputs["Hue"].default_value = 0.17
            n.inputs["Saturation"].default_value = 0.62
        if kind == "RGB":
            n.outputs[0].default_value = color
        if kind == "Wavelength":
            n.inputs[0].default_value = 510.0
        if kind == "Bump":
            coords = t.nodes.new("ShaderNodeNewGeometry")
            t.links.new(coords.outputs["Position"], n.inputs["Height"])
            n.inputs["Distance"].default_value = 0.65
        if kind == "Wireframe":
            n.inputs["Size"].default_value = 0.12
        if kind == "LightFalloff":
            n.inputs["Strength"].default_value = 0.1
            result = n.outputs["Linear"]
        if kind == "Normal":
            n.inputs[0].default_value = (0.2, 0.6, 0.3)
            result = n.outputs[1]
        if kind == "NewGeometry":
            result = n.outputs["Position"]
        if kind == "LightPath":
            result = n.outputs["Is Camera Ray"]
        if kind == "ObjectInfo":
            result = n.outputs["Object Index"]
        if kind == "TexCoord":
            result = n.outputs["UV"]
        if kind == "Mapping":
            uv = t.nodes.new("ShaderNodeTexCoord")
            t.links.new(uv.outputs["UV"], n.inputs["Vector"])
            n.inputs["Scale"].default_value = (1.2, 1.7, 0.8)
            n.inputs["Rotation"].default_value = (0.1, 0.45, 0.3)
        if kind == "CombineColor":
            for i, v in enumerate(color[:3]):
                n.inputs[i].default_value = v
        e = t.nodes.new("ShaderNodeBackground" if world else "ShaderNodeEmission")
        if kind == "VectorTransform":
            e.inputs["Color"].default_value = (0.31, 0.16, 0.88, 1.0)
        t.links.new(result, e.inputs["Color"])
        result = e.outputs[0]
    t.links.new(result, output.inputs["Surface"])
    graph = dump(t)
    if texels:
        graph += f"option\t{n.name}\timage\t{n.image.name}\n"
    if kind == "TexIES":
        graph = graph.replace(str(IES), IES.name)
    return graph


def check(case, writer):
    import items
    kind = case["feature"].removeprefix("node.ShaderNode")
    owner = setup(kind)
    before, _ = x.render()
    graph = configure(owner, kind, case.get("props", {}), case.get("texels"), case.get("socket"))
    if graph != case["graph"]:
        raise ValueError("Blender graph changed; regenerate the inputs with tools/shaders.py")
    after, _ = x.render()
    return {"changed": not np.array_equal(before["Combined"], after["Combined"]), "out": {
        n: items.image(a.ravel().tolist(), a.shape[1], a.shape[0], a.shape[2], writer)
        for n, a in after.items()
    }}


if __name__ == "__main__":
    features = {f["key"]: f for f in map(json.loads, (ROOT / "tools/parity/list/data/features.jsonl").read_text().splitlines())}
    inputs = HERE.parent / "inputs"
    inputs.mkdir(exist_ok=True)
    cases = []
    scenes = set()
    for kind in NODES:
        key = "node.ShaderNode" + kind
        modes = features[key].get("modes", {})
        for values in itertools.product(*modes.values()):
            owner = setup(kind)
            scene = "medium" if kind.startswith("Volume") else "shader"
            if kind in {"TexImage", "TexEnvironment"}:
                scene = kind.lower()
            if kind in {"AmbientOcclusion", "Bevel", "Raycast"}:
                scene = "probes"
            if kind == "BsdfRayPortal":
                scene = "portal"
            if scene not in scenes:
                (inputs / f"{scene}.scene").write_text(x.scene_text())
                scenes.add(scene)
            props = dict(zip(modes, values))
            if kind == "Raycast":
                for socket in ("Is Hit", "Self Hit", "Hit Distance", "Hit Position", "Hit Normal"):
                    props = {"only_local": socket in {"Self Hit", "Hit Normal"}}
                    graph = configure(owner, kind, props, socket=socket)
                    cases.append(dict(feature=key, props=props, graph=graph, scene=f"./inputs/{scene}.scene", socket=socket))
                continue
            extra = {"texels": TEXELS} if kind in {"TexImage", "TexEnvironment"} else {}
            graph = configure(owner, kind, props, **extra)
            if kind in {"NormalMap", "Tangent", "VectorDisplacement", "VertexColor"}:
                extra["grid"] = True
            if kind == "VertexColor":
                extra["colors"] = COLORS
            if kind == "TexIES":
                extra["profile"] = IES.read_text()
            cases.append(dict(feature=key, props=props, graph=graph, scene=f"./inputs/{scene}.scene", **extra))
            if kind == "AmbientOcclusion":
                props = {"inside": True, "only_local": True, "samples": 7}
                graph = configure(owner, kind, props)
                cases.append(dict(feature=key, props=props, graph=graph, scene=f"./inputs/{scene}.scene"))
    (inputs / "shaders.jsonl").write_text("".join(json.dumps(c, separators=(",", ":")) + "\n" for c in cases))
