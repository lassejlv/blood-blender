# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes the USD files of in/ with Blender: blender -b --factory-startup -P scenes.py"""
import os
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
GLTF = os.path.join(HERE, "../gltf/in")
for name, ending in (("tree.gltf", "usda"), ("shapes.gltf", "usdc"), ("skin.glb", "usda"), ("morph.gltf", "usda"), ("scenes.glb", "usda")):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(GLTF, name), disable_bone_shape=True)
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 0, 20
    bpy.ops.wm.usd_export(filepath=os.path.join(HERE, "in", name.split(".")[0] + "." + ending), export_animation=name in ("skin.glb", "morph.gltf"), export_custom_properties=True)


# Blender's exporter crashes on the materials of the glTF tests, so this file is written with the library.
from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade

stage = Usd.Stage.CreateNew(os.path.join(HERE, "in", "looks.usda"))
UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
UsdGeom.SetStageMetersPerUnit(stage, 1.0)
T = Sdf.ValueTypeNames
count = 0


def shader(path, kind, **inputs):
    s = UsdShade.Shader.Define(stage, path)
    s.CreateIdAttr(kind)
    for name, (type_, value) in inputs.items():
        i = s.CreateInput(name, type_)
        if isinstance(value, UsdShade.Output):
            i.ConnectToSource(value)
        else:
            i.Set(value)
    return s


def look(name, **inputs):
    """A square with a material of its own."""
    global count
    at = "/" + name
    m = UsdGeom.Mesh.Define(stage, at)
    m.CreatePointsAttr([(count * 2, 0, 0), (count * 2 + 1, 0, 0), (count * 2 + 1, 1, 0), (count * 2, 1, 0)])
    m.CreateFaceVertexCountsAttr([4])
    m.CreateFaceVertexIndicesAttr([0, 1, 2, 3])
    UsdGeom.PrimvarsAPI(m).CreatePrimvar("st", T.TexCoord2fArray, "vertex").Set([(0, 0), (1, 0), (1, 1), (0, 1)])
    count += 1
    mat = UsdShade.Material.Define(stage, "/Looks/" + name + "Look")
    surface = shader("/Looks/%sLook/Surface" % name, "UsdPreviewSurface", **{k: v for k, v in inputs.items() if v is not None})
    mat.CreateSurfaceOutput().ConnectToSource(surface.CreateOutput("surface", T.Token))
    UsdShade.MaterialBindingAPI.Apply(m.GetPrim()).Bind(mat)
    return mat, surface


def picture(name, file, out="rgb", **more):
    path = "/Looks/%sLook/" % name
    uv = shader(path + "UV", "UsdPrimvarReader_float2", varname=(T.String, "st")).CreateOutput("result", T.Float2)
    s = shader(path + file.split(".")[0].capitalize(), "UsdUVTexture", file=(T.Asset, "../../images/" + file), st=(T.Float2, uv), **more)
    return s.CreateOutput(out, T.Float3 if out == "rgb" else T.Float)


look("Plain", diffuseColor=(T.Color3f, (0.8, 0.2, 0.1)), metallic=(T.Float, 0.75), roughness=(T.Float, 0.25), clearcoat=(T.Float, 0.5), clearcoatRoughness=(T.Float, 0.125),
     specularColor=(T.Color3f, (0.5, 0.6, 0.7)), ior=(T.Float, 1.25), emissiveColor=(T.Color3f, (0.1, 0.2, 0.3)), normal=(T.Normal3f, (0, 0, 1)))
look("Clear", opacity=(T.Float, 0.25))
look("Cut", opacity=(T.Float, 0.75), opacityThreshold=(T.Float, 0.5))
mat, s = look("Coloured")
s.CreateInput("diffuseColor", T.Color3f).ConnectToSource(picture("Coloured", "color.png", wrapS=(T.Token, "clamp"), wrapT=(T.Token, "clamp")))
mat, s = look("Moved")
s.CreateInput("diffuseColor", T.Color3f).ConnectToSource(picture("Moved", "color.png", scale=(T.Float4, (0.5, 0.5, 0.5, 1)), bias=(T.Float4, (0.25, 0, 0, 0)), wrapS=(T.Token, "mirror")))
turn = shader("/Looks/MovedLook/Turn", "UsdTransform2d", rotation=(T.Float, 30.0), scale=(T.Float2, (2, 3)), translation=(T.Float2, (0.5, 0.25)))
turn.CreateInput("in", T.Float2).ConnectToSource(UsdShade.Shader.Get(stage, "/Looks/MovedLook/UV").GetOutput("result"))
UsdShade.Shader.Get(stage, "/Looks/MovedLook/Color").GetInput("st").ConnectToSource(turn.CreateOutput("result", T.Float2))
mat, s = look("Split")
for name, out in (("roughness", "g"), ("metallic", "b")):
    s.CreateInput(name, T.Float).ConnectToSource(picture("Split", "metal.png", out, sourceColorSpace=(T.Token, "raw"), wrapS=(T.Token, "black")))
mat, s = look("Bumpy")
s.CreateInput("normal", T.Normal3f).ConnectToSource(picture("Bumpy", "normal.png", scale=(T.Float4, (2, 2, 2, 1)), bias=(T.Float4, (-1, -1, -1, 0)), sourceColorSpace=(T.Token, "raw")))
mat, s = look("Bent")
s.CreateInput("normal", T.Normal3f).ConnectToSource(picture("Bent", "normal.png", scale=(T.Float4, (1, 1, 2, 1)), bias=(T.Float4, (0, 0, -1, 0))))
mat, s = look("Mask", opacityThreshold=(T.Float, 0.5))
s.CreateInput("opacity", T.Float).ConnectToSource(picture("Mask", "color.png", "a"))
mat, s = look("Grate", opacityThreshold=(T.Float, 0.5))
s.CreateInput("opacity", T.Float).ConnectToSource(picture("Grate", "rough.png", "r"))
mat, s = look("Glassy")
s.CreateInput("opacity", T.Float).ConnectToSource(picture("Glassy", "rough.png", "r"))
mat, s = look("High", displacement=(T.Float, 0.25))
mat.CreateDisplacementOutput().ConnectToSource(s.CreateOutput("displacement", T.Token))
mat, s = look("Painted")
reader = shader("/Looks/PaintedLook/Paint", "UsdPrimvarReader_float3", varname=(T.String, "displayColor"))
s.CreateInput("diffuseColor", T.Color3f).ConnectToSource(reader.CreateOutput("result", T.Float3))
mat, s = look("Shared")
mat.CreateInput("tint", T.Color3f).Set((0.1, 0.5, 0.9))
s.CreateInput("diffuseColor", T.Color3f).ConnectToSource(mat.GetInput("tint"))
UsdShade.Material.Define(stage, "/Looks/Unused")
stage.GetRootLayer().Save()

# What Blender's exporter does not write: Y up in centimetres, shapes, instances, purposes, moving points.
from pxr import UsdLux, UsdUtils

stage = Usd.Stage.CreateNew(os.path.join(HERE, "in", "kinds.usda"))
UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.y)
UsdGeom.SetStageMetersPerUnit(stage, 0.01)
stage.SetStartTimeCode(1)
stage.SetEndTimeCode(11)
top = UsdGeom.Xform.Define(stage, "/World")
top.AddTranslateOp().Set(Gf.Vec3d(10, 20, 30))
for i, kind in enumerate((UsdGeom.Cube, UsdGeom.Sphere, UsdGeom.Cylinder, UsdGeom.Cone, UsdGeom.Capsule)):
    s = kind.Define(stage, "/World/Shape%d" % i)
    s.AddTranslateOp().Set(Gf.Vec3d(i * 3, 0, 0))
wave = UsdGeom.Mesh.Define(stage, "/World/Wave")
wave.CreateFaceVertexCountsAttr([4, 4])
wave.CreateFaceVertexIndicesAttr([0, 1, 4, 3, 1, 2, 5, 4])
for t in (1, 6, 11):
    wave.CreatePointsAttr().Set([(x, (t - 1) * 0.1 * x, z) for z in (0, 1) for x in (0, 1, 2)], t)
box = UsdGeom.Mesh.Define(stage, "/World/Smooth")
box.CreatePointsAttr([(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)])
box.CreateFaceVertexCountsAttr([4] * 6)
box.CreateFaceVertexIndicesAttr([0, 1, 3, 2, 4, 6, 7, 5, 0, 4, 5, 1, 2, 3, 7, 6, 0, 2, 6, 4, 1, 5, 7, 3])
box.CreateSubdivisionSchemeAttr("catmullClark")
box.CreateCreaseIndicesAttr([0, 1])
box.CreateCreaseLengthsAttr([2])
box.CreateCreaseSharpnessesAttr([5])
box.CreateCornerIndicesAttr([7])
box.CreateCornerSharpnessesAttr([10])
UsdGeom.PrimvarsAPI(box).CreatePrimvar("displayColor", T.Color3fArray, "vertex").Set([(i / 7, 0, 1) for i in range(8)])
for name, faces in (("First", [0, 1]), ("Second", [4])):
    m = UsdShade.Material.Define(stage, "/World/Looks/" + name)
    sub = UsdGeom.Subset.CreateGeomSubset(box, name, "face", faces, "materialBind")
    UsdShade.MaterialBindingAPI.Apply(sub.GetPrim()).Bind(m)
line = UsdGeom.BasisCurves.Define(stage, "/World/Line")
line.CreateTypeAttr("cubic")
line.CreateBasisAttr("bezier")
line.CreateCurveVertexCountsAttr([4, 7])
line.CreatePointsAttr([(i, i % 3, 0) for i in range(11)])
line.CreateWidthsAttr([0.5])
line.SetWidthsInterpolation("constant")
dots = UsdGeom.Points.Define(stage, "/World/Dots")
dots.CreatePointsAttr([(0, 0, 0), (1, 1, 0), (2, 0, 1)])
dots.CreateWidthsAttr([0.1, 0.2, 0.4])
inst = UsdGeom.PointInstancer.Define(stage, "/World/Many")
UsdGeom.Cube.Define(stage, "/World/Many/Protos/Dice").CreateSizeAttr(0.5)
UsdGeom.Sphere.Define(stage, "/World/Many/Protos/Ball")
inst.CreatePrototypesRel().SetTargets(["/World/Many/Protos/Dice", "/World/Many/Protos/Ball"])
inst.CreateProtoIndicesAttr([0, 1, 0])
inst.CreatePositionsAttr([(0, 0, 0), (2, 0, 0), (4, 0, 0)])
inst.CreateScalesAttr([(1, 1, 1), (0.5, 0.5, 0.5), (2, 1, 1)])
for name, purpose in (("Guide", "guide"), ("Proxy", "proxy"), ("Final", "render")):
    UsdGeom.Cube.Define(stage, "/World/" + name).CreatePurposeAttr(purpose)
UsdGeom.Cube.Define(stage, "/World/Unseen").CreateVisibilityAttr("invisible")
stage.OverridePrim("/World/Ghost").SetTypeName("Cube")
part = UsdGeom.Xform.Define(stage, "/World/Part")
UsdGeom.Cube.Define(stage, "/World/Part/Core")
for i in range(2):
    copy = UsdGeom.Xform.Define(stage, "/World/Copy%d" % i)
    copy.AddTranslateOp().Set(Gf.Vec3d(0, 5 + i, 0))
    copy.GetPrim().GetReferences().AddInternalReference("/World/Part")
    copy.GetPrim().SetInstanceable(True)
sun = UsdLux.DistantLight.Define(stage, "/World/Sun")
sun.CreateIntensityAttr(3)
lamp = UsdLux.SphereLight.Define(stage, "/World/Lamp")
lamp.CreateRadiusAttr(0.25)
lamp.CreateColorAttr((1, 0.5, 0.25))
stage.GetRootLayer().Save()
