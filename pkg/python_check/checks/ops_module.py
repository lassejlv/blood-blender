# SPDX-License-Identifier: GPL-3.0-or-later
"""`bpy.ops`: how operators are found, described, asked and called, and what they do to a scene."""
CLEAN = FRESH = True
SETUP = """
import bpy
C, D, O = bpy.context, bpy.data, bpy.ops
def t(f, *a, **k):
    try: return f(*a, **k)
    except Exception as e: return type(e).__name__, str(e).split(" at 0x")[0].split("context is incorrect")[0]  # After that this port says what is wrong, and Blender often nothing.
for x in list(D.objects): D.objects.remove(x)
for x in list(D.meshes): D.meshes.remove(x)
def mesh(n):
    m = D.meshes.new(n); m.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [], [(0, 1, 2, 3)]); return m
def add(n, d): o = D.objects.new(n, d); C.collection.objects.link(o); return o
a, b = add("A", mesh("A")), add("B", mesh("B"))
def pick(*names):
    for o in C.view_layer.objects: o.select_set(o.name in names)
    C.view_layer.objects.active = D.objects.get(names[0]) if names else None
C.view_layer.update(); pick("A")
NAMES = "object.select_all object.duplicate object.delete object.transform_apply object.shade_smooth object.mode_set object.modifier_add object.parent_set object.origin_set mesh.primitive_cube_add mesh.subdivide mesh.extrude_region_move mesh.bevel transform.translate transform.rotate wm.save_as_mainfile wm.open_mainfile render.render ed.undo_push".split()
def find(n): m, f = n.split("."); return getattr(getattr(O, m), f)
def of(n): r = find(n).get_rna_type(); return [(p.identifier, p.type, p.name, p.is_required, p.is_hidden, p.is_skip_save) for p in r.properties if p.identifier != "rna_type"]
class T(bpy.types.Operator):
    bl_idname = "test.mine"; bl_label = "Mine"; bl_options = {"REGISTER", "UNDO", "INTERNAL"}
    n: bpy.props.IntProperty(default=3)
    def execute(self, c): c.scene.frame_end = self.n; return {"FINISHED"}
"""
ALL = """
type(O).__name__, repr(O).split(" from ")[0], {"object", "mesh", "wm", "transform", "render", "ed"} <= set(dir(O)), t(getattr, O, "__nope__"), repr(getattr(O, "nope")).split(" from ")[0]
type(O.object).__name__, repr(O.object), {"select_all", "delete", "duplicate"} <= set(dir(O.object)), t(getattr, O.object, "__nope__"), dir(O.nope), t(lambda: O.object.nope()), t(lambda: O.nope.nope())
[type(find(n)).__name__ for n in NAMES[:3]], [find(n).idname() for n in NAMES], [find(n).idname_py() for n in NAMES]
[(n, sorted(find(n).bl_options)) for n in NAMES]
[(n, find(n).get_rna_type().identifier, find(n).get_rna_type().name, n == "render.render" or find(n).get_rna_type().description.split(":")[0].split(". ")[0].rstrip(".")) for n in NAMES]
[find(n).poll() for n in ("object.select_all", "object.delete", "mesh.subdivide", "mesh.primitive_cube_add", "object.mode_set")], t(O.object.delete.poll, "INVOKE_DEFAULT"), t(O.object.delete.poll, "X"), t(O.object.nope.poll), t(O.object.delete.poll, 1, 2, 3)
t(lambda: O.object.nope.get_rna_type()), t(lambda: O.object.nope.bl_options), O.object.nope.idname(), t(lambda: O.object.select_all.nope)
O.object.select_all(action="SELECT"), [o.select_get() for o in (a, b)], O.object.select_all(action="DESELECT"), [o.select_get() for o in (a, b)], O.object.select_all("EXEC_DEFAULT", action="INVERT"), [o.select_get() for o in (a, b)], O.object.select_all("EXEC_DEFAULT", True, action="DESELECT")
t(O.object.select_all, action="NOPE"), t(O.object.select_all, nope=1), t(O.object.select_all, 5, "X"), t(O.object.select_all, "X"), t(O.object.select_all, "EXEC_DEFAULT", True, 3), t(O.object.select_all, action=3)
t(O.mesh.subdivide), t(O.object.mode_set, mode="NOPE")[1].split(" not found")[0], t(O.mesh.primitive_cube_add, size="x"), t(O.mesh.primitive_cube_add, location=(1, 2)), t(O.mesh.primitive_cube_add, location="abc")
O.mesh.primitive_cube_add(size=3, location=(1, 2, 3), rotation=(0, 0, 1)), C.object.name, C.object.location[:], C.object.rotation_euler[:], len(C.object.data.vertices), C.object.dimensions[:], [o.name for o in C.selected_objects]
O.transform.translate(value=(1, 2, 3)), a.location[:], O.object.duplicate(), C.object.name, C.object.location[:], [o.name for o in C.selected_objects], O.object.delete(), sorted(o.name for o in D.objects)
O.object.mode_set(mode="EDIT"), C.mode, O.mesh.select_all(action="SELECT"), O.mesh.subdivide(number_cuts=2), O.object.mode_set(mode="OBJECT"), len(a.data.vertices), len(a.data.polygons), O.mesh.subdivide.poll()
O.object.modifier_add(type="SUBSURF"), a.modifiers[0].name, a.modifiers[0].type, O.object.modifier_apply(modifier="Subdivision"), len(a.data.polygons), len(a.modifiers), t(O.object.modifier_apply, modifier="Nope")
as_text = repr(O.object.select_all).split(chr(10)); as_text[0], as_text[1:], str(O.object.select_all).split(" at 0x")[0], O.object.select_all.__doc__
[(n, of(n)) for n in ("object.select_all", "object.shade_smooth", "transform.translate", "mesh.primitive_cube_add", "object.origin_set")]
bpy.utils.register_class(T), "mine" in dir(O.test), O.test.mine(), C.scene.frame_end, O.test.mine(n=9), C.scene.frame_end, sorted(O.test.mine.bl_options), O.test.mine.idname(), bpy.utils.unregister_class(T), t(lambda: O.test.mine())
"""
