# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/makesrna/intern/rna_mesh.cc, rna_mesh_api.cc and rna_attribute.cc.
"""Meshes: what scripts see as lists of vertices, edges, loops and polygons is stored in columns."""
from array import array

from _blood import call

from .rna import (CollectionSource, class_of, clamp, function, getter, getters, make, quoted, raw_getters, setter, setters, sources,
                  struct, to_python)

LISTS = {"vertices": "MeshVertex", "edges": "MeshEdge", "loops": "MeshLoop", "polygons": "MeshPolygon", "loop_triangles": "MeshLoopTriangle"}
CODES = {"f": "f", "i": "i", "?": "b"}
#: Each type of attribute: its struct, that of a value, the name of the value, how many numbers.
ATTRIBUTES = {
    "FLOAT": ("FloatAttribute", "value"), "INT": ("IntAttribute", "value"), "BOOLEAN": ("BoolAttribute", "value"), "FLOAT_VECTOR": ("FloatVectorAttribute", "vector"),
    "FLOAT2": ("Float2Attribute", "vector"), "FLOAT_COLOR": ("FloatColorAttribute", "color"), "BYTE_COLOR": ("ByteColorAttribute", "color"),
    "QUATERNION": ("QuaternionAttribute", "value"), "INT8": ("ByteIntAttribute", "value"), "INT16_2D": ("Short2Attribute", "value"), "INT32_2D": ("Int2Attribute", "value"),
    "FLOAT4X4": ("Float4x4Attribute", "value"), "STRING": ("StringAttribute", "value"), "FLOAT4": ("Float4Attribute", "value"),
}


def place(obj):
    """The list and the number of an element: `vertices[5]`."""
    name, _, i = obj._path.rpartition("[")
    return name, int(i[:-1])


def column(n, name, attr):
    kind, width, data = call("mesh.column", n, name, attr)
    if kind == "s":
        return data
    v = memoryview(data).cast(CODES[kind]).tolist()
    return [bool(x) for x in v] if kind == "?" else v


def packed(values, prop_type):
    """Values for the program: the letter of their kind and a buffer."""
    if hasattr(values, "dtype"):
        import numpy
        kind = {"FLOAT": "f", "INT": "i", "ENUM": "i", "BOOLEAN": "?"}[prop_type]
        return kind, memoryview(numpy.ascontiguousarray(values, dtype={"f": "f4", "i": "i4", "?": "i1"}[kind]).reshape(-1)).cast("B")
    if prop_type == "FLOAT":
        return "f", memoryview(array("f", values))
    if prop_type == "BOOLEAN":
        return "?", memoryview(array("b", [1 if x else 0 for x in values]))
    return "i", memoryview(array("i", values))


class Elements(CollectionSource):
    def __init__(self, name, type_name):
        self.name = name
        self.type_name = type_name

    def count(self, obj):
        return call("mesh.count", obj._id, self.name)

    def item(self, obj, i):
        return make(class_of(struct(self.type_name)), obj._id, "%s[%d]" % (self.name, i))

    def names(self, obj):
        return None

    def column(self, obj, attr):
        if self.name == "polygons" and attr == "vertices":
            return column(obj._id, "loops", "vertex_index")
        return column(obj._id, self.name, attr)

    def set_column(self, obj, attr, seq):
        name = self.name
        if name == "polygons" and attr == "vertices":
            name, attr = "loops", "vertex_index"
        call("mesh.set", obj._id, name, attr, 0, *packed(seq, "INT" if name == "loops" else struct(self.type_name).find(attr).type))
        return True

    def size(self, obj, attr):
        """How many numbers there are, when that is not the same for each item."""
        return call("mesh.count", obj._id, "loops") if self.name == "polygons" and attr == "vertices" else None


for _n, _t in LISTS.items():
    sources["Mesh." + _n] = Elements(_n, _t)


def element_getter(type_name, prop):
    name = prop.identifier

    def plain(obj):
        list_name, i = place(obj)
        return call("mesh.item", obj._id, list_name, i, name)

    def read(obj):
        return to_python(obj, prop, plain(obj))

    def write(obj, v):
        list_name, i = place(obj)
        call("mesh.set", obj._id, list_name, name, i, *packed(v if isinstance(v, list) else [v], prop.type))
    key = type_name + "." + name
    if getattr(prop, "is_array", False):
        raw_getters[key] = plain
    getters[key] = read
    if not prop.is_readonly:
        setters[key] = write


for _n, _t in LISTS.items():
    for _p in struct(_t).load().values():
        if _p.type in ("FLOAT", "INT", "BOOLEAN") and (_t, _p.identifier) not in (("MeshVertex", "bevel_weight"), ("MeshLoopTriangle", "split_normals"), ("MeshLoop", "tangent"), ("MeshLoop", "bitangent"), ("MeshLoop", "bitangent_sign")):
            element_getter(_t, _p)


@getter("MeshPolygon.vertices")
def polygon_vertices(self):
    from .rna import bpy_prop_array
    v = raw_getters["MeshPolygon.vertices"](self)
    return bpy_prop_array(self, struct("MeshPolygon").find("vertices"), v, 0, (len(v),))


@function("MeshPolygon.flip")
def flip_polygon(self):
    _, i = place(self)
    start, n = self.loop_start, self.loop_total
    v = column(self._id, "loops", "vertex_index")
    v[start:start + n] = [v[start]] + v[start + 1:start + n][::-1]
    call("mesh.set", self._id, "loops", "vertex_index", 0, *packed(v, "INT"))
    call("mesh.update", self._id, True)


sources["MeshVertex.groups"] = CollectionSource(
    lambda v: len(call("mesh.weights", v._id, place(v)[1])), lambda v, i: weight(v, i), None)


def weight(v, i):
    return make(class_of(struct("VertexGroupElement")), v._id, "%s.groups[%d]" % (v._path, i))


def weight_place(self):
    v, _, i = self._path.rpartition(".groups[")
    return int(v.rpartition("[")[2][:-1]), int(i[:-1])


@getter("VertexGroupElement.group")
def weight_group(self):
    v, i = weight_place(self)
    return call("mesh.weights", self._id, v)[i][0]


@getter("VertexGroupElement.weight")
def weight_value(self):
    v, i = weight_place(self)
    return call("mesh.weights", self._id, v)[i][1]


@setter("VertexGroupElement.weight")
def set_weight_value(self, value):
    v, i = weight_place(self)
    call("mesh.set_weights", self._id, call("mesh.weights", self._id, v)[i][0], [v], value, "REPLACE")


# Adding and removing

for _n, _s in (("vertices", "MeshVertices"), ("edges", "MeshEdges"), ("loops", "MeshLoops"), ("polygons", "MeshPolygons")):
    function(_s + ".add")(lambda self, count, name=_n: grow(self, name, count))


def grow(self, name, count):
    if count < 0:
        raise RuntimeError("Error: Vertices count must be positive\n")
    if count:
        call("mesh.add", self._obj._id, name, count)


@getter("MeshPolygons.active")
def active_polygon(self):
    return call("doc.get", self._obj._id, "active_face")


setter("MeshPolygons.active")(lambda self, v: call("doc.set_raw", self._obj._id, "active_face", v))


@function("Mesh.update")
def update(self, calc_edges=False, calc_edges_loose=False):
    call("mesh.update", self._id, bool(calc_edges))


@function("Mesh.calc_loop_triangles", "Mesh.calc_smooth_groups", "Mesh.free_tangents", "Mesh.count_selected_items", "Mesh.shade_auto_smooth")
def calc_nothing(self, *args):
    return None


@function("Mesh.clear_geometry")
def clear_geometry(self):
    call("mesh.clear", self._id)


@function("Mesh.validate")
def validate(self, verbose=False, clean_customdata=True):
    return call("mesh.validate", self._id)


@function("Mesh.validate_material_indices")
def validate_material_indices(self):
    n = max(len(self.materials), 1)
    v = column(self._id, "polygons", "material_index")
    new = [min(x, n - 1) for x in v]
    if new == v:
        return False
    call("mesh.set", self._id, "polygons", "material_index", 0, *packed(new, "INT"))
    return True


@function("Mesh.transform")
def transform(self, matrix, shape_keys=False):
    call("mesh.transform", self._id, [matrix[r * 4 + c] for c in range(4) for r in range(4)])


@function("Mesh.flip_normals")
def flip_normals(self):
    call("mesh.flip", self._id)


@function("Mesh.unit_test_compare")
def compare(self, mesh=None, threshold=7.1526e-06):
    a, b = self, mesh
    for name in ("vertices", "edges", "loops", "polygons"):
        if len(getattr(a, name)) != len(getattr(b, name)):
            return {"vertices": "Number of vertices don't match", "edges": "Number of edges don't match", "loops": "Number of loops don't match", "polygons": "Number of faces don't match"}[name]
    x, y = column(a._id, "vertices", "co"), column(b._id, "vertices", "co")
    if any(abs(p - q) > threshold for p, q in zip(x, y)):
        return "Vertex Coordinates mismatch"
    if column(a._id, "loops", "vertex_index") != column(b._id, "loops", "vertex_index"):
        return "Face topologies don't match"
    return "Same"


@function("Mesh.normals_split_custom_set", "Mesh.normals_split_custom_set_from_vertices")
def custom_normals(self, normals):
    raise NotImplementedError("custom normals are not in this port of Blender yet")


@getter("Mesh.has_custom_normals")
def has_custom_normals(self):
    return any(a[0] == "custom_normal" for a in call("mesh.attributes", self._id))


@getter("Mesh.is_editmode")
def is_editmode(self):
    return any(u.bl_rna.identifier == "Object" and u.mode == "EDIT" for u in call("doc.users", self._id))


@getter("Mesh.total_vert_sel", "Mesh.total_edge_sel", "Mesh.total_face_sel")
def total(self):
    return 0


for _n, _list in (("total_vert_sel", "vertices"), ("total_edge_sel", "edges"), ("total_face_sel", "polygons")):
    getter("Mesh." + _n)(lambda self, name=_list: sum(column(self._id, name, "select")))


@getter("Mesh.normals_domain")
def normals_domain(self):
    flat = column(self._id, "polygons", "use_smooth")
    if not flat:
        return "POINT"
    sharp = any(column(self._id, "edges", "use_edge_sharp")) or self.has_custom_normals
    if not sharp and all(flat):
        return "POINT"
    return "FACE" if not any(flat) and not self.has_custom_normals else "CORNER"


class Normals(CollectionSource):
    """`mesh.vertex_normals` and the others: a list of vectors."""

    def __init__(self, list_name, attr="normal"):
        self.list_name = list_name
        self.attr = attr

    def count(self, obj):
        return call("mesh.count", obj._id, self.list_name)

    def item(self, obj, i):
        return make(class_of(struct("MeshNormalValue")), obj._id, "%s[%d]" % (self.list_name, i))

    def names(self, obj):
        return None

    def column(self, obj, attr):
        return column(obj._id, self.list_name, self.attr)


sources["Mesh.vertex_normals"] = Normals("vertices")
sources["Mesh.polygon_normals"] = Normals("polygons")
sources["Mesh.corner_normals"] = Normals("loops")


@getter("MeshNormalValue.vector")
def normal_value(self):
    name, i = place(self)
    return to_python(self, struct("MeshNormalValue").find("vector"), column(self._id, name, "normal")[i * 3:i * 3 + 3], False)


# Attributes

def listed(n):
    return call("mesh.attributes", n)


def is_uv(a):
    return a[1] == "FLOAT2" and a[2] == "CORNER" and not a[0].startswith(".")


def is_color(a):
    return a[1] in ("BYTE_COLOR", "FLOAT_COLOR") and a[2] in ("POINT", "CORNER")


def attribute(n, name, type):
    s = ATTRIBUTES[type][0]
    return make(class_of(struct(s if s else "Attribute")), n, "attributes" + quoted(name))


def attribute_name(self):
    path = self._path
    return path[path.index('["') + 2:path.index('"]')].replace('\\"', '"').replace("\\\\", "\\")


#: What Blender lists first: the arrays that are attributes there and lists of their own here.
BUILT_IN = (("position", "FLOAT_VECTOR", "POINT", "vertices", "co"), (".edge_verts", "INT32_2D", "EDGE", "edges", "vertices"),
            (".corner_vert", "INT", "CORNER", "loops", "vertex_index"), (".corner_edge", "INT", "CORNER", "loops", "edge_index"))


def every(n):
    own = [(name, type, domain, call("mesh.count", n, list_name)) for name, type, domain, list_name, _ in BUILT_IN]
    return own + [a for a in listed(n) if a[0] not in (b[0] for b in BUILT_IN) and not a[0].startswith(".shape_key.")]


class Attributes(CollectionSource):
    def __init__(self, keep, wrap):
        self.keep = keep
        self.wrap = wrap

    def _list(self, obj):
        return [a for a in every(obj._id) if self.keep(a)]

    def count(self, obj):
        return len(self._list(obj))

    def item(self, obj, i):
        return self.wrap(obj._id, self._list(obj)[i])

    def names(self, obj):
        return [a[0] for a in self._list(obj)]


sources["Mesh.attributes"] = Attributes(lambda a: True, lambda n, a: attribute(n, a[0], a[1]))
sources["Mesh.color_attributes"] = Attributes(is_color, lambda n, a: attribute(n, a[0], a[1]))
sources["Mesh.uv_layers"] = Attributes(is_uv, lambda n, a: make(class_of(struct("MeshUVLoopLayer")), n, "uv_layers" + quoted(a[0])))


def info(self):
    name = attribute_name(self)
    for a in every(self._id):
        if a[0] == name:
            return a
    raise ReferenceError("StructRNA of type %s has been removed" % type(self).__name__)


getter("Attribute.name", "MeshUVLoopLayer.name")(lambda self: info(self)[0])
getter("Attribute.data_type")(lambda self: info(self)[1])
getter("Attribute.domain")(lambda self: info(self)[2])
getter("Attribute.is_internal")(lambda self: info(self)[0].startswith("."))
getter("Attribute.is_required")(lambda self: info(self)[0] in [b[0] for b in BUILT_IN])
getter("Attribute.storage_type")(lambda self: "ARRAY")


@setter("Attribute.name", "MeshUVLoopLayer.name")
def rename_attribute(self, value):
    old = attribute_name(self)
    call("mesh.attribute_rename", self._id, old, value)
    for key in ("active_uv", "render_uv", "active_color", "render_color", "active_attribute"):
        if call("doc.get", self._id, key) == old:
            call("doc.set_raw", self._id, key, value)
    self._path = self._path.partition("[")[0] + quoted(value)


class Values(CollectionSource):
    """The values of an attribute: `mesh.attributes["x"].data`."""

    def __init__(self, type_name, attr):
        self.type_name = type_name
        self.attr = attr

    def where(self, obj):
        name = attribute_name(obj)
        for b in BUILT_IN:
            if b[0] == name:
                return b[3], b[4]
        return name, None

    def count(self, obj):
        return call("mesh.count", obj._id, self.where(obj)[0])

    def item(self, obj, i):
        return make(class_of(struct(self.type_name)), obj._id, "%s.data[%d]" % (obj._path, i))

    def names(self, obj):
        return None

    def column(self, obj, attr):
        name, own = self.where(obj)
        return column(obj._id, name, own or attr)

    def set_column(self, obj, attr, seq):
        name, own = self.where(obj)
        p = struct(self.type_name).find(attr)
        call("mesh.set", obj._id, name, own or attr, 0, *(("s", list(seq)) if p.type == "STRING" else packed(seq, p.type)))
        return True


def value_property(type_name, prop):
    name = prop.identifier

    def where(obj):
        n = attribute_name(obj)
        i = int(obj._path.rpartition("[")[2][:-1])
        for b in BUILT_IN:
            if b[0] == n:
                return b[3], b[4], i
        return n, name, i

    def plain(obj):
        list_name, attr, i = where(obj)
        return call("mesh.item", obj._id, list_name, i, attr)

    def write(obj, v):
        list_name, attr, i = where(obj)
        call("mesh.set", obj._id, list_name, attr, i, *(("s", [v]) if prop.type == "STRING" else packed(v if isinstance(v, list) else [v], prop.type)))
    key = type_name + "." + name
    if getattr(prop, "is_array", False):
        raw_getters[key] = plain
    getters[key] = lambda obj: to_python(obj, prop, plain(obj))
    setters[key] = write


for _type, (_s, _v) in ATTRIBUTES.items():
    _value = struct(_s).find("data").fixed_type
    sources[_s + ".data"] = Values(_value.identifier, _v)
    for _p in _value.load().values():
        value_property(_value.identifier, _p)

sources["MeshUVLoopLayer.data"] = Values("MeshUVLoop", "uv")
sources["MeshUVLoopLayer.uv"] = Values("Float2AttributeValue", "vector")
for _p in struct("MeshUVLoop").load().values():
    if _p.identifier == "uv":
        value_property("MeshUVLoop", _p)


# UV maps

def active_name(n, key, keep):
    name = call("doc.get", n, key)
    names = [a[0] for a in listed(n) if keep(a)]
    return name if name in names else names[0] if names else ""


@getter("MeshUVLoopLayer.active")
def uv_active(self):
    return active_name(self._id, "active_uv", is_uv) == attribute_name(self)


@setter("MeshUVLoopLayer.active")
def set_uv_active(self, v):
    if v:
        call("doc.set_raw", self._id, "active_uv", attribute_name(self))


@getter("MeshUVLoopLayer.active_render")
def uv_render(self):
    return (call("doc.get", self._id, "render_uv") or active_name(self._id, "active_uv", is_uv)) == attribute_name(self)


@setter("MeshUVLoopLayer.active_render")
def set_uv_render(self, v):
    if v:
        call("doc.set_raw", self._id, "render_uv", attribute_name(self))


@function("UVLoopLayers.new")
def new_uv(self, name="UVMap", do_init=True):
    n = self._obj._id
    made = call("mesh.attribute_add", n, name, "FLOAT2", "CORNER")
    loops = call("mesh.count", n, "loops")
    old = active_name(n, "active_uv", is_uv) if len(self) > 1 else ""
    if do_init:
        if old and old != made:
            values = column(n, old, "uv")
        else:
            # Each face covers the whole picture, or a circle in it.
            from math import cos, pi, sin
            values = []
            total = column(n, "polygons", "loop_total")
            for k in total:
                if k == 3 or k == 4:
                    values.extend([0.0, 0.0, 1.0, 0.0, 1.0, 1.0, 0.0, 1.0][:2 * k])
                else:
                    for i in range(k):
                        a = i * 2 * pi / k
                        values.extend((sin(a) * 0.5 + 0.5, cos(a) * 0.5 + 0.5))
        if loops:
            call("mesh.set", n, made, "uv", 0, *packed(values, "FLOAT"))
    if len(self) == 1:
        call("doc.set_raw", n, "active_uv", made)
    return self[made]


@function("UVLoopLayers.remove")
def remove_uv(self, layer):
    call("mesh.attribute_remove", self._obj._id, attribute_name(layer))


@getter("UVLoopLayers.active")
def active_uv(self):
    name = active_name(self._obj._id, "active_uv", is_uv)
    return self[name] if name else None


setter("UVLoopLayers.active")(lambda self, v: call("doc.set_raw", self._obj._id, "active_uv", attribute_name(v) if v else ""))


@getter("UVLoopLayers.active_index")
def active_uv_index(self):
    return max(self.find(active_name(self._obj._id, "active_uv", is_uv)), 0)


@setter("UVLoopLayers.active_index")
def set_active_uv_index(self, i):
    names = self.keys()
    if 0 <= i < len(names):
        call("doc.set_raw", self._obj._id, "active_uv", names[i])


# Attribute functions

@function("AttributeGroupMesh.new")
def new_attribute(self, name, type, domain):
    n = self._obj._id
    return attribute(n, call("mesh.attribute_add", n, name or "Attribute", type, domain), type)


@function("AttributeGroupMesh.remove")
def remove_attribute(self, attribute):
    name = attribute_name(attribute)
    if name in [b[0] for b in BUILT_IN]:
        raise RuntimeError("Error: Attribute is not part of this geometry\n")
    call("mesh.attribute_remove", self._obj._id, name)


@getter("AttributeGroupMesh.active")
def active_attribute(self):
    name = call("doc.get", self._obj._id, "active_attribute")
    return self.get(name)


@setter("AttributeGroupMesh.active")
def set_active_attribute(self, v):
    call("doc.set_raw", self._obj._id, "active_attribute", v.name if v else "")


def color_names(self):
    return [a[0] for a in listed(self._obj._id) if is_color(a)]


@getter("AttributeGroupMesh.active_color")
def active_color(self):
    return self.get(call("doc.get", self._obj._id, "active_color"))


setter("AttributeGroupMesh.active_color")(lambda self, v: call("doc.set_raw", self._obj._id, "active_color", v.name if v else ""))
getter("AttributeGroupMesh.active_color_name")(lambda self: call("doc.get", self._obj._id, "active_color"))
setter("AttributeGroupMesh.active_color_name")(lambda self, v: call("doc.set_raw", self._obj._id, "active_color", v))
getter("AttributeGroupMesh.active_color_index")(lambda self: (color_names(self) + [""]).index(call("doc.get", self._obj._id, "active_color")) if call("doc.get", self._obj._id, "active_color") in color_names(self) else -1)


@setter("AttributeGroupMesh.active_color_index")
def set_active_color_index(self, i):
    names = color_names(self)
    if 0 <= i < len(names):
        call("doc.set_raw", self._obj._id, "active_color", names[i])


@getter("AttributeGroupMesh.active_index")
def active_index(self):
    return self.find(call("doc.get", self._obj._id, "active_attribute"))


@setter("AttributeGroupMesh.active_index")
def set_active_index(self, i):
    names = self.keys()
    if 0 <= i < len(names):
        call("doc.set_raw", self._obj._id, "active_attribute", names[i])


# Vertex groups, which belong to the object in Blender and to its mesh here.

def groups_data(ob):
    data = call("doc.get", ob._id, "data")
    if data is None or data.bl_rna.identifier not in ("Mesh", "Lattice"):
        return None
    return data


def group_list(ob):
    data = groups_data(ob)
    return [] if data is None else call("doc.get", data._id, "vertex_groups")


sources["Object.vertex_groups"] = CollectionSource(
    lambda ob: len(group_list(ob)), lambda ob, i: make(class_of(struct("VertexGroup")), ob._id, "vertex_groups" + quoted(group_list(ob)[i]["name"])),
    lambda ob: [g["name"] for g in group_list(ob)])


def group_index(self):
    name = attribute_name(self)
    for i, g in enumerate(group_list(block(self))):
        if g["name"] == name:
            return i
    raise ReferenceError("StructRNA of type VertexGroup has been removed")


def block(self):
    from .rna import block_of
    return block_of(self._id)


getter("VertexGroup.index")(group_index)
getter("VertexGroup.name")(attribute_name)
getter("VertexGroup.lock_weight")(lambda self: group_list(block(self))[group_index(self)]["lock_weight"])


@setter("VertexGroup.lock_weight")
def set_lock(self, v):
    call("doc.set_raw", groups_data(block(self))._id, "vertex_groups[%d].lock_weight" % group_index(self), v)


@setter("VertexGroup.name")
def rename_group(self, value):
    from .objects import unique_name
    ob, i = block(self), group_index(self)
    new = unique_name(value, [g["name"] for k, g in enumerate(group_list(ob)) if k != i])
    call("doc.set_raw", groups_data(ob)._id, "vertex_groups[%d].name" % i, new)
    self._path = "vertex_groups" + quoted(new)


@function("VertexGroups.new")
def new_group(self, name="Group"):
    from .objects import unique_name
    ob = self._obj
    data = groups_data(ob)
    if data is None:
        raise RuntimeError("Error: Cannot add vertex groups to this object\n" )
    name = unique_name(name, self.keys())
    call("doc.set_raw", data._id, "vertex_groups", group_list(ob) + [{"name": name, "lock_weight": False}])
    _active_group[ob._id] = name
    return self[name]


_active_group = {}


@function("VertexGroups.remove")
def remove_group(self, group):
    call("mesh.group_remove", groups_data(self._obj)._id, group_index(group))


@function("VertexGroups.clear")
def clear_groups(self):
    while len(self):
        call("mesh.group_remove", groups_data(self._obj)._id, len(self) - 1)


@getter("VertexGroups.active")
def active_group(self):
    if not len(self):
        return None
    return self.get(_active_group.get(self._obj._id, ""), None) or self[0]


setter("VertexGroups.active")(lambda self, v: _active_group.__setitem__(self._obj._id, v.name if v else ""))
getter("VertexGroups.active_index")(lambda self: max(self.find(_active_group.get(self._obj._id, "")), 0) if len(self) else -1)
setter("VertexGroups.active_index")(lambda self, v: _active_group.__setitem__(self._obj._id, self.keys()[v]) if 0 <= v < len(self) else None)


@function("VertexGroup.add")
def group_add(self, index, weight, type):
    call("mesh.set_weights", groups_data(block(self))._id, group_index(self), list(index), weight, type)


@function("VertexGroup.remove")
def group_remove(self, index):
    call("mesh.set_weights", groups_data(block(self))._id, group_index(self), list(index), 0.0, "REMOVE")


@function("VertexGroup.weight")
def group_weight(self, index):
    i = group_index(self)
    for g, w in call("mesh.weights", groups_data(block(self))._id, index):
        if g == i:
            return w
    raise RuntimeError("Error: Vertex not in group\n")


