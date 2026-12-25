# SPDX-License-Identifier: GPL-3.0-or-later
# Ports what source/blender/makesrna/intern/rna_object.cc, rna_object_api.cc, rna_scene.cc,
# rna_scene_api.cc, rna_layer.cc and rna_collection.cc calculate or do.
"""Objects, scenes, collections, view layers, modifiers and the dependency graph."""
from _blood import call
from mathutils import _matrix, _vector
from mathutils._base import single

from . import schema
from .data import EVALUATED, EVALUATED_DATA, new_block, original_id, temporary
from .rna import (CollectionSource, block_of, bpy_struct, class_of, from_path, function, getter, make, quoted, raw_getter, setter, sources,
                  struct)

EMPTY = ("Object", None)
TYPES = {"Mesh": "MESH", "Light": "LIGHT", "Camera": "CAMERA", "Armature": "ARMATURE", "Lattice": "LATTICE", "MetaBall": "META",
         "Speaker": "SPEAKER", "LightProbe": "LIGHT_PROBE", "Volume": "VOLUME", "PointCloud": "POINTCLOUD", "Curves": "CURVES",
         "GreasePencil": "GREASEPENCIL", "TextCurve": "FONT", "SurfaceCurve": "SURFACE", "Curve": "CURVE"}


@getter("Object.is_instancer")
def is_instancer(self):
    return self.instance_type != "NONE"


@getter("Object.type")
def object_type(self):
    data = call("doc.get", self._id, "data")
    if data is None:
        return "EMPTY"
    for a in data.bl_rna.ancestors():
        if a.identifier in TYPES:
            return TYPES[a.identifier]
    return "EMPTY"


@getter("Object.data")
def object_data(self):
    data = call("doc.get", self._id, "data")
    if self._id & EVALUATED and data is not None and data.bl_rna.identifier == "Mesh":
        return make(type(data), original_id(self._id) | EVALUATED_DATA, "")
    return data


@setter("Object.data")
def set_object_data(self, value):
    now = call("doc.get", self._id, "data")
    if now is None:
        raise AttributeError('bpy_struct: attribute "data" from "Object" is read-only')
    if value is None:
        return
    if value.bl_rna.identifier != now.bl_rna.identifier and not {value.bl_rna.identifier, now.bl_rna.identifier} <= {"Curve", "SurfaceCurve"}:
        raise TypeError("bpy_struct: item.attr = val: Object.data expected a %s type, not %s" % (now.bl_rna.identifier, type(value).__name__))
    call("doc.set", self._id, "data", value)


@raw_getter("Object.matrix_world")
def matrix_world(self):
    return call("object.matrix_world", self._id)


@raw_getter("Object.matrix_basis")
def matrix_basis(self):
    return call("object.matrix_basis", self._id)


@raw_getter("Object.matrix_local")
def matrix_local(self):
    return call("object.matrix_local", self._id)


def columns(rows):
    """The numbers of a 4x4 matrix column after column, from those row by row."""
    return [rows[r * 4 + c] for c in range(4) for r in range(4)]


setter("Object.matrix_world")(lambda self, v: call("object.set_matrix_world", self._id, columns(v)))
setter("Object.matrix_basis")(lambda self, v: call("object.set_matrix_basis", self._id, columns(v)))
setter("Object.matrix_local")(lambda self, v: call("object.set_matrix_local", self._id, columns(v)))


def bounds(self):
    b = memoryview(call("object.bounds", self._id, True)).cast("f").tolist()
    return b or None


@raw_getter("Object.bound_box")
def bound_box(self):
    b = bounds(self)
    if b is None:
        return [0.0] * 24
    lo, hi = b[:3], b[3:]
    corners = [(0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0), (1, 0, 0), (1, 0, 1), (1, 1, 1), (1, 1, 0)]
    return [(lo, hi)[c[i]][i] for c in corners for i in range(3)]


def world_scale(self):
    m = matrix_world(self)
    return [_vector.make([m[i], m[4 + i], m[8 + i]]).length for i in range(3)]


@raw_getter("Object.dimensions")
def dimensions(self):
    b = bounds(self)
    if b is None:
        return [0.0, 0.0, 0.0]
    s = world_scale(self)
    return single([abs(single([s[i]])[0]) * single([b[3 + i] - b[i]])[0] for i in range(3)])


@setter("Object.dimensions")
def set_dimensions(self, v):
    b = bounds(self)
    if b is None:
        return
    s, scale = world_scale(self), list(self.scale)
    for i in range(3):
        size = b[3 + i] - b[i]
        if size > 0.0:
            ratio = scale[i] / s[i] if s[i] else 1.0
            new = v[i] / size * abs(ratio) if s[i] else v[i] / size
            scale[i] = -new if scale[i] < 0 else new
    self.scale = scale


# Materials

def slot_list(self):
    data = call("doc.get", self._id, "data")
    slots = call("doc.get", self._id, "material_slots")
    have = []
    if data is not None:
        try:
            have = call("doc.get", data._id, "materials")
        except AttributeError:
            have = []
    return slots, have, data


def slot_count(self):
    slots, have, _ = slot_list(self)
    return max(len(slots), len(have))


def slot_at(self, i):
    return make(class_of(struct("MaterialSlot")), self._id, "material_slots[%d]" % i)


def index_of(self):
    return int(self._path.rpartition("[")[2][:-1])


def material_of_slot(self):
    owner = block_of(self._id)
    slots, have, _ = slot_list(owner)
    i = index_of(self)
    if i < len(slots) and slots[i]["link"] == "OBJECT":
        return slots[i]["material"]
    return have[i] if i < len(have) else None


sources["Object.material_slots"] = CollectionSource(
    slot_count, slot_at, lambda self: [m.name if m else "" for m in (material_of_slot(slot_at(self, i)) for i in range(slot_count(self)))])
getter("MaterialSlot.material")(material_of_slot)
getter("MaterialSlot.slot_index")(index_of)
getter("MaterialSlot.name")(lambda self: getattr(material_of_slot(self), "name", ""))


@getter("MaterialSlot.link")
def slot_link(self):
    slots = call("doc.get", self._id, "material_slots")
    i = index_of(self)
    return slots[i]["link"] if i < len(slots) else "DATA"


def ensure_slots(owner):
    slots, have, _ = slot_list(owner)
    if len(slots) < len(have):
        call("doc.set_raw", owner._id, "material_slots", slots + [{"link": "DATA", "material": None}] * (len(have) - len(slots)))


@setter("MaterialSlot.link")
def set_slot_link(self, value):
    ensure_slots(block_of(self._id))
    call("doc.set_raw", self._id, self._path + ".link", value)


@setter("MaterialSlot.material")
def set_slot_material(self, value):
    owner = block_of(self._id)
    if slot_link(self) == "OBJECT":
        ensure_slots(owner)
        call("doc.set_raw", self._id, self._path + ".material", value)
    else:
        call("doc.set", owner.data._id, "materials[%d]" % index_of(self), value)


@getter("Object.active_material")
def active_material(self):
    i, n = self.active_material_index, slot_count(self)
    return material_of_slot(slot_at(self, i)) if i < n else None


@setter("Object.active_material")
def set_active_material(self, value):
    i = self.active_material_index
    if slot_count(self) == 0:
        data = self.data
        if data is None:
            return
        call("doc.set", data._id, "materials", [value])
        return
    slot_at(self, i).material = value


@getter("Object.active_material_index")
def active_material_index(self):
    i, n = call("doc.get", self._id, "active_material_index"), slot_count(self)
    return max(min(i, n - 1), 0)


def materials_function(name):
    return function(*(n + "." + name for n in ("IDMaterials",)))


@materials_function("append")
def materials_append(self, material):
    call("doc.set", self._obj._id, "materials", call("doc.get", self._obj._id, "materials") + [material])


@materials_function("pop")
def materials_pop(self, index=-1):
    v = call("doc.get", self._obj._id, "materials")
    if not v or not -len(v) <= index < len(v):
        raise IndexError("pop index out of range")
    gone = v.pop(index)
    call("doc.set", self._obj._id, "materials", v)
    return gone


@materials_function("clear")
def materials_clear(self):
    call("doc.set", self._obj._id, "materials", [])


# Vertex groups

def groups_owner(self):
    return call("doc.get", self._id, "data")


# Modifiers and constraints

def unique_name(name, taken):
    if name not in taken:
        return name
    base, _, tail = name.rpartition(".")
    if not base or not tail.isdigit():
        base = name
    n = 1
    while "%s.%03d" % (base, n) in taken:
        n += 1
    return "%s.%03d" % (base, n)


@function("ObjectModifiers.new")
def new_modifier(self, name, type):
    ob = self._obj
    title = struct("ObjectModifiers").functions["new"].parameters["type"].enum_items[type].name
    call("object.add_modifier", ob._id, type, unique_name(name or title, self.keys()))
    return self[len(self) - 1]


def remove_from(collection, item):
    ob, path = collection._obj, collection._path()
    if not isinstance(item, bpy_struct) or item._id != ob._id or not item._path.startswith(path + "["):
        raise RuntimeError("Error: %s '%s' not in object '%s'\n" % (item.bl_rna.name if item is not None else "Item", getattr(item, "name", ""), ob.name))
    names = collection.keys()
    i = names.index(item.name)
    items = call("doc.get", ob._id, path)
    del items[i]
    call("doc.set_raw", ob._id, path, items)


@function("ObjectModifiers.remove")
def remove_modifier(self, modifier):
    keep_types(self, modifier)


def keep_types(self, item):
    call("object.remove_item", self._obj._id, "modifiers", "", self.keys().index(item.name) if item._id == self._obj._id else 10 ** 9)


@function("ObjectModifiers.clear")
def clear_modifiers(self):
    while len(self):
        call("object.remove_item", self._obj._id, "modifiers", "", len(self) - 1)


@function("ObjectModifiers.move")
def move_modifier(self, from_index, to_index):
    n = len(self)
    for i in (from_index, to_index):
        if not 0 <= i < n:
            raise RuntimeError("Error: Invalid modifier index '%d'\n" % i)
    call("object.move_item", self._obj._id, "modifiers", "", from_index, to_index)


_active_modifier = {}


@getter("ObjectModifiers.active")
def active_modifier(self):
    i = self.find(_active_modifier.get(self._obj._id, ""))
    return self._at(i) if i >= 0 else self[len(self) - 1] if len(self) else None


setter("ObjectModifiers.active")(lambda self, v: _active_modifier.__setitem__(self._obj._id, v.name if v else ""))


def bone_of(self):
    """The bone whose constraints these are, or nothing for those of an object."""
    return self._obj.name if self._obj.bl_rna.identifier == "PoseBone" else ""


@function("ObjectConstraints.new", "PoseBoneConstraints.new")
def new_constraint(self, type, *more):
    title = struct("ObjectConstraints").functions["new"].parameters["type"].enum_items[type].name
    kind = schema.REFINE["Constraint"].get(type)
    settings = {p.identifier: [] if p.type == "COLLECTION" else p.start() for p in struct(kind).load().values()} if kind else {}
    call("object.add_constraint", self._obj._id, bone_of(self), unique_name(title, self.keys()), type, settings)
    return self[len(self) - 1]


@function("ObjectConstraints.remove", "PoseBoneConstraints.remove")
def remove_constraint(self, constraint):
    if constraint is None or constraint._id != self._obj._id or self.find(constraint.name) < 0:
        raise RuntimeError("Error: Constraint '%s' not found in object '%s'\n" % (getattr(constraint, "name", ""), self._obj.name))
    call("object.remove_item", self._obj._id, "constraints", bone_of(self), self.find(constraint.name))


@function("ObjectConstraints.clear")
def clear_constraints(self):
    while len(self):
        call("object.remove_item", self._obj._id, "constraints", bone_of(self), len(self) - 1)


@function("ObjectConstraints.move", "PoseBoneConstraints.move")
def move_constraint(self, from_index, to_index):
    call("object.move_item", self._obj._id, "constraints", bone_of(self), from_index, to_index)


@getter("Modifier.is_active")
def modifier_is_active(self):
    a = block_of(self._id).modifiers.active
    return a is not None and a == self


@getter("Constraint.mute")
def constraint_mute(self):
    return not self.enabled


setter("Constraint.mute")(lambda self, v: setattr(self, "enabled", not v))


# Names that are in the path of the struct itself.

def renamer(self, value):
    owner, _, _ = self._path.rpartition("[")
    taken = [n for n in call("doc.column", self._id, owner, "name") if n != self.name]
    new = unique_name(value, taken) if value else value
    call("doc.set_raw", self._id, self._path + ".name", new)
    if '["' in self._path[len(owner):]:
        self._path = owner + quoted(new)


for _n in ("Modifier.name", "Constraint.name", "Node.name", "VertexGroup.name", "Bone.name", "BoneCollection.name", "TimelineMarker.name"):
    setter(_n)(renamer)


# Selection and visibility

def shown():
    return {o._id: (selected, visible, selectable) for o, selected, visible, selectable in call("scene.visibility")}


@function("Object.select_get")
def select_get(self, view_layer=None):
    return shown().get(original_id(self._id), (False,) * 3)[0]


@function("Object.select_set")
def select_set(self, state, view_layer=None):
    if original_id(self._id) not in shown():
        raise RuntimeError("Error: Object '%s' can't be selected because it is not in View Layer '%s'!\n" % (self.name, current_layer().name))
    call("scene.select", bool(state), original_id(self._id))


@function("Object.visible_get")
def visible_get(self, view_layer=None, viewport=None):
    return shown().get(original_id(self._id), (False,) * 3)[1]


def base_index(self):
    layer = current_layer()
    bases = call("doc.get", layer._id, layer._path + ".bases")
    for i, b in enumerate(bases):
        if b["object"]._id == original_id(self._id):
            return layer, i, b
    return layer, -1, None


@function("Object.hide_get")
def hide_get(self, view_layer=None):
    return bool((base_index(self)[2] or {}).get("hide_viewport"))


@function("Object.hide_set")
def hide_set(self, state, view_layer=None):
    layer, i, _ = base_index(self)
    if i < 0:
        raise RuntimeError("Error: Object '%s' can't be hidden because it is not in View Layer '%s'!\n" % (self.name, layer.name))
    call("doc.set", layer._id, "%s.bases[%d].hide_viewport" % (layer._path, i), bool(state))
    if state:
        call("scene.select", False, original_id(self._id))


@function("Object.holdout_get", "Object.indirect_only_get", "Object.local_view_get")
def no(self, *args):
    return False


@function("Object.is_deform_modified", "Object.is_modified")
def is_modified(self, scene, settings):
    return len(self.modifiers) > 0


# Geometry

def mesh_of(ob, name):
    mesh = new_block("MESH", name)
    call("mesh.from_object", mesh._id, ob._id)
    return mesh


@function("Object.to_mesh")
def to_mesh(self, preserve_all_data_layers=False, depsgraph=None):
    if self._id & EVALUATED and self.type == "MESH":
        return self.data
    to_mesh_clear(self)
    mesh = mesh_of(self, self.data.name if self.data else self.name)
    temporary[mesh._id] = original_id(self._id)
    return mesh


@function("Object.to_mesh_clear")
def to_mesh_clear(self):
    for n, owner in list(temporary.items()):
        if owner == original_id(self._id):
            del temporary[n]
            if call("doc.has", n):
                call("doc.remove", n)


@function("Object.update_from_editmode")
def update_from_editmode(self):
    from . import bmesh_link
    return bmesh_link.flush(self)


@function("Object.convert_space")
def convert_space(self, pose_bone=None, matrix=None, from_space="WORLD", to_space="WORLD"):
    m = _matrix.Matrix() if matrix is None else _matrix.make([matrix[r * 4 + c] for c in range(4) for r in range(4)], 4, 4)
    world = self.matrix_world
    if from_space == "LOCAL":
        m = (world @ self.matrix_local.inverted_safe()) @ m
    if to_space == "LOCAL":
        m = self.matrix_local @ world.inverted_safe() @ m
    return m


def surface(self, depsgraph):
    from mathutils.bvhtree import BVHTree
    mesh = self.evaluated_get(depsgraph).data if depsgraph else self.data
    n = len(mesh.vertices)
    points = [0.0] * (n * 3)
    mesh.vertices.foreach_get("co", points)
    corners = [0] * len(mesh.loops)
    mesh.loops.foreach_get("vertex_index", corners)
    starts = [0] * len(mesh.polygons)
    mesh.polygons.foreach_get("loop_start", starts)
    return BVHTree._make(points, starts + [len(corners)], corners, False, 0.0)


@function("Object.ray_cast")
def ray_cast(self, origin, direction, distance=1.70141e+38, depsgraph=None):
    co, no, i, _ = surface(self, depsgraph).ray_cast(origin, direction, distance)
    zero = _vector.make([0.0] * 3)
    return (True, co, no, i) if co is not None else (False, zero, zero.copy(), -1)


@function("Object.closest_point_on_mesh")
def closest_point_on_mesh(self, origin, distance=1.84467e+19, depsgraph=None):
    co, no, i, _ = surface(self, depsgraph).find_nearest(origin, distance)
    zero = _vector.make([0.0] * 3)
    return (True, co, no, i) if co is not None else (False, zero, zero.copy(), -1)


# Scenes

@getter("Scene.collection")
def master_collection(self):
    return MasterCollection.of(self)


class MasterCollection:
    """The collection of a scene itself, which is not a data-block of its own here."""
    cls = None

    @staticmethod
    def of(scene):
        if MasterCollection.cls is None:
            base = class_of(struct("Collection"))
            MasterCollection.cls = type("Collection", (base,), {"__slots__": (), "name": property(lambda self: "Scene Collection"), "__module__": "bpy.types"})
        return make(MasterCollection.cls, scene._id, "collection")


def collection_place(c):
    """What the program takes for a collection: its data-block, or the scene for the one of a scene."""
    return c._id


def optional(prop, there):
    """A struct that the document always has a place for, and Blender only when it is in use."""
    name = prop.partition(".")[2]

    def read(self):
        if self._data is None and not there(self, name):
            return None
        return from_path(self._id, name, self.bl_rna.find(name).fixed_type)
    getter(prop)(read)


def filled(self, name):
    return bool(call("doc.get", self._id, name))


for _n in ("Object.rigid_body", "Object.rigid_body_constraint", "Scene.rigidbody_world"):
    optional(_n, filled)
optional("Object.pose", lambda self, name: self.type == "ARMATURE")
optional("Object.motion_path", lambda self, name: bool(call("doc.get", self._id, name).get("points")))
optional("Material.grease_pencil", lambda self, name: self.is_grease_pencil)
getter("Object.image_user")(lambda self: None)
getter("Scene.users")(lambda self: 1)
getter("Scene.use_extra_user")(lambda self: True)


@getter("Object.collision")
def collision(self):
    from .rna import Unported, _extra
    if self.type != "MESH":
        return None
    return make(class_of(struct("CollisionSettings")), self._id, "collision", _extra.setdefault((self._id, "collision"), Unported("Object.collision")))



sources["Scene.objects"] = CollectionSource(
    lambda s: len(call("scene.objects", s._id)), lambda s, i: call("scene.objects", s._id)[i], lambda s: [o.name for o in call("scene.objects", s._id)])
sources["Collection.all_objects"] = CollectionSource(
    lambda s: len(call("scene.objects", s._id)), lambda s, i: call("scene.objects", s._id)[i], lambda s: [o.name for o in call("scene.objects", s._id)])


@function("CollectionObjects.link")
def link_object(self, object):
    c = self._obj
    if object is None or any(o == object for o in self):
        raise RuntimeError("Error: Object '%s' already in collection '%s'\n" % (object.name, c.name))
    call("scene.link", collection_place(c), object)


@function("CollectionObjects.unlink")
def unlink_object(self, object):
    c = self._obj
    if not any(o == object for o in self):
        raise RuntimeError("Error: Object '%s' not in collection '%s'\n" % (object.name, c.name))
    call("scene.unlink", collection_place(c), object)


@function("CollectionChildren.link")
def link_child(self, child):
    c = self._obj
    if any(x == child for x in self):
        raise RuntimeError("Error: Collection '%s' already in collection '%s'\n" % (child.name, c.name))
    if not call("scene.link_child", collection_place(c), child):
        raise RuntimeError("Error: Collection '%s' already in collection '%s'\n" % (child.name, c.name))


@function("CollectionChildren.unlink")
def unlink_child(self, child):
    c = self._obj
    if not any(x == child for x in self):
        raise RuntimeError("Error: Collection '%s' not in collection '%s'\n" % (child.name, c.name))
    call("scene.unlink_child", collection_place(c), child)


@function("Scene.frame_set")
def frame_set(self, frame, subframe=0.0):
    from .app import handlers
    call("scene.frame_set", self._id, frame, subframe)
    handlers._run("frame_change_pre", self)
    handlers._run("frame_change_post", self)


@getter("Scene.frame_current_final", "Scene.frame_float")
def frame_float(self):
    return self.frame_current + self.frame_subframe


setter("Scene.frame_float")(lambda self, v: (setattr(self, "frame_current", int(v // 1)), setattr(self, "frame_subframe", v % 1)))


@function("Scene.ray_cast")
def scene_ray_cast(self, depsgraph, origin, direction, distance=1.70141e+38):
    best = None
    o, d = _vector.Vector(origin), _vector.Vector(direction).normalized()
    for ob, _, visible, _ in call("scene.visibility"):
        if not visible or ob.type != "MESH" or not len(ob.data.polygons):
            continue
        m = ob.matrix_world
        back = m.inverted_safe()
        hit, co, no, i = ob.ray_cast(back @ o, back.to_3x3() @ d, depsgraph=depsgraph)
        if hit:
            co = m @ co
            far = (co - o).length
            if far <= distance and (best is None or far < best[0]):
                best = far, co, (back.to_3x3().transposed() @ no).normalized(), i, ob, m.copy()
    if best is None:
        zero = _vector.make([0.0] * 3)
        return False, zero, zero.copy(), -1, None, _matrix.Matrix()
    return (True,) + best[1:]


@function("ViewLayer.update_render_passes", "Scene.update_render_engine", "Scene.statistics")
def nothing(self, *args):
    return ""


# View layers

def current_layer(scene=None):
    scene = scene or call("scene.current")
    i = call("doc.get", scene._id, "active_view_layer")
    return scene.view_layers[min(i, len(scene.view_layers) - 1)]


@function("ViewLayers.new")
def new_layer(self, name):
    scene = self._obj
    n = len(self)
    call("doc.set_raw", scene._id, "view_layers", call("doc.get", scene._id, "view_layers") + [{"name": unique_name(name, self.keys())}])
    call("scene.sync")
    return self[n]


@function("ViewLayers.remove")
def remove_layer(self, layer):
    items = call("doc.get", self._obj._id, "view_layers")
    if len(items) == 1:
        raise RuntimeError("Error: View layer '%s' could not be removed from scene '%s'\n" % (layer.name, self._obj.name))
    del items[self.keys().index(layer.name)]
    call("doc.set_raw", self._obj._id, "view_layers", items)


@function("ViewLayer.update")
def layer_update(self):
    from .app import handlers
    handlers._run("depsgraph_update_pre", call("scene.current"))
    call("scene.update")
    handlers._run("depsgraph_update_post", call("scene.current"))


@getter("ViewLayer.depsgraph")
def layer_depsgraph(self):
    return depsgraph()


def layer_objects(layer):
    return [b["object"] for b in call("doc.get", layer._id, layer._path + ".bases")]


sources["ViewLayer.objects"] = CollectionSource(lambda s: len(layer_objects(s)), lambda s, i: layer_objects(s)[i], lambda s: [o.name for o in layer_objects(s)])


@getter("LayerObjects.active")
def layer_active(self):
    return call("doc.get", self._obj._id, self._obj._path + ".active")


@setter("LayerObjects.active")
def set_layer_active(self, ob):
    if ob is not None and not any(o == ob for o in layer_objects(self._obj)):
        raise RuntimeError("Error: ViewLayer '%s' does not contain object '%s'\n" % (self._obj.name, ob.name))
    call("doc.set", self._obj._id, self._obj._path + ".active", ob)


class Selected(CollectionSource):
    def __init__(self):
        pick = lambda s: [o for o, selected, _, _ in call("scene.visibility") if selected]
        CollectionSource.__init__(self, lambda s: len(pick(s)), lambda s, i: pick(s)[i], lambda s: [o.name for o in pick(s)])


sources["LayerObjects.selected"] = Selected()


# The tree of collections as a view layer has it. The document only lists the collections with settings of their own
# there, so the path has the number of the collection: `view_layers["ViewLayer"].at[8589934593]`.

def layer_collection(layer, collection=None):
    n = layer._id if collection is None else collection._id
    return make(class_of(struct("LayerCollection")), layer._id, "%s.at[%d]" % (layer._path.partition(".at[")[0], n))


def of_layer_collection(self):
    n = int(self._path.rpartition("[")[2][:-1])
    return MasterCollection.of(block_of(n)) if n == self._id else block_of(n)


def child_layers(self):
    return [layer_collection(self, c) for c in of_layer_collection(self).children]


sources["LayerCollection.children"] = CollectionSource(lambda s: len(child_layers(s)), lambda s, i: child_layers(s)[i], lambda s: [c.name for c in child_layers(s)])
getter("ViewLayer.layer_collection")(lambda self: layer_collection(self))
getter("LayerCollection.collection")(of_layer_collection)
getter("LayerCollection.name")(lambda self: of_layer_collection(self).name)
getter("LayerCollection.is_visible")(lambda self: not self.exclude and not self.hide_viewport and not of_layer_collection(self).hide_viewport)


def layer_settings(self):
    """The list of the settings of a view layer's collections, and which are this one's."""
    c, path = of_layer_collection(self), self._path.partition(".at[")[0] + ".collections"
    all = call("doc.get", self._id, path)
    return path, all, next((i for i, x in enumerate(all) if x["collection"] is not None and x["collection"]._id == c._id), -1)


def layer_setting(name):
    def read(self):
        _, all, i = layer_settings(self)
        return all[i][name] if i >= 0 else False

    def write(self, v):
        path, all, i = layer_settings(self)
        if i < 0:
            if self._path.endswith("[%d]" % self._id):
                return
            all.append({"collection": of_layer_collection(self), name: v})
        else:
            all[i][name] = v
        call("doc.set_raw", self._id, path, all)
        call("scene.sync")
    getter("LayerCollection." + name)(read)
    setter("LayerCollection." + name)(write)


for _n in ("exclude", "hide_viewport", "holdout", "indirect_only"):
    layer_setting(_n)


@getter("ViewLayer.active_layer_collection")
def active_layer_collection(self):
    c = call("doc.get", self._id, self._path + ".active_collection")
    return layer_collection(self, c if c is not None and c.bl_rna.identifier == "Collection" else None)


@setter("ViewLayer.active_layer_collection")
def set_active_layer_collection(self, v):
    call("doc.set_raw", self._id, self._path + ".active_collection", block_of(int(v._path.rpartition("[")[2][:-1])))


# The dependency graph

def depsgraph(mode="VIEWPORT"):
    return make(class_of(struct("Depsgraph")), 0, "", {"mode": mode})


@getter("Depsgraph.scene", "Depsgraph.scene_eval")
def graph_scene(self):
    return call("scene.current")


@getter("Depsgraph.view_layer", "Depsgraph.view_layer_eval")
def graph_layer(self):
    return current_layer()


@function("Depsgraph.update")
def graph_update(self):
    call("scene.update")


@function("Depsgraph.id_eval_get")
def id_eval_get(self, id):
    return id.evaluated_get(self)


@function("Depsgraph.id_type_updated")
def id_type_updated(self, id_type):
    return False


def visible_objects(self=None):
    return [make(type(o), o._id | EVALUATED, "") for o, _, visible, _ in call("scene.visibility") if visible]


sources["Depsgraph.objects"] = CollectionSource(lambda s: len(visible_objects()), lambda s, i: visible_objects()[i], lambda s: [o.name for o in visible_objects()])
sources["Depsgraph.ids"] = sources["Depsgraph.objects"]
sources["Depsgraph.updates"] = CollectionSource(lambda s: 0, lambda s, i: None)


def hash_two(x, y):
    """BLI_hash_int_2d"""
    a = b = c = 0xdeadbeef + (2 << 2) + 13
    a, b = a + x & 0xffffffff, b + y & 0xffffffff

    def turn(v, k):
        return (v << k | v >> 32 - k) & 0xffffffff
    c = (c ^ b) - turn(b, 14) & 0xffffffff
    a = (a ^ c) - turn(c, 11) & 0xffffffff
    b = (b ^ a) - turn(a, 25) & 0xffffffff
    c = (c ^ b) - turn(b, 16) & 0xffffffff
    a = (a ^ c) - turn(c, 4) & 0xffffffff
    b = (b ^ a) - turn(a, 14) & 0xffffffff
    return (c ^ b) - turn(b, 24) & 0xffffffff


def hash_text(text):
    """BLI_hash_string, where a byte above 127 counts as negative."""
    h = 0
    for c in text.encode():
        h = h * 37 + (c - 256 if c > 127 else c) & 0xffffffff
    return h


NO_ID = 0x7fffffff


def instances(graph):
    """What `DEG_iterator_objects_next` goes through: every visible object, and after it what it copies."""
    out = []
    for ob in visible_objects():
        if not ob.is_instancer or ob.show_instancer_for_viewport:
            out.append({"object": ob, "instance_object": None, "parent": None, "is_instance": False, "matrix_world": matrix_world(ob),
                        "random_id": 0, "persistent_id": [0] * 8})
        if not ob.is_instancer:
            continue
        root = hash_two(hash_text(ob.name), 0)
        for copy, world, ids in call("scene.instances", ob._id & ~EVALUATED):
            shown = make(type(ob), copy._id | EVALUATED, "")
            h = hash_text(shown.name)
            for i in ids:
                h = hash_two(h, i)
            h ^= root
            out.append({"object": shown, "instance_object": shown, "parent": ob, "is_instance": True, "matrix_world": world,
                        "random_id": h - (1 << 32) if h >> 31 else h, "persistent_id": (ids + [NO_ID] * 8)[:8]})
    return out


def count_instances(graph):
    graph._data["instances"] = instances(graph)
    return len(graph._data["instances"])


def instance(graph, i):
    if "instances" not in graph._data:
        count_instances(graph)
    return make(class_of(struct("DepsgraphObjectInstance")), 0, "", dict(
        graph._data["instances"][i], show_self=True, show_particles=True, orco=[0.0] * 3, uv=[0.0] * 2))


sources["Depsgraph.object_instances"] = CollectionSource(count_instances, instance)


# Lights and cameras

@function("Camera.view_frame")
def view_frame(self, scene=None):
    """BKE_camera_view_frame"""
    x, y = 1.0, 1.0
    if scene is not None:
        r = scene.render
        w, h = r.resolution_x * r.pixel_aspect_x, r.resolution_y * r.pixel_aspect_y
        fit = self.sensor_fit
        if fit == "AUTO":
            fit = "HORIZONTAL" if w >= h else "VERTICAL"
        x, y = (1.0, h / w) if fit == "HORIZONTAL" else (w / h, 1.0)
    if self.type == "ORTHO":
        size, depth = 0.5 * self.ortho_scale, -1.0
    else:
        size = 0.5
        depth = size * self.lens / (-0.5 * (self.sensor_height if self.sensor_fit == "VERTICAL" else self.sensor_width))
    a, b = self.shift_x * size * 2.0, self.shift_y * size * 2.0
    from mathutils import Vector
    return tuple(Vector((a + i * size * x, b + j * size * y, depth)) for i, j in ((1, 1), (1, -1), (-1, -1), (-1, 1)))


@getter("Camera.angle", "Camera.angle_x")
def camera_angle(self):
    from math import atan
    return single([2.0 * atan(self.sensor_width / 2.0 / self.lens)])[0]


@getter("Camera.angle_y")
def camera_angle_y(self):
    from math import atan
    return single([2.0 * atan(self.sensor_height / 2.0 / self.lens)])[0]


@setter("Camera.angle", "Camera.angle_x")
def set_camera_angle(self, v):
    from math import tan
    self.lens = self.sensor_width / 2.0 / tan(v / 2.0)


@setter("Camera.angle_y")
def set_camera_angle_y(self, v):
    from math import tan
    self.lens = self.sensor_height / 2.0 / tan(v / 2.0)


def _parent_inverse():
    pass


@getter("Object.parent_type")
def parent_type(self):
    return call("doc.get", self._id, "parent_type")


from_path, schema  # noqa: B018
