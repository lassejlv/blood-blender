# SPDX-License-Identifier: GPL-3.0-or-later
SETUP = """
import bpy
from bpy.props import *
log = []
class G(bpy.types.PropertyGroup):
    x: IntProperty(name="X", default=3, min=0, max=10)
    word: StringProperty(default="hi", maxlen=4)
def make(**props):
    N = type("N", (bpy.types.PropertyGroup,), {"__annotations__": props}); bpy.utils.register_class(N)
    bpy.types.Scene.n = PointerProperty(type=N)
    bpy.context.scene.property_unset("n")
    return bpy.context.scene.n
def tell(p, *names):
    return [getattr(p, n) if n != "enum_items" else [(i.identifier, i.name, i.description, i.icon, i.value) for i in p.enum_items] for n in names]
bpy.utils.register_class(G)
s = bpy.context.scene
"""
COMMON = '''"identifier", "name", "description", "type", "subtype", "unit", "is_animatable", "is_hidden", "is_skip_save", "is_readonly", "is_runtime", "is_required", "is_library_editable"'''
CASES = {
    "BoolProperty": """
n = make(a=BoolProperty()); n.a, n.is_property_set("a")
n = make(a=BoolProperty(name="A", description="D", default=True, options={'HIDDEN', 'SKIP_SAVE'})); n.a, tell(n.bl_rna.properties["a"], %s, "default")
n = make(a=BoolProperty()); n.a = True; n.a, n.is_property_set("a"), n.get("a"), n.property_unset("a"), n.a
n = make(a=BoolProperty()); n.a = 2
n = make(a=BoolProperty()); n.a = "x"
make(a=BoolProperty(default="x")).a
make(a=BoolProperty(foo=1)).a
make(a=BoolProperty(options={"X"})).a
make(a=BoolProperty(subtype="X")).a
make(a=BoolProperty(update=3)).a
n = make(a=BoolProperty(update=lambda self, c: log.append(self.a))); n.a = True; n.a = False; log
n = make(a=BoolProperty(get=lambda self: self.get("k", True), set=lambda self, v: self.__setitem__("k", not v))); n.a, setattr(n, "a", True), n.a
n = make(a=BoolProperty(get=lambda self: True)); n.a, n.is_property_readonly("a")
n = make(a=BoolProperty(get=lambda self: True)); n.a = False
""" % COMMON,
    "BoolVectorProperty": """
n = make(a=BoolVectorProperty()); n.a, len(n.a), n.a[:]
n = make(a=BoolVectorProperty(size=4, default=(True, False, True, False), subtype='LAYER')); n.a[:], tell(n.bl_rna.properties["a"], "array_length", "is_array", "subtype")
n = make(a=BoolVectorProperty(size=2)); n.a = (1, 0); n.a[:], n.a[0]
n = make(a=BoolVectorProperty(size=2)); n.a[1] = True; n.a[:]
n = make(a=BoolVectorProperty(size=2)); n.a = (1, 0, 1)
make(a=BoolVectorProperty(size=2, default=(True,))).a
make(a=BoolVectorProperty(size=40)).a
n = make(a=BoolVectorProperty(size=(2, 3))); [r[:] for r in n.a], n.bl_rna.properties["a"].array_dimensions[:]
""",
    "CollectionProperty": """
n = make(a=CollectionProperty(type=G)); len(n.a), n.a, n.a.add().x, len(n.a)
n = make(a=CollectionProperty(type=G)); i = n.a.add(); i.name = "one"; i.x = 5; n.a.add().name = "two"; n.a.keys(), n.a["one"].x, n.a.get("two").x, n.a.find("two"), "one" in n.a, [j.x for j in n.a]
n = make(a=CollectionProperty(type=G)); [n.a.add().__setattr__("x", k) for k in range(5)]; n.a.move(0, 3); n.a.remove(1); [j.x for j in n.a]
n = make(a=CollectionProperty(type=G)); n.a.add(); n.a.clear(); len(n.a)
n = make(a=CollectionProperty(type=G)); n.a["x"]
n = make(a=CollectionProperty(type=G)); n.a[3]
n = make(a=CollectionProperty(type=G)); n.a = []
n = make(a=CollectionProperty(type=G)); n.a.add().x = 99; n.a[0].x
n = make(a=CollectionProperty(type=G)); n.a.add(); n.a.add(); n.a.foreach_set("x", [4, 5]); v = [0, 0]; n.a.foreach_get("x", v); v
CollectionProperty()
""",
    "EnumProperty": """
n = make(a=EnumProperty(items=[("A", "Aa", "first"), ("B", "Bb", "second")])); n.a, tell(n.bl_rna.properties["a"], "enum_items", "default", "is_enum_flag")
n = make(a=EnumProperty(items=[("A", "Aa", "first", 5), ("B", "Bb", "second", "CUBE", 9)], default="B")); n.a, tell(n.bl_rna.properties["a"], "enum_items", "default"), n.get("a")
n = make(a=EnumProperty(items=[("A", "Aa", "first"), ("B", "Bb", "second")])); n.a = "B"; n.a, n.get("a")
n = make(a=EnumProperty(items=[("A", "Aa", "first"), ("B", "Bb", "second")])); n.a = "C"
n = make(a=EnumProperty(items=[("A", "", ""), ("B", "", ""), ("C", "", "")], options={'ENUM_FLAG'}, default={"A", "C"})); n.a, tell(n.bl_rna.properties["a"], "default_flag", "is_enum_flag"), n.get("a")
n = make(a=EnumProperty(items=[("A", "", ""), ("B", "", "")], options={'ENUM_FLAG'})); n.a, setattr(n, "a", {"B"}), n.a, n.get("a")
n = make(a=EnumProperty(items=[("A", "", ""), ("B", "", "")], options={'ENUM_FLAG'})); n.a = "A"
n = make(a=EnumProperty(items=lambda self, c: [("P", "p", ""), ("Q", "q", "")])); n.a, setattr(n, "a", "Q"), n.a, n.get("a")
n = make(a=EnumProperty(items=lambda self, c: [("P", "p", ""), ("Q", "q", "")], default=1)); n.a
make(a=EnumProperty(items=[("A", "", "")], default="Z")).a
make(a=EnumProperty(items=[("A", "")])).a
make(a=EnumProperty(items=3)).a
make(a=EnumProperty()).a
make(a=EnumProperty(items=[("A", "", "")], default=3)).a
""",
    "FloatProperty": """
n = make(a=FloatProperty()); n.a, tell(n.bl_rna.properties["a"], %s, "default", "step", "precision", "hard_min", "hard_max", "soft_min", "soft_max")
n = make(a=FloatProperty(default=0.1, min=-1, max=2, soft_min=0, soft_max=1, step=5, precision=4, unit='LENGTH', subtype='DISTANCE')); n.a, tell(n.bl_rna.properties["a"], "default", "step", "precision", "hard_min", "hard_max", "soft_min", "soft_max", "unit", "subtype")
n = make(a=FloatProperty(min=-1, max=2)); n.a = 7; n.a
n = make(a=FloatProperty(min=-1, max=2)); n.a = -7; n.a, n.get("a")
n = make(a=FloatProperty()); n.a = "x"
make(a=FloatProperty(default="x")).a
make(a=FloatProperty(unit="X")).a
n = make(a=FloatProperty(get=lambda self: 2.5, set=lambda self, v: log.append(v))); n.a, setattr(n, "a", 3), log
n = make(a=FloatProperty(get_transform=lambda self, v, is_set: v * 2, set_transform=lambda self, new, cur, is_set: new + 1)); n.a, setattr(n, "a", 3), n.a, n.get("a")
""" % COMMON,
    "FloatVectorProperty": """
n = make(a=FloatVectorProperty()); n.a, n.a[:]
n = make(a=FloatVectorProperty(size=3, subtype='COLOR', default=(0.1, 0.2, 0.3), min=0, max=1)); n.a, setattr(n, "a", (2, 0.5, -1)), n.a
n = make(a=FloatVectorProperty(size=3, subtype='XYZ')); n.a.x = 4; n.a, n.a.length
n = make(a=FloatVectorProperty(size=3, subtype='EULER')); n.a, type(n.a).__name__
n = make(a=FloatVectorProperty(size=4, subtype='QUATERNION')); n.a, type(n.a).__name__
n = make(a=FloatVectorProperty(size=16, subtype='MATRIX')); type(n.a).__name__, n.a
n = make(a=FloatVectorProperty(size=(3, 3), subtype='MATRIX', default=((1, 2, 3), (4, 5, 6), (7, 8, 9)))); n.a
n = make(a=FloatVectorProperty(size=2)); n.a = (1, 2, 3)
n = make(a=FloatVectorProperty(size=2)); n.a[5] = 1
make(a=FloatVectorProperty(size=2, default=(1, 2, 3))).a
make(a=FloatVectorProperty(size=0)).a
""",
    "IntProperty": """
n = make(a=IntProperty()); n.a, tell(n.bl_rna.properties["a"], %s, "default", "step", "hard_min", "hard_max", "soft_min", "soft_max")
n = make(a=IntProperty(default=5, min=2, max=8, step=2, subtype='PERCENTAGE')); n.a, setattr(n, "a", 20), n.a, setattr(n, "a", -20), n.a, tell(n.bl_rna.properties["a"], "default", "step", "hard_min", "hard_max", "soft_min", "soft_max", "subtype")
n = make(a=IntProperty()); n.a = 1.5
n = make(a=IntProperty()); n.a = 2 ** 40
n = make(a=IntProperty(default=99, max=5)); n.a
make(a=IntProperty(default=1.5)).a
make(a=IntProperty(min=5, max=2)).a
make(a=IntProperty(5)).a
""" % COMMON,
    "IntVectorProperty": """
n = make(a=IntVectorProperty()); n.a, n.a[:]
n = make(a=IntVectorProperty(size=4, default=(1, 2, 3, 4), min=2)); n.a[:], setattr(n, "a", (0, 5, 6, 7)), n.a[:], n.a[1:3]
n = make(a=IntVectorProperty(size=2)); n.a[0] = 5; n.a[:], [x for x in n.a], n.get("a")
n = make(a=IntVectorProperty(size=2)); n.a = 5
n = make(a=IntVectorProperty(size=2)); n.a = (1.5, 2)
""",
    "PointerProperty": """
n = make(a=PointerProperty(type=G)); n.a, n.a.x, setattr(n.a, "x", 7), n.a.x, n.a.word
n = make(a=PointerProperty(type=bpy.types.Object)); o = bpy.data.objects.new("O", None); n.a, setattr(n, "a", o), n.a
n = make(a=PointerProperty(type=bpy.types.Object)); n.a = bpy.data.meshes.new("M")
n = make(a=PointerProperty(type=bpy.types.Object, poll=lambda self, o: o.name.startswith("Y"))); n.a = bpy.data.objects.new("Y", None); n.a
n = make(a=PointerProperty(type=G)); n.a = None
PointerProperty()
make(a=PointerProperty(type=bpy.types.Modifier)).a
""",
    "RemoveProperty": """
bpy.types.Scene.zz = IntProperty(default=4); s.zz, RemoveProperty(bpy.types.Scene, attr="zz"), hasattr(s, "zz")
bpy.types.Scene.zz = IntProperty(default=4); s.zz = 9; del bpy.types.Scene.zz; hasattr(s, "zz"), s.get("zz")
RemoveProperty(bpy.types.Scene, attr="nope")
RemoveProperty(bpy.types.Scene)
RemoveProperty(3, attr="x")
""",
    "StringProperty": """
n = make(a=StringProperty()); n.a, tell(n.bl_rna.properties["a"], %s, "default", "length_max")
n = make(a=StringProperty(default="abc", maxlen=5, subtype='FILE_PATH')); n.a, setattr(n, "a", "0123456789"), n.a, tell(n.bl_rna.properties["a"], "default", "length_max", "subtype")
n = make(a=StringProperty()); n.a = 5
n = make(a=StringProperty()); n.a = None
make(a=StringProperty(default=5)).a
n = make(a=StringProperty(get=lambda self: "g", set=lambda self, v: log.append(v))); n.a, setattr(n, "a", "q"), log
n = make(a=StringProperty(search=lambda self, c, t: ["a", "b"])); n.a
IntProperty(name="A", default=2)
""" % COMMON,
}
