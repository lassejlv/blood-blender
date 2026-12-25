# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/intern/bpy_rna.cc and bpy_rna_array.cc.
"""Objects that stand for data in the document. None of them holds a value: each has the number of
its data-block and the path from there, and asks the program. When the data is gone, the program
says so, and that becomes a ReferenceError."""
import math
from weakref import WeakValueDictionary

from _blood import call, hooks
from mathutils import Color, Euler, Matrix, Quaternion, Vector
from mathutils._base import Base as MathBase, single
from mathutils import _color, _euler, _matrix, _quaternion, _vector

from . import schema
from .schema import struct

FLT_MAX = 3.4028234663852886e+38
MISSING = object()
#: What the property system stores in another way, or not at all: functions by "Type.property".
getters = {}
setters = {}
functions = {}
#: Name of the class -> the class, as `bpy.types` has them.
classes = {}
#: Classes of `_bpy_types.py`, which add methods to the ones made here.
external = {}
#: What else a class needs once it is made: functions by the name of the type.
prepared = {}


def getter(*names):
    def add(f):
        for n in names:
            getters[n] = f
        return f
    return add


def setter(*names):
    def add(f):
        for n in names:
            setters[n] = f
        return f
    return add


def function(*names):
    def add(f):
        for n in names:
            functions[n] = f
        return f
    return add


def step(path, name):
    return path + "." + name if path else name


def quoted(name):
    return '["%s"]' % name.replace("\\", "\\\\").replace('"', '\\"')


# Types

class PropertyDeferred:
    """What a function of `bpy.props` answers: a property that waits for its class."""
    __slots__ = ("function", "keywords")

    def __init__(self, function, keywords):
        self.function = function
        self.keywords = keywords

    def __repr__(self):
        return "<_PropertyDeferred, %r, %r>" % (self.function, self.keywords)


PropertyDeferred.__name__ = PropertyDeferred.__qualname__ = "_PropertyDeferred"


class bpy_struct_meta_idprop(type):
    """The class of the types that scripts can add properties to: `Object.my_value = IntProperty()`."""

    def __setattr__(cls, name, value):
        if isinstance(value, PropertyDeferred):
            from .properties import define_on
            define_on(cls, name, value)
        else:
            type.__setattr__(cls, name, value)

    def __delattr__(cls, name):
        d = cls.__dict__.get(name)
        if isinstance(d, Slot) and d.prop.is_runtime:
            cls.__dict__["bl_rna"].own.pop(name, None)
        type.__delattr__(cls, name)


class Slot:
    """A property of a type on its class."""
    __slots__ = ("prop", "read", "write", "owner")

    def __init__(self, prop, owner):
        self.prop = prop
        self.owner = owner
        key = owner.identifier + "." + prop.identifier
        self.read = getters.get(key)
        self.write = setters.get(key)

    def __get__(self, obj, cls=None):
        if obj is None:
            raise AttributeError("type object '%s' has no attribute '%s'" % (cls.__name__, self.prop.identifier))
        return self.read(obj) if self.read is not None else get(obj, self.prop)

    def __set__(self, obj, value):
        prop = self.prop
        if prop.is_readonly and self.write is None and self.owner.identifier != "PropertyGroup" or prop.type == "COLLECTION" and not prop.is_runtime:
            raise AttributeError('bpy_struct: attribute "%s" from "%s" is read-only' % (prop.identifier, obj.bl_rna.identifier))
        put(obj, prop, value, "bpy_struct: item.attr = val:", self.write)

    def __delete__(self, obj):
        raise AttributeError("bpy_struct: del not supported")


class Method:
    """A function of a type on its class."""
    __slots__ = ("rna", "run", "owner")

    def __init__(self, rna, owner):
        self.rna = rna
        self.owner = owner
        self.run = functions.get(owner.identifier + "." + rna.identifier)

    def __get__(self, obj, cls=None):
        return BoundFunction(self, obj, cls)

    def __set__(self, obj, value):
        raise AttributeError('bpy_struct: attribute "%s" from "%s" is read-only' % (self.rna.identifier, obj.bl_rna.identifier))


class FUNCTION:
    """What Blender's messages call the owner of an argument."""
    identifier = "Function"


class BoundFunction:
    """A function of the program, ready to be called."""
    __slots__ = ("_m", "_self", "_cls")

    def __init__(self, method, obj, cls):
        self._m = method
        self._self = obj
        self._cls = cls

    @property
    def __name__(self):
        return self._m.rna.identifier

    @property
    def __doc__(self):
        return self._m.rna.description

    def __repr__(self):
        return "<bpy_func %s.%s()>" % (self._m.owner.identifier, self._m.rna.identifier)

    def __call__(self, *args, **kw):
        m = self._m
        name = m.owner.identifier + "." + m.rna.identifier
        inputs = [p for p in m.rna.parameters if not p.is_output]
        if len(args) + len(kw) > len(inputs):
            raise TypeError("%s(): takes at most %d arguments, got %d" % (name, len(inputs), len(args) + len(kw)))
        values = []
        for i, p in enumerate(inputs):
            if i < len(args):
                if p.identifier in kw:
                    raise TypeError("%s(): argument \"%s\" given twice" % (name, p.identifier))
                v = args[i]
            elif p.identifier in kw:
                v = kw.pop(p.identifier)
            elif p.is_required:
                raise TypeError('%s(): required parameter "%s" not specified' % (name, p.identifier))
            else:
                values.append(p.start())
                continue
            if isinstance(v, bpy_struct):
                alive(v)
            values.append(checked(v, p, "%s(): error with %s \"%s\" - " % (name, "argument %d," % (i + 1) if i < len(args) else "keyword argument", p.identifier), FUNCTION))
        if kw:
            raise TypeError("%s(): was called with invalid keyword argument(s) (%s), expected (%s)" % (
                name, ", ".join(kw), ", ".join(p.identifier for p in inputs)))
        if m.run is None:
            raise NotImplementedError("%s() is not in this port of Blender yet" % name)
        if not m.rna.use_self:
            return m.run(self._cls, *values)
        return m.run(self._self, *values)


BoundFunction.__name__ = BoundFunction.__qualname__ = "bpy_func"


class bpy_struct:
    """Built-in base class for all classes in bpy.types."""
    __slots__ = ("_id", "_path", "_data", "__weakref__")
    __module__ = "bpy_types"

    def __new__(cls, *args):
        if len(args) == 1 and isinstance(args[0], bpy_struct):
            # `super().__init__(...)` of a registered class, and `Panel(other)`.
            self = object.__new__(cls)
            self._id, self._path, self._data = args[0]._id, args[0]._path, args[0]._data
            return self
        if len(args) == 1 and cls is not bpy_struct or args and not isinstance(args[0], bpy_struct) and len(args) == 1:
            raise TypeError("bpy_struct.__new__(struct): struct type '%s' is not a subtype of bpy_struct" % type(args[0]).__name__)
        if args or cls is bpy_struct or cls.__module__ in ("bpy.types", "_bpy_types", "bpy_types"):
            raise TypeError("bpy_struct.__new__(struct): expected a single argument")
        self = object.__new__(cls)
        self._id, self._path, self._data = 0, "", {}
        return self

    def __init__(self, *args):
        pass

    def __eq__(self, other):
        if not isinstance(other, bpy_struct):
            return NotImplemented
        if self._data is not None or other._data is not None:
            return self is other or self._data is other._data
        return self._id == other._id and self._path == other._path

    def __ne__(self, other):
        r = self.__eq__(other)
        return r if r is NotImplemented else not r

    def __hash__(self):
        return hash((self._id, self._path)) if self._data is None else id(self._data)

    def __bool__(self):
        return True

    def __setattr__(self, name, value):
        try:
            object.__setattr__(self, name, value)
        except AttributeError as e:
            if "no __dict__" not in str(e):
                raise
            raise AttributeError("'%s' object has no attribute '%s'" % (type(self).__name__, name)) from None

    def __str__(self):
        s = self.bl_rna
        try:
            alive(self)
        except ReferenceError:
            return "<bpy_struct, %s invalid>" % type(self).__name__
        name = name_of(self)
        return "<bpy_struct, %s%s at 0x%012x>" % (s.identifier, "" if name is None else '("%s")' % name, self.as_pointer())

    def __repr__(self):
        if self._path.startswith("@"):
            from .kept import text
            return text(self)
        if self.bl_rna.identifier in ("KeyConfig", "KeyMap", "KeyMapItem"):
            return "bpy.data.window_managers['WinMan']...%s" % self.bl_rna.identifier
        if self._data is not None and is_operator(self.bl_rna):
            return "bpy.data.window_managers['WinMan']...%s" % self.bl_rna.identifier
        if not self._id:
            return str(self)
        try:
            alive(self)
        except ReferenceError:
            return str(self)
        if self._path.startswith("shape_keys"):
            from .keys import text
            return text(self)
        block = block_of(self._id)
        if block.is_embedded_data:
            from .data import embedded
            text = repr(embedded()[self._id]) + ".node_tree"
            return text + "." + self._path if self._path and self.bl_rna.identifier != "FCurve" else text
        text = "bpy.data.%s[%r]" % (plural_of(self._id), block.name)
        if self.bl_rna.identifier in ("Keyframe", "KeyingSetPath", "TimelineMarker", "Driver", "DriverVariable", "DriverTarget") or self._path.startswith("animation_data.drivers"):
            return text + "..." + self.bl_rna.identifier
        if self.bl_rna.identifier == "NodeLink":
            return text
        if self._path and self.bl_rna.pathless:
            return text + "..." + self.bl_rna.identifier
        return text + "." + public_path(self) if self._path else text

    # Custom properties.

    def _bag(self):
        """The custom properties, as a dictionary to read."""
        if self._data is not None:
            if is_group(self.bl_rna):
                from .properties import as_custom
                return {k: as_custom(self, self.bl_rna.find(k), v) for k, v in self._data.items() if v != []}
            return self._data.get("custom", {})
        if not supports_custom(self.bl_rna):
            raise TypeError("this type doesn't support IDProperties")
        if self._path:
            return extra(self).get("custom", {})
        return {k: v for k, v in call("doc.custom", self._id).items() if not k.startswith("rna:")}

    def __getitem__(self, key):
        if not isinstance(key, str):
            raise TypeError("bpy_struct[key]: only strings are allowed as keys of ID properties")
        if not supports_custom(self.bl_rna):
            raise TypeError("this type doesn't support IDProperties")
        bag = self._bag()
        if key not in bag:
            raise KeyError('bpy_struct[key]: key "%s" not found' % key)
        from .idprop import wrap
        return wrap(self, (key,), bag[key])

    def __setitem__(self, key, value):
        if not isinstance(key, str):
            raise KeyError("invalid id-property key, expected a string, not a %s" % type_name(key))
        if not supports_custom(self.bl_rna):
            raise TypeError("bpy_struct[key] = val: id properties not supported for this type")
        if len(key.encode()) > 63:
            raise KeyError("the length of IDProperty names is limited to 63 characters")
        from .idprop import plain
        self._store(key, plain(value, key))

    def _store(self, key, value):
        if self._data is not None and is_group(self.bl_rna):
            from .properties import changed, from_custom
            p = self.bl_rna.find(key)
            if value is None:
                self._data.pop(key, None)
            else:
                self._data[key] = value if p is None else from_custom(p, value)
            if self._id:
                changed(self)
            return
        if self._data is not None:
            bag = self._data.setdefault("custom", {})
        elif self._path:
            bag = extra(self).setdefault("custom", {})
        else:
            call("doc.set_custom", self._id, key, value)
            return
        if value is None:
            bag.pop(key, None)
        else:
            bag[key] = value

    def __delitem__(self, key):
        if key not in self._bag():
            raise KeyError("property not found in group")
        self._store(key, None)

    def __contains__(self, key):
        if not isinstance(key, str):
            raise TypeError("bpy_struct.__contains__: expected a string")
        return key in self._bag()

    def __iter__(self):
        raise TypeError("'%s' object is not iterable" % type(self).__name__)

    def _custom(self, name):
        if not supports_custom(self.bl_rna):
            raise TypeError("bpy_struct.%s(): this type doesn't support IDProperties" % name)
        return self.id_properties_ensure()

    def keys(self):
        """Returns the keys of this objects custom properties."""
        return self._custom("keys").keys()

    def values(self):
        return self._custom("values").values()

    def items(self):
        return self._custom("items").items()

    def get(self, key, default=None, /):
        if not isinstance(key, str):
            raise TypeError("get() argument 1 must be str, not %s" % type_name(key))
        return self[key] if key in self._bag() else default

    def pop(self, key, default=MISSING, /):
        if key not in self._bag():
            if default is MISSING:
                raise KeyError("key not found")
            return default
        value = self[key]
        if hasattr(value, "to_dict"):
            value = value.to_dict()
        elif hasattr(value, "to_list"):
            value = value.to_list()
        self._store(key, None)
        return value

    def id_properties_ensure(self):
        from .idprop import Group
        return Group(self, ())

    def id_properties_clear(self):
        for k in list(self._bag()):
            self._store(k, None)

    def id_properties_ui(self, key, /):
        from .idprop import UIManager
        if key not in self._bag():
            raise KeyError("Property not found in IDProperty group")
        return UIManager(self, key)

    # Properties by name.

    def _property(self, name, what):
        p = self.bl_rna.find(name)
        if p is None:
            raise TypeError('%s.%s("%s") not found' % (self.bl_rna.identifier, what, name))
        return p

    def is_property_set(self, property, /, *, ghost=True):
        p = self._property(property, "is_property_set")
        if self._data is not None:
            return property in self._data
        if p.is_runtime:
            return "rna:" + property in call("doc.custom", self._id) if not self._path else property in extra(self)
        return True

    def property_unset(self, property, /):
        p = self._property(property, "property_unset")
        if self._data is not None:
            self._data.pop(property, None)
        elif p.is_runtime:
            from .properties import _live
            _live.pop((self._id, property), None)
            self._store("rna:" + property, None) if not self._path else extra(self).pop(property, None)
        elif p.type not in ("POINTER", "COLLECTION"):
            setattr(self, property, p.start())

    def is_property_hidden(self, property, /):
        return self._property(property, "is_property_hidden").is_hidden

    def is_property_readonly(self, property, /):
        return self._property(property, "is_property_readonly").is_readonly

    def is_property_overridable_library(self, property, /):
        return self._property(property, "is_property_overridable_library").is_overridable

    def property_overridable_library_set(self, property, overridable, /):
        return False

    def path_resolve(self, path, coerce=True, /):
        """Returns the property from the path, raise an exception when not found."""
        return resolve(self, path, coerce)

    def path_from_id(self, property="", index=-1, /):
        """Returns the data path from the ID to this object (string)."""
        if self._data is not None and not self._id or self.bl_rna.pathless:
            raise ValueError("%s.path_from_id() does not support path creation for this type" % self.bl_rna.identifier)
        path = public_path(self)
        if property:
            if self.bl_rna.find(property) is None:
                raise AttributeError('%s.path_from_id("%s") not found' % (self.bl_rna.identifier, property))
            path = step(path, property)
            if index >= 0:
                path += "[%d]" % index
        return path

    def path_from_module(self, property="", index=-1, /):
        return repr(block_of(self._id)) + ("." + self.path_from_id(property, index) if self._path or property else "")

    def type_recast(self):
        return from_path(self._id, self._path, self.bl_rna.nested or self.bl_rna) if self._data is None else self

    @classmethod
    def bl_rna_get_subclass_py(cls, id, default=None, /):
        def walk(c):
            for s in c.__subclasses__():
                if getattr(s, "bl_idname", s.__name__) == id or s.__name__ == id:
                    return s
                r = walk(s)
                if r is not None:
                    return r
        found = walk(cls)
        return default if found is None else found

    @classmethod
    def bl_rna_get_subclass(cls, id, default=None, /):
        found = cls.bl_rna_get_subclass_py(id)
        if found is None and schema.has(id):
            found = class_of(struct(id))
        return default if found is None else found.bl_rna

    def rna_ancestors(self):
        out, path = [], self._path
        if self._id and path:
            out.append(block_of(self._id))
        return out

    def as_pointer(self):
        """Returns the memory address which holds a pointer to Blender's internal data."""
        # There is no address: a number that is the same for the same data.
        n = self._id * 0x10000 + (hash(self._path) & 0xffff if self._path else 0) if self._data is None else id(self._data)
        return n & 0x7fffffffffff or 1

    @property
    def id_data(self):
        """The ID data-block this data belongs to."""
        if self._path.startswith("shape_keys"):
            return make(class_of(struct("Key")), self._id, "shape_keys")
        if self._data is not None and is_operator(self.bl_rna):
            from .context import window_manager
            return window_manager()
        if self._path.startswith("@"):
            from .kept import owner
            return owner(self)
        return block_of(self._id) if self._id else None

    @property
    def rna_type(self):
        return self.bl_rna

    @property
    def _context(self):
        return None

    def __dir__(self):
        out = set(getattr(self, "__dict__", ()))
        out.update(vars(type(self)))
        out.update(f.identifier for f in self.bl_rna.functions if not f.is_registered)
        out.update(p.identifier for p in self.bl_rna.properties)
        return sorted(out - OURS)


bpy_struct.bl_rna = None

# Data-blocks

#: The type, its collection in bpy.data, and the kind of data-block in pkg/core.
BLOCKS = [
    ("Scene", "scenes", "SCENE"), ("Collection", "collections", "COLLECTION"), ("Object", "objects", "OBJECT"),
    ("Mesh", "meshes", "MESH"), ("Curve", "curves", "CURVE"), ("Light", "lights", "LIGHT"), ("Camera", "cameras", "CAMERA"),
    ("Material", "materials", "MATERIAL"), ("World", "worlds", "WORLD"), ("NodeTree", "node_groups", "NODE_TREE"),
    ("Armature", "armatures", "ARMATURE"), ("Lattice", "lattices", "LATTICE"), ("MetaBall", "metaballs", "META_BALL"),
    ("Speaker", "speakers", "SPEAKER"), ("LightProbe", "lightprobes", "LIGHT_PROBE"), ("Volume", "volumes", "VOLUME"),
    ("PointCloud", "pointclouds", "POINT_CLOUD"), ("Curves", "hair_curves", "CURVES"), ("GreasePencil", "grease_pencils", "GREASE_PENCIL"),
    ("Image", "images", "IMAGE"), ("VectorFont", "fonts", "FONT"), ("Sound", "sounds", "SOUND"), ("Action", "actions", "ACTION"),
    ("Library", "libraries", "LIBRARY"), ("MovieClip", "movieclips", "MOVIE_CLIP"),
]
KIND_OF = {t: k for t, _, k in BLOCKS}
PLURALS = {p: (t, k) for t, p, k in BLOCKS}


def kind_index(n):
    return (n >> 32) - 1


def plural_of(n):
    return BLOCKS[kind_index(n)][1]


def block_of(n):
    """The object for a data-block."""
    name = BLOCKS[kind_index(n)][0]
    if name in schema.REFINE:
        name = refined(name, n, "")
    cls = classes.get(name) or class_of(struct(name))
    self = blocks.get(n)
    if type(self) is not cls:
        self = object.__new__(cls)
        self._id, self._path, self._data = n, "", None
        blocks[n] = self
    return self


#: The objects that scripts hold for data-blocks: the same data-block is the same object.
blocks = WeakValueDictionary()


def refined(name, n, path):
    """Which of the types based on `name` the data has: a SubsurfModifier, a SunLight."""
    table = schema.REFINE.get(name)
    if table is None:
        return name
    key = {"Curve": "kind", "NodeTree": "kind"}.get(name, "type")
    try:
        return table.get(call("doc.get", n, step(path, key)), name)
    except AttributeError:
        return name


def alive(obj):
    if obj._data is None and obj._id:
        if not call("doc.has", obj._id):
            raise ReferenceError("StructRNA of type %s has been removed" % type(obj).__name__)
        if obj._path and "[" in obj._path and ".at[" not in obj._path and not obj._path.startswith('animation_data.drivers["') and obj._path.partition("[")[0].partition(".")[0] not in VIRTUAL:
            try:
                call("doc.len", obj._id, obj._path)
            except (AttributeError, IndexError):
                raise ReferenceError("StructRNA of type %s has been removed" % type(obj).__name__) from None


#: Lists that the property system stores as columns of numbers.
VIRTUAL = {"vertices", "edges", "loops", "polygons", "uv_layers", "attributes", "vertex_colors", "loop_triangles", "color_attributes", "shape_keys", "layers", "slots"}


def name_of(obj):
    p = obj.bl_rna.name_property
    if p is None:
        return None
    try:
        v = getattr(obj, p.identifier)
    except Exception:
        return None
    return v if isinstance(v, str) else None


def make(cls, n, path, data=None):
    self = object.__new__(cls)
    self._id, self._path, self._data = n, path, data
    return self


def from_path(n, path, s):
    """The object for a struct inside a data-block."""
    name = refined(s.identifier, n, path)
    if name == "Node":
        name = call("doc.get", n, step(path, "bl_idname"))
        if not schema.has(name):
            name = "Node"
    elif name == "NodeSocket":
        name = socket_type(n, path)
    elif name == "Constraint":
        name = refined("Constraint", n, path)
    return make(class_of(struct(name)), n, path)


def socket_type(n, path):
    return "NodeSocket"


#: What only this port has on a class.
OURS = {"_call", "_can", "_given", "_lifted", "_registered", "_key"}


def is_operator(s):
    return any(a.identifier in ("OperatorProperties", "Operator") for a in s.ancestors())


def is_group(s):
    """Whether custom and registered properties are in one place, as in a PropertyGroup."""
    return any(a.identifier in ("PropertyGroup", "OperatorProperties") for a in s.ancestors())


def supports_custom(s):
    for a in s.ancestors():
        if a.identifier in ("ID", "PropertyGroup", "Bone", "PoseBone", "EditBone", "Node", "NodeSocket", "Strip", "BoneCollection", "ViewLayer", "OperatorProperties", "NodesModifier", "TimelineMarker", "AddonPreferences", "AssetMetaData"):
            return True
    return False


# What the document has no place for but scripts may add to anything: properties that they register
# on a struct inside a data-block, and custom properties there. They last as long as the program.
_extra = {}


def extra(obj):
    return _extra.setdefault((obj._id, obj._path), {})


def public_path(obj):
    if obj._path.startswith("shape_keys"):
        from .keys import inner
        return inner(obj)
    f = PUBLIC.get(obj.bl_rna.identifier)
    return f(obj) if f else obj._path


#: Types whose path in Blender is not the one in pkg/core.
PUBLIC = {}
#: Types that the property system of pkg/core does not know.
UNSTORED = set()


# Classes

def class_of(s):
    """The class of a type, made when it is first needed."""
    cls = s.py_class
    if cls is not None:
        return cls
    name = s.identifier
    if name in classes:
        return classes[name]
    cls = external.get(name)
    if cls is None:
        base = class_of(s.base) if s.base is not None else bpy_struct
        meta = bpy_struct_meta_idprop if s.base is None and (s.is_id or name in ("PropertyGroup", "ViewLayer", "NodeTree", "View3DShading")) else type(base)
        cls = meta(name, (base,), {"__slots__": (), "__module__": "bpy.types"})
    install(cls, s)
    classes[name] = cls
    return cls


def install(cls, s):
    """Puts the properties and functions of a type on its class."""
    s.py_class = cls
    type.__setattr__(cls, "bl_rna", s)
    for p in s.load().values():
        type.__setattr__(cls, p.identifier, Slot(p, s))
    for f in s.own_functions.values():
        if not f.is_registered:
            type.__setattr__(cls, f.identifier, Method(f, s))
    if s.identifier in prepared:
        prepared[s.identifier](cls)


# Reading

def get(obj, prop):
    name = prop.identifier
    kind = prop.type
    if prop.is_runtime:
        from .properties import read
        return read(obj, prop)
    data = obj._data
    if data is not None:
        v = data.get(name, MISSING)
        if kind == "COLLECTION":
            if obj.bl_rna.identifier + "." + name in sources:
                return bpy_prop_collection(obj, prop)
            if v is MISSING:
                v = data[name] = []
            return bpy_prop_collection(obj, prop, v)
        if v is MISSING:
            if kind == "POINTER" and prop.is_nested and prop.is_live:
                v = data[name] = {} if not isinstance(data, Unported) else _extra.setdefault((obj._id, step(obj._path, name)), Unported(data.name + "." + name))
            else:
                v = prop.start()
                if isinstance(v, list):
                    data[name] = v
        if kind == "POINTER":
            return make(typed(prop, v), obj._id, step(obj._path, name), v) if isinstance(v, dict) else v
        return to_python(obj, prop, v)
    path = step(obj._path, name)
    if kind == "COLLECTION":
        if obj._id and not call("doc.has", obj._id):
            raise ReferenceError("StructRNA of type %s has been removed" % type(obj).__name__)
        return bpy_prop_collection(obj, prop)
    try:
        if obj.bl_rna.identifier in UNSTORED:
            raise AttributeError(path)
        v = call("doc.get", obj._id, path)
    except (IndexError, ReferenceError):
        raise ReferenceError("StructRNA of type %s has been removed" % type(obj).__name__) from None
    except AttributeError:
        # Not in the property system of this port: what a script put there, or what Blender starts with.
        if (obj._id, path) in _kept:
            v = _kept[obj._id, path]
            return v if kind == "POINTER" else to_python(obj, prop, v, False)
        if kind == "POINTER":
            if prop.is_nested and prop.is_live:
                return make(class_of(prop.fixed_type), obj._id, path, _extra.setdefault((obj._id, path), Unported(obj.bl_rna.identifier + "." + name)))
            return None
        return to_python(obj, prop, prop.start(), False)
    if kind == "POINTER":
        if v is None or isinstance(v, bpy_struct):
            return v
        return from_path(obj._id, path, prop.fixed_type)
    return to_python(obj, prop, v)


def typed(prop, v):
    """The class for plain data: its own type when it has one, such as the kind of a space."""
    return class_of(struct(v["rna:type"]) if type(v) is dict and "rna:type" in v else prop.fixed_type)


#: What scripts gave to properties that this port does not have, by data-block and path.
_kept = {}
_told = set()


def tell(name):
    """Says once that a property does nothing here."""
    if name not in _told:
        _told.add(name)
        import sys
        print("Warning: %s is not in this port of Blender yet: the value is kept while the program runs, and changes nothing" % name, file=sys.stderr)


class Unported(dict):
    """Settings that this port does not have. They read as Blender's defaults. What a script sets is kept while the
    program runs."""
    __slots__ = ("name",)

    def __init__(self, name):
        self.name = name

    def setdefault(self, key, value=None):
        return value


ROTATION_ORDERS = {n: i for i, n in enumerate(_euler.ORDERS)}


class Wrapped:
    """Connects a vector to the property it was read from."""
    __slots__ = ("owner", "prop")

    def __init__(self, owner, prop):
        self.owner = owner
        self.prop = prop

    def read(self, v):
        try:
            new = raw(self.owner, self.prop)
        except ReferenceError:
            return False
        v._v = [float(x) for x in new] if not v._is_matrix else transposed(new, v._cols)
        return True

    def write(self, v):
        if self.prop.is_readonly:
            raise AttributeError('bpy_prop "%s.%s" is read-only' % (self.owner.bl_rna.identifier, self.prop.identifier))
        values = v._v if not v._is_matrix else flat_rows(v)
        write = setters.get(self.owner.bl_rna.identifier + "." + self.prop.identifier) or type(self.owner).__dict__.get(self.prop.identifier, self).write
        store(self.owner, self.prop, clamp(values, self.prop), find_writer(self.owner, self.prop))
        return True


def find_writer(obj, prop):
    for c in type(obj).__mro__:
        s = c.__dict__.get(prop.identifier)
        if isinstance(s, Slot):
            return s.write
    return None


def find_reader(obj, prop):
    for c in type(obj).__mro__:
        s = c.__dict__.get(prop.identifier)
        if isinstance(s, Slot):
            return s.read
    return None


def flat(v):
    if v and isinstance(v[0], (list, tuple)):
        return [y for x in v for y in flat(x)]
    return v


def raw(obj, prop):
    """The numbers of an array property as they are now."""
    if prop.is_runtime:
        from .properties import raw_value
        return raw_value(obj, prop)
    if obj._data is not None:
        return obj._data.get(prop.identifier) or prop.start()
    f = raw_getters.get(obj.bl_rna.identifier + "." + prop.identifier) or raw_getters.get(slot_owner(obj, prop) + "." + prop.identifier)
    if f:
        return f(obj)
    try:
        return flat(call("doc.get", obj._id, step(obj._path, prop.identifier)))
    except IndexError:
        raise ReferenceError from None


def slot_owner(obj, prop):
    for c in type(obj).__mro__:
        s = c.__dict__.get(prop.identifier)
        if isinstance(s, Slot):
            return s.owner.identifier
    return ""


#: Array properties that are calculated: functions that answer plain numbers, matrices by rows.
raw_getters = {}


def raw_getter(*names):
    def add(f):
        for n in names:
            raw_getters[n] = f
            getters[n] = lambda obj, n=n.partition(".")[2]: to_python(obj, obj.bl_rna.find(n), f(obj))
        return f
    return add


def transposed(rows, n):
    """The numbers of a matrix column after column."""
    return [float(rows[r * n + c]) for c in range(n) for r in range(n)]


def flat_rows(m):
    n = m._rows
    return [m._v[c * n + r] for r in range(n) for c in range(n)]


VECTORS = {"TRANSLATION", "DIRECTION", "VELOCITY", "ACCELERATION", "XYZ", "XYZ_LENGTH", "COORDINATES"}


def to_python(obj, prop, v, connected=True):
    """The object that scripts get for the plain value of a property."""
    kind = prop.type
    if kind == "FLOAT":
        if prop.is_array:
            v = flat(v)
            n = prop.array_length or len(v)
            sub = prop.subtype
            made = None
            if sub in VECTORS and 2 <= n <= 4:
                made = _vector.make([float(x) for x in v])
            elif sub == "MATRIX" and n in (9, 16):
                k = 3 if n == 9 else 4
                made = _matrix.make(transposed(v, k), k, k)
            elif sub in ("EULER", "QUATERNION") and n in (3, 4):
                if n == 3:
                    order = getattr(obj, "rotation_mode", "XYZ") if obj is not None and obj.bl_rna.find("rotation_mode") else "XYZ"
                    made = _euler.make([float(x) for x in v], ROTATION_ORDERS.get(order, 0))
                else:
                    made = _quaternion.make([float(x) for x in v])
            elif sub in ("COLOR", "COLOR_GAMMA") and n == 3:
                made = _color.make([float(x) for x in v])
            if made is not None:
                if connected and obj is not None:
                    made._cb = Wrapped(obj, prop)
                return made
            return bpy_prop_array(obj, prop, v if not connected else None)
        return float(v)
    if kind in ("INT", "BOOLEAN") and prop.is_array:
        return bpy_prop_array(obj, prop, v if not connected else None)
    if kind == "ENUM" and prop.is_enum_flag:
        return set(v) if v is not None else set()
    return v


# Writing

def type_name(v):
    return type(v).__name__


def clamp(values, prop):
    lo, hi = prop.slider or (prop.hard_min, prop.hard_max)
    if prop.type == "INT":
        return [min(max(x, lo), hi) for x in values]
    if lo > -FLT_MAX or hi < FLT_MAX:
        return [min(max(x, lo), hi) for x in values]
    return values


def scalar(value, prop, prefix, owner):
    """One number or text, or an exception with Blender's words."""
    kind = prop.type
    where = "%s %s.%s" % (prefix, owner.identifier, prop.identifier)
    if kind == "FLOAT":
        if isinstance(value, str):
            raise TypeError("%s expected a float type, not %s" % (where, type_name(value)))
        try:
            return float(value)
        except (TypeError, ValueError):
            raise TypeError("%s expected a float type, not %s" % (where, type_name(value))) from None
    if kind == "BOOLEAN":
        if prop.is_output:
            return bool(value)
        try:
            n = value.__index__()
        except AttributeError:
            n = -1
        if n not in (0, 1):
            raise TypeError("%s expected True/False or 0/1, not %s" % (where, type_name(value)))
        return bool(n)
    if kind == "INT":
        try:
            n = value.__index__()
        except AttributeError:
            raise TypeError("%s expected an int type, not %s" % (where, type_name(value))) from None
        if not -0x80000000 <= n <= 0x7fffffff:
            raise ValueError("%s value not in 'int' range ((-0x7fffffff - 1), 0x7fffffff)" % where)
        return n
    raise TypeError(where)


def count(value):
    """How many numbers a nested sequence holds; -1 when it is not even."""
    if isinstance(value, str) or not hasattr(value, "__len__"):
        return 1
    if isinstance(value, MathBase) and not value._is_matrix:
        return len(value)
    return sum(count(x) for x in value)


def leaves(value, depth):
    if isinstance(value, MathBase):
        return [x for r in value for x in r] if value._is_matrix else list(value)
    if depth <= 1:
        return list(value)
    out = []
    for x in value:
        if hasattr(x, "__len__") and not isinstance(x, str):
            out.extend(leaves(x, depth - 1))
        else:
            out.append(x)
    return out


def engines():
    """The render engines that scripts registered."""
    from .register import found
    return ["BLENDER_WORKBENCH"] + [key for kind, key in found if kind == "RenderEngine"]


def checked(value, prop, prefix, owner):
    """A value from a script as plain data that fits the property, or an exception."""
    kind = prop.type
    where = "%s %s.%s" % (prefix, owner.identifier, prop.identifier)
    if kind in ("FLOAT", "INT", "BOOLEAN"):
        if not prop.is_array:
            v = scalar(value, prop, prefix, owner)
            return v if kind == "BOOLEAN" else clamp([v], prop)[0]
        word = {"FLOAT": "float", "INT": "int", "BOOLEAN": "boolean"}[kind]
        if not hasattr(value, "__len__") and not hasattr(value, "__iter__"):
            raise TypeError(prefix)
        if not hasattr(value, "__len__"):
            value = list(value)
        # An argument of any length says that it has one item.
        n = prop.array_length if owner is not FUNCTION or prop.array_length > 1 else 0
        dims = [d for d in prop.array_dimensions if d]
        if len(dims) > 1:
            for x in value:
                if not hasattr(x, "__len__"):
                    raise TypeError("%s expected a sequence of %s, not %s" % (prefix, word, type_name(x)))
        items = leaves(value, len(dims))
        if n and len(dims) > 1 and len(value) != dims[0] and len(value) != n:
            raise ValueError("%s sequences of dimension 0 should contain %d items, not %d" % (prefix, dims[0], len(value)))
        out = []
        if isinstance(value, str):
            raise TypeError("%s expected sequence items of type %s, not str" % (prefix, word))
        if n and len(items) != n:
            if len(dims) == 1:
                raise ValueError("%s sequences of dimension 0 should contain %d items, not %d" % (prefix, n, len(items)))
            raise ValueError("%s sequence must have %d items total, not %d" % (prefix, n, len(items)))
        for x in items:
            try:
                if kind == "BOOLEAN" and not isinstance(x, bool) and not type(x).__name__.startswith("bool"):
                    raise TypeError
                out.append(scalar(x, prop, prefix, owner))
            except (TypeError, ValueError):
                raise TypeError("%s expected sequence items of type %s, not %s" % (prefix, word, type_name(x))) from None
        return out if kind == "BOOLEAN" else clamp(out, prop)
    if kind == "STRING":
        if value is None:
            if prop.is_never_none:
                raise TypeError("%s doesn't support None from string types" % where)
            return ""
        if isinstance(value, bytes) and prop.subtype in ("FILE_PATH", "DIR_PATH", "FILE_NAME", "BYTE_STRING"):
            return value.decode("utf-8", "surrogateescape")
        if not isinstance(value, str):
            raise TypeError("%s expected a string type, not %s" % (where, type_name(value)))
        return value
    if kind == "ENUM":
        names = [i.identifier for i in prop.enum_items]
        if names == ["DEFAULT"] and isinstance(value, str):
            # A list that depends on what it is asked for. The function itself looks at the value.
            return value
        if prop.identifier == "engine" and owner.identifier == "RenderSettings":
            names += [e for e in engines() if e not in names]
        if prop.is_enum_flag:
            if not isinstance(value, (set, frozenset)):
                raise TypeError("%s, %s.%s expected a set, not a %s" % (prefix, owner.identifier, prop.identifier, type_name(value)))
            for x in value:
                if not isinstance(x, str):
                    raise TypeError("%s expected a string, not %s" % (prefix, type_name(x)))
                if names and x not in names:
                    raise ValueError("%s: '%s' not found in (%s)" % (prefix, x, ", ".join("'%s'" % n for n in names)))
            return set(value)
        if not isinstance(value, str):
            raise TypeError("%s expected a string enum, not %s" % (prefix, type_name(value)))
        if names and value not in names:
            raise TypeError("%s enum \"%s\" not found in (%s)" % (prefix, value, ", ".join("'%s'" % n for n in names)))
        return value
    if kind == "POINTER":
        s = prop.fixed_type
        if value is None:
            if prop.is_never_none:
                raise TypeError("%s does not support a 'None' assignment %s type" % (where, s.identifier))
            return None
        if not isinstance(value, bpy_struct) or s.identifier not in (a.identifier for a in value.bl_rna.ancestors()) and s.identifier != "AnyType":
            raise TypeError("%s expected a %s type, not %s" % (where, s.identifier, type_name(value)))
        return value
    if isinstance(value, (list, tuple)):
        return value
    raise TypeError("%s expected a sequence for an RNA collection, not %s" % (where, type_name(value)))


def put(obj, prop, value, prefix, write=None):
    if prop.is_runtime:
        from .properties import assign
        assign(obj, prop, value, prefix)
        return
    v = checked(value, prop, prefix, obj.bl_rna)
    if prop.type == "POINTER" and v is not None and v == obj and obj._data is None:
        raise TypeError("%s %s.%s ID type does not support assignment to itself" % (prefix, slot_owner(obj, prop), prop.identifier))
    store(obj, prop, v, write)


def store(obj, prop, v, write=None):
    if prop.is_runtime:
        from .properties import store_raw
        store_raw(obj, prop, v)
        return
    if write is not None:
        write(obj, v)
        return
    name = prop.identifier
    if obj._data is not None:
        if isinstance(obj._data, Unported) and (flat(v) != flat(prop.start()) if isinstance(v, list) else v != prop.start()):
            tell(obj._data.name + "." + name)
        if obj._path.startswith("@") and "." not in obj._path and (name == "name" or name == "type" and obj.bl_rna.base.identifier == "Texture"):
            from . import kept
            (kept.rename if name == "name" else kept.retype)(obj, v)
            return
        if prop.type == "FLOAT" and obj._path.startswith("@"):
            # Blender keeps them with single precision.
            v = single(v) if isinstance(v, list) else single([v])[0]
        obj._data[name] = v
        return
    if prop.type == "FLOAT" and prop.is_array and prop.subtype == "MATRIX" and prop.array_length in (9, 16):
        k = 3 if prop.array_length == 9 else 4
        v = [v[i:i + k] for i in range(0, k * k, k)]
    try:
        if obj.bl_rna.identifier in UNSTORED:
            raise AttributeError(name)
        call("doc.set", obj._id, step(obj._path, name), v)
    except IndexError:
        raise ReferenceError("StructRNA of type %s has been removed" % type(obj).__name__) from None
    except AttributeError as e:
        start = prop.start()
        if (single(flat(v)) == single(flat(start)) if prop.type == "FLOAT" and prop.is_array else v == start) and "no such property" in str(e):
            _kept.pop((obj._id, step(obj._path, name)), None)
            return
        if "no such property" not in str(e):
            raise
        tell("%s.%s" % (obj.bl_rna.identifier, name))
        _kept[obj._id, step(obj._path, name)] = v


# Arrays

class bpy_prop_array:
    """An array of numbers or switches that belongs to a property."""
    __slots__ = ("_obj", "_prop", "_fixed", "_from", "_dims")

    def __init__(self, obj, prop, fixed=None, start=0, dims=None):
        self._obj = obj
        self._prop = prop
        self._fixed = fixed
        self._from = start
        self._dims = dims or tuple(d for d in prop.array_dimensions if d) or (prop.array_length,)

    def _size(self):
        n = 1
        for d in self._dims:
            n *= d
        return n

    def _all(self):
        v = flat(self._fixed if self._fixed is not None else raw(self._obj, self._prop))
        return v if not self._from and len(self._dims) == 1 and self._dims[0] in (0, len(v)) else v[self._from:self._from + self._size()]

    def _convert(self, x):
        return bool(x) if self._prop.type == "BOOLEAN" else x

    def __len__(self):
        return self._dims[0] or len(self._all())

    def __getitem__(self, i):
        if isinstance(i, slice):
            if i.step not in (None, 1):
                raise TypeError("bpy_prop_array[slice]: slice steps not supported")
            if len(self._dims) > 1:
                return tuple(self[k] for k in range(*i.indices(len(self))))
            return tuple(self._convert(x) for x in self._all()[i])
        if not hasattr(i, "__index__"):
            raise AttributeError("bpy_prop_array[key]: invalid key, key must be an int")
        n = len(self)
        k = i.__index__()
        at = k + n if k < 0 else k
        if not 0 <= at < n:
            raise IndexError("bpy_prop_array[index]: index %d out of range" % k)
        if len(self._dims) > 1:
            inner = self._size() // n
            return bpy_prop_array(self._obj, self._prop, self._fixed, self._from + at * inner, self._dims[1:])
        return self._convert(self._all()[at])

    def __setitem__(self, i, value):
        prop, obj = self._prop, self._obj
        whole = list(flat(raw(obj, prop)))
        prefix = "bpy_prop_array[index] = value:" if not isinstance(i, slice) else "bpy_prop_array[slice] = value:"
        if prop.is_readonly:
            raise AttributeError('bpy_prop "%s.%s" is read-only' % (obj.bl_rna.identifier, prop.identifier))
        inner = self._size() // (len(self) or 1)
        if isinstance(i, slice):
            at = range(*i.indices(len(self)))
            items = leaves(value, len(self._dims))
            if len(items) != len(at) * inner:
                raise ValueError("bpy_prop_array[slice] = value: re-sizing bpy_struct arrays isn't supported")
        else:
            n = len(self)
            k = i + n if i < 0 else i
            if not 0 <= k < n:
                raise IndexError("bpy_prop_array[index] = value: index out of range")
            at, items = [k], leaves(value, len(self._dims) - 1) if len(self._dims) > 1 else [value]
        items = [scalar(x, prop, prefix, obj.bl_rna) for x in items]
        for j, k in enumerate(at):
            whole[self._from + k * inner:self._from + (k + 1) * inner] = items[j * inner:(j + 1) * inner]
        store(obj, prop, whole if prop.type == "BOOLEAN" else clamp(whole, prop), find_writer(obj, prop))

    def __iter__(self):
        return iter([self[i] for i in range(len(self))] if len(self._dims) > 1 else [self._convert(x) for x in self._all()])

    def __contains__(self, x):
        return x in list(self)

    def __eq__(self, other):
        if not isinstance(other, bpy_prop_array):
            return NotImplemented
        return self._obj == other._obj and self._prop is other._prop and self._from == other._from

    def __hash__(self):
        return hash((self._obj, self._prop.identifier, self._from))

    def __repr__(self):
        if self._obj is None or self._obj._data is not None:
            return "<bpy_%s[%d], %s.%s>" % (self._prop.type.lower(), len(self), self._obj.bl_rna.identifier if self._obj is not None else "", self._prop.identifier)
        r = repr(self._obj)
        return "%s.%s" % (r, self._prop.identifier)

    def __str__(self):
        return "<bpy_%s[%d], %s.%s>" % (self._prop.type.lower(), len(self), self._obj.bl_rna.identifier if self._obj is not None else "", self._prop.identifier)

    def foreach_get(self, seq, /):
        fill(seq, self._all(), "foreach_get")

    def foreach_set(self, seq, /):
        v = list(seq)
        if len(v) != self._size():
            raise TypeError("expected sequence size %d, got %d" % (self._size(), len(v)))
        store(self._obj, self._prop, v, find_writer(self._obj, self._prop))

    @property
    def id_data(self):
        return self._obj.id_data

    @property
    def data(self):
        return self._obj

    @property
    def rna_type(self):
        return self._prop

    def path_from_id(self):
        return self._obj.path_from_id(self._prop.identifier)

    def update(self):
        pass


def fill(seq, values, name):
    """Puts the values into a list or a buffer that a script gave."""
    if not hasattr(seq, "__setitem__") or not hasattr(seq, "__len__"):
        raise TypeError("%s(..) expected second argument to be a sequence or buffer, not a %s" % (name, type_name(seq)))
    if len(seq) != len(values):
        raise TypeError("expected sequence size %d, got %d" % (len(values), len(seq)))
    seq[:] = values


# Collections

class bpy_prop_collection:
    """A list of structs that belongs to a property. Items are found by place, and by name when they
    have one."""
    __slots__ = ("_obj", "_prop", "_items", "__weakref__")

    def __new__(cls, obj, prop, items=None):
        s = prop.srna
        if s is not None:
            made = collection_classes.get(s.identifier)
            if made is None:
                made = collection_classes[s.identifier] = collection_class(s)
            cls = made
        elif prop.is_runtime:
            cls = bpy_prop_collection_idprop
        return object.__new__(cls)

    def __init__(self, obj, prop, items=None):
        self._obj = obj
        self._prop = prop
        # Plain dictionaries, for what is not in the document.
        self._items = items

    def _source(self):
        key = self._obj.bl_rna.identifier + "." + self._prop.identifier
        return sources.get(key) or sources.get(slot_owner(self._obj, self._prop) + "." + self._prop.identifier)

    def _path(self):
        return step(self._obj._path, self._prop.identifier)

    def __len__(self):
        if self._items is not None:
            return len(self._items)
        source = self._source()
        if source is not None:
            return source.count(self._obj)
        try:
            return call("doc.len", self._obj._id, self._path())
        except IndexError:
            raise ReferenceError("StructRNA of type %s has been removed" % type(self._obj).__name__) from None
        except AttributeError:
            return 0

    def __bool__(self):
        return len(self) > 0

    def _at(self, i):
        """The item at a place that exists."""
        if self._items is not None:
            v = self._items[i]
            return make(typed(self._prop, v), self._obj._id, "%s[%d]" % (self._path(), i), v) if type(v) is dict else v
        source = self._source()
        if source is not None:
            return source.item(self._obj, i)
        path = "%s[%d]" % (self._path(), i)
        s = self._prop.fixed_type
        if s.is_id:
            return call("doc.get", self._obj._id, path)
        if s.name_id:
            try:
                name = call("doc.get", self._obj._id, step(path, s.name_id))
            except AttributeError:
                name = ""
            # A name that several items have finds the first one, so those go by their place.
            if name and unique(self._obj._id, self._path(), s.name_id, name):
                path = self._path() + quoted(name)
        return from_path(self._obj._id, path, s)

    def _names(self):
        s = self._prop.fixed_type
        if self._items is None and self._source() is not None:
            names = self._source().names(self._obj)
            if names is not None:
                return names
        if s.name_property is None and not s.is_id:
            return None
        if self._items is not None:
            key = s.name_id or "name"
            return [v.get(key, "") if type(v) is dict else getattr(v, key) for v in self._items]
        if s.is_id:
            return [x.name if x is not None else "" for x in self]
        try:
            return call("doc.column", self._obj._id, self._path(), s.name_id)
        except AttributeError:
            return []

    def _key_error(self, key):
        return KeyError('bpy_prop_collection[key]: key "%s" not found' % key)

    def __getitem__(self, key):
        if isinstance(key, str):
            i = bpy_prop_collection.find(self, key)
            if i < 0:
                if self._prop.fixed_type.name_property is None:
                    raise TypeError("bpy_prop_collection[key]: %s.%s does not support string lookups" % (self._obj.bl_rna.identifier, self._prop.identifier))
                raise self._key_error(key)
            return self._at(i)
        if isinstance(key, slice):
            if key.step not in (None, 1):
                raise TypeError("bpy_prop_collection[slice]: slice steps not supported")
            return [self._at(i) for i in range(*key.indices(len(self)))]
        if isinstance(key, tuple):
            if len(key) != 2:
                raise KeyError("bpy_prop_collection[key, lib]: tuple key must be a pair, not size %d" % len(key))
            name, lib = key
            for x in self:
                if x.name == name and (x.library.filepath if x.library else None) == lib:
                    return x
            raise KeyError("bpy_prop_collection[key, lib]: not found")
        if not hasattr(key, "__index__"):
            raise TypeError("bpy_prop_collection[key]: invalid key, must be a string or an int, not %s" % type_name(key))
        n, i = len(self), key.__index__()
        at = i + n if i < 0 else i
        if not 0 <= at < n:
            raise IndexError("bpy_prop_collection[index]: index %d out of range, size %d" % (i, n))
        return self._at(at)

    def __setitem__(self, key, value):
        raise TypeError("bpy_prop_collection[key] = value: invalid, this collection doesn't support None assignment" if value is None else
                        "bpy_prop_collection[key] = value: invalid, expected a StructRNA type or None, not a %s" % type_name(value))

    def __delitem__(self, key):
        raise TypeError("del bpy_prop_collection[key]: not supported")

    def __iter__(self):
        return iter([self._at(i) for i in range(len(self))])

    def __contains__(self, key):
        if isinstance(key, tuple):
            try:
                self[key]
                return True
            except KeyError:
                return False
        if not isinstance(key, str):
            raise TypeError("bpy_prop_collection.__contains__: expected a string or a tuple of strings")
        return bpy_prop_collection.find(self, key) >= 0

    def __getattr__(self, name):
        raise AttributeError('bpy_prop_collection: attribute "%s" not found' % name)

    def __eq__(self, other):
        if not isinstance(other, bpy_prop_collection):
            return NotImplemented
        return self._obj == other._obj and self._prop is other._prop

    def __hash__(self):
        return hash((self._obj, self._prop.identifier))

    def find(self, key, /):
        names = self._names()
        if names is None:
            return -1
        try:
            return names.index(key)
        except ValueError:
            return -1

    def keys(self):
        return self._names() or []

    def values(self):
        return list(self)

    def items(self):
        names = self._names()
        return [(names[i] if names else i, x) for i, x in enumerate(self)]

    def get(self, key, default=None, /):
        if isinstance(key, tuple):
            return self[key] if key in self else default
        if not isinstance(key, str):
            raise KeyError("bpy_prop_collection.get(key, ...): key must be a string or tuple, not %s" % type_name(key))
        i = bpy_prop_collection.find(self, key)
        return default if i < 0 else self._at(i)

    def foreach_get(self, attr, seq, /):
        """This is a function to give fast access to attributes within a collection."""
        values = self._column(attr, "foreach_get", seq)
        fill_flat(seq, values, "foreach_get")

    def _item_property(self, attr, name):
        source = self._source() if self._items is None else None
        p = (getattr(source, "item_type", None) or self._prop.fixed_type).find(attr)
        if p is None or p.type in ("STRING", "POINTER", "COLLECTION") or p.type == "ENUM" and False:
            raise AttributeError("%s(..) '%s.%s[...]' elements have no attribute '%s'" % (
                name, self._obj.bl_rna.identifier, self._prop.identifier, attr) if p is None else
                "%s(..): attribute does not support foreach method" % name)
        return p

    def _column(self, attr, name, seq):
        p = self._item_property(attr, name)
        source = self._source() if self._items is None else None
        if source is not None and hasattr(source, "column"):
            v = source.column(self._obj, attr)
            if v is not None:
                return v
        out = []
        for x in self:
            v = getattr(x, attr)
            if p.type == "ENUM":
                out.append(p.enum_items[v].value)
            elif p.is_array:
                out.extend(leaves(v, 3))
            else:
                out.append(v)
        return out

    def foreach_set(self, attr, seq, /):
        p = self._item_property(attr, "foreach_set")
        if not hasattr(seq, "__len__"):
            raise TypeError("foreach_set(..) expected second argument to be a sequence or buffer, not a %s" % type_name(seq))
        n, width = len(self), max(p.array_length, 1) if p.type != "ENUM" else 1
        if p.is_readonly:
            raise AttributeError('bpy_prop_collection: attribute "%s" from "%s" is read-only' % (attr, self._prop.fixed_type.identifier))
        source = self._source() if self._items is None else None
        size = seq.size if hasattr(seq, "size") else len(seq)
        needed = source.size(self._obj, attr) if hasattr(source, "size") else None
        if size != (n * width if needed is None else needed):
            raise RuntimeError("internal error setting the array")
        if source is not None and hasattr(source, "set_column") and source.set_column(self._obj, attr, seq):
            return
        seq = seq.reshape(-1).tolist() if hasattr(seq, "reshape") else list(seq)
        for i in range(n):
            v = seq[i * width:(i + 1) * width] if width > 1 or p.type != "ENUM" and p.is_array else seq[i]
            if p.type == "ENUM":
                v = next(e.identifier for e in p.enum_items if e.value == v)
            setattr(self._at(i), attr, v)

    def __repr__(self):
        if self._obj._id:
            return "%r.%s" % (self._obj, self._prop.identifier)
        return str(self)

    def __str__(self):
        return "<bpy_collection[%d], %s>" % (len(self), self._prop.srna.identifier if self._prop.srna else "%s.%s" % (self._obj.bl_rna.identifier, self._prop.identifier))

    @property
    def id_data(self):
        return self._obj.id_data

    @property
    def data(self):
        return self._obj

    @property
    def rna_type(self):
        return self._prop

    @property
    def bl_rna(self):
        if self._prop.srna is None:
            raise AttributeError('bpy_prop_collection: attribute "bl_rna" not found')
        return self._prop.srna

    def path_from_id(self):
        return self._obj.path_from_id(self._prop.identifier)

    def update(self):
        pass


def unique(n, path, key, name):
    return call("doc.column", n, path, key).count(name) == 1


def fill_flat(seq, values, name):
    if hasattr(seq, "reshape") and hasattr(seq, "size"):
        import numpy
        if seq.size != len(values):
            raise RuntimeError("internal error setting the array")
        seq.reshape(-1)[:] = numpy.asarray(values)
        return
    if not hasattr(seq, "__setitem__") or not hasattr(seq, "__len__"):
        raise TypeError("%s(..) expected second argument to be a sequence or buffer, not a %s" % (name, type_name(seq)))
    if len(seq) != len(values):
        raise RuntimeError("internal error setting the array")
    if isinstance(seq, list):
        seq[:] = values
    else:
        from array import array
        if isinstance(seq, array):
            seq[:] = array(seq.typecode, values)
        else:
            memoryview(seq)[:] = array(memoryview(seq).format, values)


class bpy_prop_collection_idprop(bpy_prop_collection):
    """A list that a script registered. It can be changed."""
    __slots__ = ()

    def add(self):
        from .properties import collection_add
        return collection_add(self)

    def remove(self, index, /):
        if not isinstance(index, int):
            raise TypeError("bpy_prop_collection.remove(): expected one int argument")
        items = self._items
        if 0 <= index < len(items):
            del items[index]
            self._changed()

    def clear(self):
        del self._items[:]
        self._changed()

    def move(self, src_index, dst_index, /):
        items = self._items
        if 0 <= src_index < len(items) and 0 <= dst_index < len(items) and src_index != dst_index:
            items.insert(dst_index, items.pop(src_index))
            self._changed()

    def _changed(self):
        from .properties import store_raw
        store_raw(self._obj, self._prop, self._items)


class CollectionSource:
    """A list that the document stores in another way."""

    def __init__(self, count, item, names=None, column=None, set_column=None):
        self.count = count
        self.item = item
        self.names = names or (lambda obj: None)
        if column:
            self.column = column
        if set_column:
            self.set_column = set_column


sources = {}
collection_classes = {}


def collection_class(s):
    """The class of a list with functions and properties of its own, such as `Object.modifiers`."""
    space = {"__slots__": (), "__module__": "bpy.types", "__doc__": s.description}
    for a in s.ancestors():
        for p in a.load().values():
            space.setdefault(p.identifier, CollectionSlot(p, a))
        for f in a.own_functions.values():
            space.setdefault(f.identifier, Method(f, a))
    made = type(s.identifier, (bpy_prop_collection,), space)
    made.__name__ = made.__qualname__ = "bpy_prop_collection"
    return made


class CollectionSlot:
    __slots__ = ("prop", "owner", "read", "write")

    def __init__(self, prop, owner):
        self.prop = prop
        self.owner = owner
        key = owner.identifier + "." + prop.identifier
        self.read = getters.get(key)
        self.write = setters.get(key)

    def __get__(self, obj, cls=None):
        if obj is None:
            return self
        if self.read is None:
            return None if self.prop.type == "POINTER" else to_python(None, self.prop, self.prop.start(), False)
        return self.read(obj)

    def __set__(self, obj, value):
        if self.prop.is_readonly:
            raise AttributeError('bpy_prop_collection: attribute "%s" from "%s" is read-only' % (self.prop.identifier, self.owner.identifier))
        v = checked(value, self.prop, "bpy_prop_collection: item.attr = val:", self.owner)
        if self.write is None:
            raise AttributeError("%s.%s is not in this port of Blender yet, so it cannot be set" % (self.owner.identifier, self.prop.identifier))
        self.write(obj, v)


# Paths

def resolve(obj, path, coerce=True):
    """Follows a path such as `modifiers["Bevel"].width` or `location[0]`."""
    here, at, n = obj, 0, len(path)
    error = ValueError('%s.path_resolve("%s") could not be resolved' % (obj.bl_rna.identifier, path))
    if not path:
        raise error
    while at < n:
        if path[at] == "[":
            quote = path[at + 1:at + 2]
            if quote in ("'", '"') and quote:
                end, key = at + 2, ""
                while end < n and path[end] != quote:
                    if path[end] == "\\" and end + 1 < n:
                        end += 1
                    key += path[end]
                    end += 1
                end += 1
            else:
                end = path.find("]", at)
                if end < 0:
                    raise error
                try:
                    key = int(path[at + 1:end])
                except ValueError:
                    raise error from None
            if path[end:end + 1] != "]":
                raise error
            try:
                here = here[key]
            except IndexError:
                raise ValueError('%s.path_resolve("%s") index out of range' % (obj.bl_rna.identifier, path)) from None
            except (KeyError, TypeError):
                raise error from None
            at = end + 1
            if path[at:at + 1] == ".":
                at += 1
            continue
        end = at
        while end < n and path[end] not in ".[":
            end += 1
        name = path[at:end]
        if isinstance(here, bpy_struct) and here.bl_rna.find(name) is None or not isinstance(here, (bpy_struct, bpy_prop_collection)):
            raise error
        here = getattr(here, name)
        if isinstance(here, MathBase) and path[end:end + 1] == "." and path[end + 1:] in "xyzwrgb" and path[end + 1:]:
            return getattr(here, path[end + 1:])
        at = end + 1 if path[end:end + 1] == "." else end
    return here


# What the C file needs: objects as plain values, and data-blocks for their numbers.

def _plain(o):
    if isinstance(o, bpy_struct):
        if o._data is None and not o._path:
            return o._id
        raise TypeError("%s is not a data-block" % type(o).__name__)
    if isinstance(o, MathBase):
        return [list(r) for r in o] if o._is_matrix else list(o._read())
    if isinstance(o, bpy_prop_array):
        return list(o)
    if hasattr(o, "tolist"):
        return o.tolist()
    if hasattr(o, "to_dict"):
        return o.to_dict()
    if hasattr(o, "to_list"):
        return o.to_list()
    if hasattr(o, "__index__"):
        return [o.__index__()][0:1] and int_list(o)
    raise TypeError("a value of type '%s' cannot be given to the program" % type(o).__name__)


def int_list(o):
    # A bare number would be taken for a data-block.
    return float(o)


hooks(_plain, block_of)
