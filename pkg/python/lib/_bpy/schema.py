# SPDX-License-Identifier: GPL-3.0-or-later
"""What the types of bpy are called and hold: the table that tools/rna.py made from Blender, and
the operators of this program. This is what `bl_rna` shows."""
import json
import lzma
import os

with lzma.open(os.path.join(os.path.dirname(__file__), "rna.json.xz"), "rt", encoding="utf-8") as _f:
    _TABLE = json.load(_f)
_RAW = _TABLE["structs"]
REFINE = _TABLE["refine"]
CONTEXTS = _TABLE["contexts"]
structs = {}


class Named(tuple):
    """A list of things that are found by their identifier too."""
    __slots__ = ()

    def __new__(cls, items):
        return tuple.__new__(cls, items)

    def _index(self, key):
        for i, x in enumerate(self):
            if x.identifier == key:
                return i
        return -1

    def __getitem__(self, key):
        if isinstance(key, str):
            i = self._index(key)
            if i < 0:
                raise KeyError('bpy_prop_collection[key]: key "%s" not found' % key)
            return tuple.__getitem__(self, i)
        return tuple.__getitem__(self, key)

    def __contains__(self, key):
        return self._index(key) >= 0 if isinstance(key, str) else tuple.__contains__(self, key)

    def get(self, key, default=None):
        i = self._index(key)
        return default if i < 0 else tuple.__getitem__(self, i)

    def find(self, key):
        return self._index(key)

    def keys(self):
        return [x.identifier for x in self]

    def values(self):
        return list(self)

    def items(self):
        return [(x.identifier, x) for x in self]


class Meta:
    """What describes types is a struct to scripts too: `_bpy/__init__.py` puts `bpy_struct` in the place of this class."""
    __slots__ = ("_id", "_path", "_data", "__weakref__")
    __hash__ = object.__hash__


class EnumPropertyItem(Meta):
    __slots__ = ("identifier", "name", "description", "icon", "value")

    def __init__(self, item):
        self.identifier, self.name, self.description, self.icon, self.value = item


class Property(Meta):
    """One property of a type, as `bl_rna.properties` shows it."""
    kind = "BOOLEAN"
    #: Limits that depend on the data, and are not the ones that Blender names.
    slider = None
    is_registered = is_registered_optional = is_runtime = is_library_editable = False
    is_overridable = is_path_output = is_skip_preset = is_skip_save = is_argument_optional = False
    is_path_supports_blend_relative = is_path_supports_templates = is_deprecated = False
    icon = "NONE"
    tags = frozenset()
    translation_context = "*"
    deprecated_note = ""
    deprecated_removal_version = deprecated_version = (0, 0, 0)
    srna = None

    def __init__(self, raw):
        self._raw = raw
        self.identifier = raw["id"]
        self.name = raw.get("n", "")
        self.description = raw.get("d", "")
        self.type = raw["t"]
        self.subtype = raw.get("st", "NONE")
        self.unit = raw.get("u", "NONE")
        self.is_readonly = "ro" in raw
        self.is_hidden = "h" in raw
        self.is_required = "r" in raw
        self.is_output = "o" in raw
        self.is_animatable = "an" in raw
        self.is_never_none = "nn" in raw
        self.is_enum_flag = "fl" in raw
        #: Whether the struct it points at is there from the start.
        self.is_live = "live" in raw or "nn" in raw
        n = raw.get("a", 0)
        if self.type in ("BOOLEAN", "INT", "FLOAT"):
            self.array_length = n
            # The length of some depends on the data: `Image.pixels`.
            self.is_array = n > 0 or "da" in raw
            self.array_dimensions = tuple((raw.get("ad") or [n]) + [0] * 3)[:3] if n else (0, 0, 0)
            v = raw.get("v")
            zero = {"BOOLEAN": False, "INT": 0, "FLOAT": 0.0}[self.type]
            if n:
                self.default = v[0] if v else zero
                self.default_array = tuple(v) if v and len(v) == n else (zero,) * n
            else:
                self.default = zero if v is None else v
                self.default_array = ()
            limits = raw.get("l")
            if limits:
                self.hard_min, self.hard_max, self.soft_min, self.soft_max, self.step = (float(x) if isinstance(x, str) else x for x in limits[:5])
                if self.type == "FLOAT":
                    self.precision = limits[5]
        elif self.type == "STRING":
            self.default = raw.get("v") or ""
            self.length_max = raw.get("m", 0)
        elif self.type == "ENUM":
            self._items = None
            if self.is_enum_flag:
                self.default = ""
                self.default_flag = set(raw.get("v") or ())
            else:
                self.default = raw.get("v") or ""
                self.default_flag = set()

    @property
    def enum_items(self):
        if self._items is None:
            if "dyn" in self._raw:
                self._items = Named(EnumPropertyItem((n, n, "", "NONE", i)) for i, n in enumerate(self._raw["dyn"]))
            else:
                self._items = Named(EnumPropertyItem(i) for i in self._raw.get("e", ()))
        return self._items

    @property
    def enum_items_static(self):
        """The choices that do not depend on the situation."""
        return Named(EnumPropertyItem(i) for i in self._raw.get("es", self._raw.get("e", ())))

    enum_items_static_ui = enum_items_static

    @property
    def fixed_type(self):
        return struct(self._raw["f"])

    @property
    def is_nested(self):
        """Whether it holds a struct that belongs to the owner, not another data-block."""
        return not struct(self._raw["f"]).is_id

    def start(self):
        """The value it starts with, as plain data."""
        if "at" in self._raw:
            v = self._raw["at"]
            return list(v) if type(v) is list and self.type != "ENUM" else set(v) if type(v) is list else v
        if self.type in ("BOOLEAN", "INT", "FLOAT"):
            return list(self.default_array) if self.is_array else self.default
        if self.type == "ENUM":
            return set(self.default_flag) if self.is_enum_flag else self.default
        return self.default if self.type == "STRING" else None

    def __repr__(self):
        return '<bpy_struct, %s("%s")>' % (type(self).__name__, self.identifier)


KINDS = {"BOOLEAN": "BoolProperty", "INT": "IntProperty", "FLOAT": "FloatProperty", "STRING": "StringProperty",
         "ENUM": "EnumProperty", "POINTER": "PointerProperty", "COLLECTION": "CollectionProperty"}
CLASSES = {k: type(n, (Property,), {"__module__": "bpy.types"}) for k, n in KINDS.items()}


def make_property(raw):
    p = CLASSES[raw["t"]](raw)
    if raw["t"] == "COLLECTION" and "s" in raw:
        p.srna = struct(raw["s"])
    return p


class Function(Meta):
    """A function of a type, as `bl_rna.functions` shows it."""

    def __init__(self, raw):
        self.identifier = raw["id"]
        self.description = raw.get("d", "")
        self.parameters = Named(make_property(p) for p in raw["p"])
        self.use_self = "c" not in raw
        self.use_self_type = False
        self.is_registered = "reg" in raw
        self.is_registered_optional = "ro" in raw

    def __repr__(self):
        return '<bpy_struct, Function("%s")>' % self.identifier


Property.__module__ = Function.__module__ = EnumPropertyItem.__module__ = "bpy.types"


class Struct(Meta):
    """A type, as `bl_rna` shows it."""
    translation_context = "*"
    property_tags = ()
    py_class = None

    def __init__(self, identifier, raw):
        self.identifier = identifier
        self._raw = raw
        #: Whether Blender knows no path to it.
        self.pathless = "np_" in raw
        self.name = raw.get("n", identifier)
        self.description = raw.get("d", "")
        self.base = struct(raw["b"]) if "b" in raw else None
        self.is_id = identifier == "ID" or self.base is not None and self.base.is_id
        self.own = {}
        self._own_functions = None
        self._loaded = False
        self._merged = None
        self.name_id = raw.get("np") or (self.base.name_id if self.base is not None else None)

    def load(self):
        if not self._loaded:
            self._loaded = True
            for p in self._raw.get("p", ()):
                self.own[p["id"]] = make_property(p)
        return self.own

    def find(self, name):
        s = self
        while s is not None:
            p = s.load().get(name)
            if p is not None:
                return p
            s = s.base
        return None

    @property
    def own_functions(self):
        if self._own_functions is None:
            self._own_functions = {f["id"]: Function(f) for f in self._raw.get("f", ())}
        return self._own_functions

    @property
    def nested(self):
        return struct(self._raw["ne"]) if "ne" in self._raw else None

    @property
    def name_property(self):
        return self.find(self.name_id) if self.name_id else None

    @property
    def properties(self):
        """With what the types it is based on have, also where it has a property of the same name."""
        return Named((list(self.base.properties) if self.base is not None else [RNA_TYPE]) + list(self.load().values()))

    @property
    def functions(self):
        """With what the types it is based on have, also where it has a function of the same name."""
        return Named((list(self.base.functions) if self.base is not None else []) + list(self.own_functions.values()))

    def ancestors(self):
        s = self
        while s is not None:
            yield s
            s = s.base

    def add(self, p):
        self.load()[p.identifier] = p

    def __repr__(self):
        return '<bpy_struct, Struct("%s")>' % self.identifier


Struct.__module__ = "bpy.types"
RNA_TYPE = make_property({"id": "rna_type", "t": "POINTER", "n": "RNA", "d": "RNA type definition", "f": "Struct", "ro": 1, "h": 1})


def struct(identifier):
    s = structs.get(identifier)
    if s is None:
        raw = _RAW.get(identifier)
        if raw is None:
            raise KeyError(identifier)
        s = structs[identifier] = Struct(identifier, raw)
    return s


def has(identifier):
    return identifier in structs or identifier in _RAW


def names():
    return list(_RAW) + [n for n in structs if n not in _RAW]


def define(identifier, base, name="", description="", raw=None):
    """A type that a script registers, or that an operator has."""
    r = {"n": name or identifier, "d": description, "b": base, "p": []}
    r.update(raw or {})
    s = structs[identifier] = Struct(identifier, r)
    return s


def forget(identifier):
    structs.pop(identifier, None)
