# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes the layers that test the file formats alone, with the USD library inside Blender 5.3.1:

    ~/blender/blender --background --factory-startup --python pkg/formats/testdata/usd/layers.py

NAME.usdc is a crate file and NAME.usda what the library writes as text for it.
"""
import os
import subprocess
import sys

import bpy
from pxr import Gf, Sdf, Vt

# Files of an older version cannot hold everything.
OLD = "USD_WRITE_NEW_USDC_FILES_AS_VERSION" in os.environ
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "layers")
T = Sdf.ValueTypeNames


def attr(prim, name, kind, value=None, uniform=False, custom=False):
    a = Sdf.AttributeSpec(prim, name, kind, Sdf.VariabilityUniform if uniform else Sdf.VariabilityVarying, custom)
    if value is not None:
        a.default = value
    return a


def values(layer):
    """Every type, alone and as arrays, small and large, whole and not."""
    p = Sdf.PrimSpec(layer, "Values", Sdf.SpecifierDef, "Scope")
    layer.defaultPrim = "Values"
    single = {
        T.Bool: True, T.UChar: 200, T.Int: -70000, T.UInt: 4000000000, T.Int64: -5000000000, T.UInt64: 2 ** 63 + 5,
        T.Half: 0.1, T.Float: 0.1, T.Double: 0.1, T.String: "say \"hi\"", T.Token: "tok", T.Asset: "./a b.png",
        T.TimeCode: 12.5, T.Quatf: Gf.Quatf(1, 0.5, 0.25, -2), T.Quatd: Gf.Quatd(0.1, 1, 2, 3), T.Quath: Gf.Quath(1, 2, 3, 4),
        T.Float2: (0.5, 2), T.Double2: (0.1, 2), T.Half2: (0.5, 1), T.Int2: (300, -4), T.Float3: (1, 2, 3), T.Double3: (1, 2, -128),
        T.Half3: (0.5, 0.25, 0.125), T.Int3: (1, 2, 3), T.Float4: (1, 2, 3, 4.5), T.Double4: (1e20, 1e-7, 3, 4), T.Half4: (1, 2, 3, 4),
        T.Int4: (1, 2, 3, 40000), T.Matrix2d: Gf.Matrix2d(1, 2, 3, 4), T.Matrix3d: Gf.Matrix3d(2), T.Matrix4d: Gf.Matrix4d(1).SetTranslate((1, 2, 3.5)),
        T.Color3f: (0.1, 0.2, 0.3), T.TexCoord2f: (0.25, 0.75), T.Point3f: (1, 0, 0), T.Normal3f: (0, 0, 1), T.Frame4d: Gf.Matrix4d(1),
        T.Vector3d: (0.1, 0, 0), T.Color4f: (1, 1, 1, 0.5),
    }
    for kind, v in single.items():
        if OLD and kind == T.TimeCode:
            continue
        attr(p, "one:" + str(kind), kind, kind.type.pythonClass(v) if isinstance(v, tuple) else v)
    n = 40
    many = {
        T.BoolArray: [i % 3 == 0 for i in range(n)], T.UCharArray: list(range(n)), T.IntArray: [i * i * (-1) ** i * 1000 for i in range(n)],
        T.UIntArray: [4000000000 - i for i in range(n)], T.Int64Array: [i * 10 ** (i % 18) for i in range(n)],
        T.UInt64Array: [2 ** 63 + i * 7 for i in range(n)], T.HalfArray: [i * 0.1 for i in range(n)] + [1e-5, 6e-8, 12345, 65504, 1000.5], T.FloatArray: [i / 7 for i in range(n)],
        T.DoubleArray: [i / 7 for i in range(n)], T.StringArray: ["s%d" % (i % 5) for i in range(n)], T.TokenArray: ["t%d" % i for i in range(n)],
        T.AssetArray: ["a.png", "b@c.png", "d@@@e"], T.TimeCodeArray: [1, 2.5], T.QuatfArray: [Gf.Quatf(i, 0, 1, 2) for i in range(5)],
        T.Float2Array: [(i, i / 3) for i in range(n)], T.Point3fArray: [(i, i / 3, -i) for i in range(n)], T.Matrix4dArray: [Gf.Matrix4d(i) for i in range(3)],
        T.Int3Array: [(i, -i, 7) for i in range(3)], T.Half3Array: [(i, 0.5, 1) for i in range(3)],
    }
    for kind, v in many.items():
        if OLD and kind == T.TimeCodeArray:
            continue
        attr(p, "many:" + str(kind.scalarType), kind, kind.type.pythonClass(v) if hasattr(kind.type, "pythonClass") else v)
        attr(p, "none:" + str(kind.scalarType), kind, kind.type.pythonClass([]))
    attr(p, "whole:float", T.FloatArray, Vt.FloatArray([(i * 37) % 101 for i in range(500)]))
    attr(p, "whole:double", T.DoubleArray, Vt.DoubleArray([(i * 37) % 101 - 50 for i in range(500)]))
    attr(p, "table:float", T.FloatArray, Vt.FloatArray([((i * 7) % 5) / 10 for i in range(500)]))
    attr(p, "table:half", T.HalfArray, Vt.HalfArray([((i * 7) % 5) / 10 for i in range(500)]))
    attr(p, "table:double", T.DoubleArray, Vt.DoubleArray([((i * 7) % 5) / 10 for i in range(500)]))
    attr(p, "long:int", T.IntArray, Vt.IntArray([(i * 7919) % 1000 for i in range(3000)]))
    attr(p, "short:int", T.IntArray, Vt.IntArray([3, 1, 2]))
    attr(p, "odd:float", T.FloatArray, Vt.FloatArray([float("inf"), float("-inf"), float("nan"), -0.0, 1e-8, 1e20, 16777216.0, 123456789.0]))
    attr(p, "blocked", T.Float).default = Sdf.ValueBlock()
    attr(p, "bare", T.Color3fArray, uniform=True)
    attr(p, "mine", T.String, "two\nlines \\ and\ttab \u00e6\u00f8\u00e5 \x01", custom=True)


def structure(layer):
    """Prims, metadata, lists of every kind, samples, variants."""
    layer.comment = "A comment"
    layer.documentation = "What it is\nin two lines"
    layer.startTimeCode, layer.endTimeCode, layer.timeCodesPerSecond, layer.framesPerSecond = 1, 48.5, 24, 30
    layer.pseudoRoot.SetInfo("upAxis", "Z")
    layer.pseudoRoot.SetInfo("metersPerUnit", 0.5)
    layer.subLayerPaths[:] = ["./under.usda", "more@.usda"]
    layer.subLayerOffsets[1] = Sdf.LayerOffset(10, 2)
    layer.customLayerData = {"text": "x", "count": 3, "deep": {"on": True, "big list": Vt.IntArray([1, 2, 3]), "vec": Gf.Vec3d(1, 2, 3)}}
    a = Sdf.PrimSpec(layer, "A", Sdf.SpecifierDef, "Xform")
    a.kind = "component"
    a.comment = "about A"
    a.documentation = "doc of A"
    a.assetInfo = {"name": "thing", "path": Sdf.AssetPath("a.usd")}
    a.customData = {"half": 0.5, "names": Vt.TokenArray(["x", "y"]), "code": 4 if OLD else Sdf.TimeCode(4)}
    a.active, a.hidden, a.instanceable = True, True, False
    a.SetInfo("apiSchemas", Sdf.TokenListOp.Create(prependedItems=["SkelBindingAPI", "MaterialBindingAPI"]))
    a.referenceList.prependedItems.append(Sdf.Reference("ref.usda", "/R", Sdf.LayerOffset(5, 0.5)))
    a.referenceList.prependedItems.append(Sdf.Reference("", "/B"))
    a.referenceList.appendedItems.append(Sdf.Reference("with.usda", customData={"why": "because"}))
    a.payloadList.explicitItems.append(Sdf.Payload("pay.usda", "/P", Sdf.LayerOffset(0 if OLD else 1)))
    a.inheritPathList.prependedItems.append("/_class")
    a.specializesList.addedItems.append("/B")
    a.specializesList.addedItems.append("/_class")
    b = Sdf.PrimSpec(layer, "B", Sdf.SpecifierOver)
    b.nameChildrenOrder = ["two", "one"]
    b.propertyOrder = ["y", "x"]
    Sdf.PrimSpec(b, "one", Sdf.SpecifierDef)
    Sdf.PrimSpec(b, "two", Sdf.SpecifierDef, "Cube")
    b.payloadList.ClearEditsAndMakeExplicit()
    b.permission = Sdf.PermissionPrivate
    Sdf.PrimSpec(layer, "_class", Sdf.SpecifierClass, "Mesh")
    for name, text in (("a1", "x"), ("a10", "y"), ("a2", "z"), ("A3", "z"), ("_b", "q"), ("a02", "z2"), ("xformOp:rotate", ""), ("xform", "")):
        attr(b, name, T.String, text)
    x = attr(b, "x", T.Float, 1)
    x.SetInfo("customData", {"min": 0.0})
    x.SetInfo("interpolation", "vertex")
    x.SetInfo("elementSize", 2)
    x.displayGroup = "Group"
    x.colorSpace = "sRGB"
    x.allowedTokens = ["one", "two"]
    y = attr(b, "y", T.Double3)
    for t, v in ((1, (0, 0, 0)), (2.5, (1, 2, 3.25)), (10, Sdf.ValueBlock())):
        layer.SetTimeSample(y.path, t, v)
    z = attr(b, "z", T.FloatArray, Vt.FloatArray([1, 2]))
    for t in range(4):
        layer.SetTimeSample(z.path, t, Vt.FloatArray([i * 0.1 + t % 2 for i in range(20)]))
    w = attr(b, "w", T.Color3f)
    w.connectionPathList.explicitItems.append("/A.out")
    v = attr(b, "v", T.Token, uniform=True)
    v.connectionPathList.prependedItems.append("/A.one")
    v.connectionPathList.prependedItems.append("/A.two")
    v.connectionPathList.deletedItems.append("/A.three")
    attr(b, "u", T.Token).connectionPathList.ClearEditsAndMakeExplicit()
    r = Sdf.RelationshipSpec(b, "r", custom=False)
    r.targetPathList.explicitItems.append("/A")
    r = Sdf.RelationshipSpec(b, "r2", custom=True, variability=Sdf.VariabilityVarying)
    r.targetPathList.explicitItems.append("/A")
    r.targetPathList.explicitItems.append("/B/one")
    r = Sdf.RelationshipSpec(b, "r3")
    r.targetPathList.appendedItems.append("/A")
    r.SetInfo("bindMaterialAs", "strongerThanDescendants")
    r = Sdf.RelationshipSpec(b, "r4", custom=True)
    r.targetPathList.prependedItems.append("/A")
    Sdf.RelationshipSpec(b, "r5")
    Sdf.RelationshipSpec(b, "r6").targetPathList.ClearEditsAndMakeExplicit()
    for name in ("look", "size"):
        s = Sdf.VariantSetSpec(b, name)
        b.variantSetNameList.prependedItems.append(name)
        for variant in ("red", "1blue"):
            q = Sdf.VariantSpec(s, variant).primSpec
            attr(q, "colour", T.String, variant)
            Sdf.PrimSpec(q, "Child", Sdf.SpecifierDef, "Sphere")
            q.SetInfo("customData", {"n": 1})
    b.variantSelections["look"] = "red"
    b.variantSelections["size"] = "1blue"


def make(name, build, version=""):
    layer = Sdf.Layer.CreateAnonymous(".usda")
    build(layer)
    path = os.path.join(HERE, name + version)
    layer.Export(path + ".usdc")
    if version in ("", "-0.7.0"):
        with open(path + ".usda", "w") as f:
            f.write(Sdf.Layer.FindOrOpen(path + ".usdc").ExportToString())


if __name__ == "__main__":
    os.makedirs(HERE, exist_ok=True)
    version = os.environ.get("USD_WRITE_NEW_USDC_FILES_AS_VERSION", "")
    if version:
        make("structure", structure, "-" + version)
        make("values", values, "-" + version)
    else:
        make("structure", structure)
        make("values", values)
        for v in ("0.0.1", "0.1.0", "0.4.0", "0.5.0", "0.6.0", "0.7.0"):
            subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", "--python", __file__],
                           env=dict(os.environ, USD_WRITE_NEW_USDC_FILES_AS_VERSION=v), check=True, stdout=subprocess.DEVNULL)
