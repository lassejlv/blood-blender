# SPDX-License-Identifier: GPL-3.0-or-later
# Writes small stages of many files to compose/, and what the USD library in Blender makes of each:
#   blender --background --factory-startup --python-exit-code 1 --python compose.py

import os
import re
import shutil

from pxr import Sdf, Usd, UsdUtils

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "compose")

FILES = {
    "layers": {
        "root.usda": """#usda 1.0
(
    defaultPrim = "World"
    timeCodesPerSecond = 24
    subLayers = [
        @strong.usda@,
        @sub/weak.usda@ (offset = 10; scale = 2),
        @missing.usda@
    ]
)
over "World" { double size = 1 }
def "Last" {}
""",
        "strong.usda": """#usda 1.0
(
    timeCodesPerSecond = 48
    subLayers = [@sub/deep.usda@ (offset = 5)]
)
over "World" {
    reorder nameChildren = ["C", "A"]
    double size.timeSamples = { 0: 1, 48: 2 }
    float strength = 3
    int hidden = None
    reorder properties = ["strength", "alpha"]
}
""",
        "sub/weak.usda": """#usda 1.0
def Xform "World" {
    double size = 9
    double move.timeSamples = { 0: 1, 12: 2, 24: None }
    int hidden = 4
    float alpha = 1
    rel links = [</World/A>, </World/B>]
    def Scope "A" { float x.connect = </World/B.y> }
    def Scope "B" { float y = 2 }
    def Scope "C" (active = false) { def "Gone" {} }
    class "K" { def "InClass" {} }
    over "Only" { def "InOver" {} }
}
""",
        "sub/deep.usda": """#usda 1.0
over "World" (customData = { string who = "deep" }) {
    double deep.timeSamples = { 0: 1, 24: 5 }
    prepend rel links = </World/C>
    delete rel links = </World/A>
    asset file = @tex/a.png@
}
""",
    },
    "arcs": {
        "root.usda": """#usda 1.0
def Xform "World" {
    def "Ext" (references = @model.usda@) { over "Part" { int own = 1 } }
    def "Named" (references = @model.usda@</Other/Inner> (offset = 100; scale = 0.5)) {}
    def "Many" (
        prepend references = [@model.usda@</Other>, </World/Local>]
        append references = @more.usda@</Third>
    ) {}
    def "Local" { int a = 1; int b = 1; def "Kid" { rel up = </World/Local>; rel out = </World/Ext> } }
    def "Heavy" (payload = @more.usda@</Third>) {}
    def "HeavyRef" (payload = @more.usda@</Third>; references = @model.usda@</Other>) {}
    def "Lost" (references = [@model.usda@</Nothing>, @gone.usda@</X>]) { int still = 1 }
    def "Loop" (references = </World/Loop/Down>) { def "Down" (references = </World/Loop>) {} }
    class "_class" { int c = 5; float width = 1; def "FromClass" {} }
    def "Heir" (inherits = </World/_class>; references = @model.usda@</Other>) { int own = 2 }
    def "Special" (specializes = </World/_class>; references = @model.usda@</Other>) {}
    def "Chain" (references = </World/Heir>) {}
    def "SpecialChain" (references = </World/Special>) { over "FromClass" { int late = 1 } }
}
over "_model_class" { int implied = 7 }
""",
        "model.usda": """#usda 1.0
(
    defaultPrim = "Model"
    timeCodesPerSecond = 12
    subLayers = [@model_sub.usda@]
)
class "_model_class" { int implied = 1; int from_model = 2 }
def Xform "Model" (inherits = </_model_class>) {
    asset tex = @./tex/b.png@
    def Mesh "Part" { int own = 3; rel to = </Model>; rel away = </Other> }
    def "Nested" (references = @more.usda@</Third>) {}
}
def Scope "Other" {
    int a = 10
    int c = 10
    float width = 10
    def "Inner" { double t.timeSamples = { 0: 0, 12: 1 } }
}
""",
        "model_sub.usda": """#usda 1.0
over "Model" { int from_sub = 1; def "SubPart" {} }
""",
        "more.usda": """#usda 1.0
def Cube "Third" { int a = 100; int b = 100; int d = 100; def "Deep" (references = </Fourth>) {} }
def "Fourth" { int four = 4; rel there = </Fourth> }
""",
    },
    "variants": {
        "root.usda": """#usda 1.0
def "World" {
    def "Plain" (
        variants = { string shape = "ball" }
        prepend variantSets = ["shape", "color"]
    ) {
        int direct = 1
        variantSet "shape" = {
            "ball" (variants = { string color = "red" }) { int direct = 2; int shaped = 1; def Sphere "Geo" {} }
            "box" { int shaped = 2; def Cube "Geo" {} }
        }
        variantSet "color" = {
            "red" { color3f tint = (1, 0, 0); over "Geo" { int seen = 1 } }
            "blue" { color3f tint = (0, 0, 1) }
        }
    }
    def "Picked" (references = @lib.usda@; variants = { string look = "b" }) {}
    def "Default" (references = @lib.usda@) {}
    def "Unknown" (references = @lib.usda@; variants = { string look = "zzz" }) {}
    def "Inner" (references = @lib.usda@</Lib/Kid>) {}
}
""",
        "lib.usda": """#usda 1.0
(defaultPrim = "Lib")
def "Lib" (
    variants = { string look = "a" }
    prepend variantSets = "look"
) {
    def "Kid" { int k = 1 }
    variantSet "look" = {
        "a" (references = @parts.usda@</A>) { over "Kid" { int k = 2; int only_a = 1 } }
        "b" (
            prepend variantSets = "nested"
            variants = { string nested = "two" }
        ) {
            int look = 2
            rel mine = </Lib/Kid>
            variantSet "nested" = {
                "one" { int n = 1 }
                "two" (references = @parts.usda@</B>) { int n = 2; def "InTwo" { rel r = </Lib/InTwo> } }
            }
        }
    }
}
""",
        "parts.usda": """#usda 1.0
def "A" { int part = 1; def "PartA" {} }
def "B" { int part = 2; int n = 9; def "PartB" { rel top = </B> } }
""",
    },
    "instances": {
        "root.usda": """#usda 1.0
def Xform "World" {
    def "One" (references = @tree.usda@; instanceable = true) { int own = 1; over "Leaf" { int ignored = 1 } }
    def "Two" (references = @tree.usda@; instanceable = true) {}
    def "Alone" (references = @tree.usda@) { over "Leaf" { int kept = 1 } }
    def "Bush" (references = @tree.usda@</Bush>; instanceable = true) {}
    def "None" (instanceable = true) { def "Real" {} }
    def "Later" (references = @tree.usda@; instanceable = true; variants = { string size = "big" }) {}
    def "Moved" (references = @tree.usda@ (offset = 3); instanceable = true) {}
    class "Kept" (references = @tree.usda@; instanceable = true) {}
}
""",
        "tree.usda": """#usda 1.0
(defaultPrim = "Tree")
def Xform "Tree" (prepend variantSets = "size"; variants = { string size = "small" }) {
    def Mesh "Leaf" { rel mat = </Tree/Mat>; double t.timeSamples = { 1: 1, 2: 2 } }
    def Material "Mat" { token out.connect = </Tree/Mat/S.out>; def Shader "S" { token out } }
    def "Twig" (references = </Bush>; instanceable = true) {}
    variantSet "size" = {
        "small" { int size = 1 }
        "big" { int size = 2 }
    }
}
def "Bush" { def "Berry" { int red = 1 } }
""",
    },
}


def lay_out(text):
    """The library wants braces on lines of their own."""
    text = re.sub(r"[ ]*;[ ]*", "\n", text)
    text = text.replace("{", "{\n").replace("}", "\n}\n")
    lines = [line.strip() for line in text.split("\n")]
    return "\n".join(line for line in lines if line) + "\n"


def plain(value):
    """Asset paths as they resolve, seen from the folder."""
    if isinstance(value, Sdf.AssetPath):
        return Sdf.AssetPath(value.path.replace("./", ""))
    return value


def describe(stage):
    """One layer that says what every prim of a stage is after composition."""
    layer = Sdf.Layer.CreateAnonymous(".usda")
    ranges = [Usd.PrimRange.AllPrims(stage.GetPseudoRoot())] + [Usd.PrimRange.AllPrims(p) for p in stage.GetPrototypes()]
    for prims in ranges:
        for prim in prims:
            if prim.IsPseudoRoot() or not prim.IsActive():
                continue
            spec = Sdf.CreatePrimInLayer(layer, prim.GetPath())
            spec.specifier = Sdf.SpecifierDef
            if prim.GetTypeName():
                spec.typeName = prim.GetTypeName()
            data = {"defined": prim.IsDefined(), "abstract": prim.IsAbstract()}
            if prim.IsInstance():
                data["prototype"] = str(prim.GetPrototype().GetPath())
            spec.customData = data
            for prop in prim.GetAuthoredProperties():
                if isinstance(prop, Usd.Relationship):
                    made = Sdf.RelationshipSpec(spec, prop.GetName(), False)
                    made.targetPathList.explicitItems = prop.GetTargets()
                    continue
                made = Sdf.AttributeSpec(spec, prop.GetName(), prop.GetTypeName())
                times = prop.GetTimeSamples()
                for t in times:
                    value = prop.Get(t)
                    layer.SetTimeSample(made.path, t, Sdf.ValueBlock() if value is None else value)
                if not times:
                    value = prop.Get(0)
                    if value is not None:
                        made.default = plain(value)
                if prop.HasAuthoredConnections():
                    made.connectionPathList.explicitItems = prop.GetConnections()
    return layer.ExportToString()


shutil.rmtree(OUT, ignore_errors=True)
for name, files in FILES.items():
    for file, text in files.items():
        path = os.path.join(OUT, name, file)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        text = lay_out(text)
        with open(path, "w") as f:
            f.write(text)
    stage = Usd.Stage.Open(os.path.join(OUT, name, "root.usda"))
    with open(os.path.join(OUT, name, "want.usda"), "w") as f:
        f.write(describe(stage))

os.chdir(os.path.join(OUT, "arcs"))
UsdUtils.CreateNewUsdzPackage("root.usda", os.path.join(OUT, "arcs.usdz"))
with open(os.path.join(OUT, "arcs.usdz.want.usda"), "w") as f:
    f.write(describe(Usd.Stage.Open(os.path.join(OUT, "arcs.usdz"))))
