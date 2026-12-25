# SPDX-License-Identifier: GPL-3.0-or-later
import os

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scene.py"), encoding="utf-8").read())
FRESH = True
SETUP = on("""
from bpy_extras import io_utils as M
from bpy.props import StringProperty, EnumProperty, BoolProperty
AX = ('X', 'Y', 'Z', '-X', '-Y', '-Z'); d = tempfile.gettempdir()
class Op:
    def __init__(self, **k): self.__dict__.update(k)
class Ex(bpy.types.Operator, M.ExportHelper):
    bl_idname = "check.export"; bl_label = "Export"; filename_ext = ".abc"
    def execute(self, context): return {'FINISHED'}
class Im(bpy.types.Operator, M.ImportHelper):
    bl_idname = "check.import"; bl_label = "Import"; filename_ext = ".abc"
    def execute(self, context): return {'FINISHED'}
""")
CASES = {
    "bpy": "M.bpy is bpy",
    "BoolProperty": "M.BoolProperty is bpy.props.BoolProperty",
    "EnumProperty": "M.EnumProperty is bpy.props.EnumProperty",
    "StringProperty": "M.StringProperty is bpy.props.StringProperty",
    "data_": "M.data_ is bpy.app.translations.pgettext_data, M.data_('Cube')",
    "iface_": "M.iface_ is bpy.app.translations.pgettext_iface, M.iface_('Cube')",
    "i18n_contexts": "M.i18n_contexts is bpy.app.translations.contexts",
    "ExportHelper": """
[M.ExportHelper.check(Op(filepath=p, filename_ext=".abc", check_extension=c), C) for p in ("/x/a", "/x/a.abc", "/x/b.txt", "") for c in (True, False, None)]
o = Op(filepath="/x/a", filename_ext=".abc", check_extension=True); M.ExportHelper.check(o, C), o.filepath
sorted(M.ExportHelper.__annotations__), M.ExportHelper.check_extension
bpy.utils.register_class(Ex); r = bpy.ops.check.export(filepath="/x/a"), [p.identifier for p in Ex.bl_rna.properties], bpy.ops.check.export.get_rna_type().name; bpy.utils.unregister_class(Ex); r
""",
    "ImportHelper": """
M.ImportHelper.check(Op(filepath="/x/a"), C), sorted(M.ImportHelper.__annotations__)
bpy.utils.register_class(Im); r = getattr(bpy.ops.check, "import")(filepath="/x/a"), [p.identifier for p in Im.bl_rna.properties]; bpy.utils.unregister_class(Im); r
""",
    "orientation_helper": """
K = M.orientation_helper(axis_forward='-Z', axis_up='Y')(type("K", (), {})); sorted(K.__annotations__), [(v.function.__name__, v.keywords["default"], v.keywords["name"], [i[0] for i in v.keywords["items"]]) for k, v in sorted(K.__annotations__.items()) if hasattr(v, "keywords")]
""",
    "axis_conversion": """
[near(M.axis_conversion(a, b)) for a in AX for b in AX if a[-1] != b[-1]]
[near(M.axis_conversion('Y', 'Z', a, b)) for a in AX for b in AX if a[-1] != b[-1]]
M.axis_conversion('X', 'X')
""",
    "axis_conversion_ensure": """
o = Op(f='Y', u='Y'); M.axis_conversion_ensure(o, "f", "u"), o.f, o.u
o = Op(f='-Z', u='Y'); M.axis_conversion_ensure(o, "f", "u"), o.f, o.u
[(M.axis_conversion_ensure(o, "f", "u"), o.f, o.u) for a in AX for b in AX for o in [Op(f=a, u=b)]]
""",
    "create_derived_objects": """
a = add("A", grid()); b = add("B", grid("N")); c = D.collections.new("Col"); c.objects.link(D.objects.new("Q", grid("Z"))); i = add("I"); i.instance_type = 'COLLECTION'; i.instance_collection = c; i.location = (1, 2, 3); b.instance_type = "VERTS"; k = add("K2", grid("N2")); k.parent = b; k.location = (0, 0, 1); C.view_layer.update(); r = M.create_derived_objects(C.evaluated_depsgraph_get(), [a, b, i, k]); [(o.name, [(x.name, near(m)) for x, m in v]) for o, v in r.items()]
""",
    "unpack_list": """
M.unpack_list([(1, 2, 3), (4, 5, 6)]), M.unpack_list([])
""",
    "unpack_face_list": """
M.unpack_face_list([(1, 2, 3), (4, 5, 6, 7), (4, 5, 6, 0)])
M.unpack_face_list([(1, 2)])
""",
    "poll_file_object_drop": """
M.poll_file_object_drop(C)
""",
    "path_reference_mode": """
v = M.path_reference_mode; v.function.__name__, v.keywords["name"], v.keywords["default"], [i[0] for i in v.keywords["items"]]
""",
    "path_reference": """
c = set(); [M.path_reference(p, "/a/b", "/a/c", m, "", c) for p in ("/a/b/t.png", "/q/t.png") for m in ('ABSOLUTE', 'RELATIVE', 'STRIP', 'MATCH', 'COPY', 'AUTO')], sorted(c)
c = set(); M.path_reference("/a/b/t.png", "/a/b", "/a/c", 'COPY', "tex", c), sorted(c)
""",
    "path_reference_copy": """
f = os.path.join(d, "blood_copy_a.txt"); open(f, "w").write("x"); g = os.path.join(d, "blood_copy_dir", "b.txt"); r = said(M.path_reference_copy, {(f, g), (f, f)}); r[1], open(g).read()
said(M.path_reference_copy, {("/nope/x.png", os.path.join(d, "blood_copy_dir", "c.png"))})[1]
""",
    "unique_name": """
n = {}; [M.unique_name(k, s, n) for k, s in ((1, "a"), (2, "a"), (1, "a"), (3, "a"), (4, "b"))], n
n = {}; [M.unique_name(k, "a long name", n, name_max=8, clean_func=lambda x: x.replace(" ", "_"), sep="-") for k in range(4)]
""",
}
