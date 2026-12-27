# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/generic/idprop_py_api.cc and idprop_py_ui_api.cc.
"""Custom properties: values, arrays and groups that scripts keep on data."""
import sys
import types


#: The key of the dictionary that stands for text that a script gave as bytes, which the document has no type for.
BYTES = "\0bytes"
#: And the one for a property that has no value: there it would go away.
NOTHING = "\0none"
KEY_LONG = "the length of IDProperty names is limited to 63 characters"


def plain(value, name=""):
    """A value as it is stored, or an exception for what cannot be."""
    from .rna import bpy_struct
    if value is None:
        return {NOTHING: True}
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        if not -0x80000000 <= value <= 0x7fffffff:
            raise OverflowError("Python int too large to convert to C int")
        return value
    if isinstance(value, (float, str)):
        return value
    if isinstance(value, bytes):
        return {BYTES: value.decode("latin-1")}
    if isinstance(value, bpy_struct):
        if value._path or value._data is not None:
            raise TypeError("invalid id-property type %s not supported" % type(value).__name__)
        return value
    if isinstance(value, Group):
        return value._value()
    if isinstance(value, Array):
        return value.to_list()
    if isinstance(value, dict) or hasattr(value, "keys") and hasattr(value, "__getitem__"):
        out = {}
        for k in value.keys():
            if not isinstance(k, str):
                raise KeyError("invalid id-property key, expected a string, not a %s" % type(k).__name__)
            if len(k.encode()) > 63:
                raise KeyError(KEY_LONG)
            out[k] = plain(value[k], k)
        return out
    if hasattr(value, "tolist"):
        value = value.tolist()
        if not isinstance(value, list):
            return plain(value, name)
    if hasattr(value, "__iter__"):
        items = list(value)
        if not items:
            return []
        if all(isinstance(x, bool) for x in items):
            return items
        if all(isinstance(x, int) for x in items):
            return [plain(int(x)) for x in items]
        if all(isinstance(x, (int, float)) for x in items):
            return [float(x) for x in items]
        if all(isinstance(x, str) for x in items):
            return items
        if all(isinstance(x, dict) or hasattr(x, "keys") for x in items):
            return [plain(x) for x in items]
        if all(isinstance(x, bpy_struct) for x in items):
            return [plain(x) for x in items]
        if all(isinstance(x, (list, tuple)) for x in items):
            return [plain(x) for x in items]
        raise TypeError("only floats, ints, booleans and dicts are allowed in ID property arrays")
    raise TypeError("invalid id-property type %s not supported" % type(value).__name__)


def wrap(owner, path, value):
    if isinstance(value, dict):
        if BYTES in value:
            return value[BYTES].encode("latin-1")
        if NOTHING in value:
            return None
        return Group(owner, path)
    if isinstance(value, list):
        if value and isinstance(value[0], list):
            return [Array(owner, path + (i,)) for i in range(len(value))]
        if value and isinstance(value[0], dict):
            return [Group(owner, path + (i,)) for i in range(len(value))]
        if value and isinstance(value[0], (str,)) or value and not isinstance(value[0], (bool, int, float)):
            return list(value)
        return Array(owner, path)
    return value


class _Part:
    __slots__ = ("_owner", "_path")

    def __init__(self, owner, path):
        self._owner = owner
        self._path = path

    def _value(self):
        v = self._owner._bag()
        for k in self._path:
            try:
                v = v[k]
            except (KeyError, IndexError):
                raise ReferenceError("the custom property does not exist any more") from None
        return v

    def _change(self, f):
        """Changes the stored value: the outermost property is written as a whole."""
        key = self._path[0]
        whole = self._owner._bag()[key]
        v = whole
        for k in self._path[1:]:
            v = v[k]
        f(v)
        self._owner._store(key, whole)


class Array(_Part):
    __slots__ = ()

    @property
    def typecode(self):
        v = self._value()
        x = v[0] if v else 0
        return "b" if isinstance(x, bool) else "i" if isinstance(x, int) else "d"

    def to_list(self):
        """Return the array as a list."""
        return list(self._value())

    def __len__(self):
        return len(self._value())

    def __iter__(self):
        return iter(self.to_list())

    def __getitem__(self, i):
        v = self._value()
        if isinstance(i, slice):
            return tuple(v[i])
        if not hasattr(i, "__index__"):
            raise TypeError("vector indices must be integers, not BPy_IDArray_subscript")
        try:
            return v[i]
        except IndexError:
            raise IndexError("index out of range!") from None

    def __setitem__(self, i, value):
        kind = {"b": bool, "i": int, "d": float}[self.typecode]

        def change(v):
            if isinstance(i, slice):
                new = [kind(x) for x in value]
                if len(new) != len(v[i]):
                    raise TypeError("slice assignment: : invalid sequence length. expected %d, got %d" % (len(v[i]), len(new)))
                v[i] = new
                return
            if kind is not float and not isinstance(value, int):
                raise TypeError("'%s' object cannot be interpreted as an integer" % type(value).__name__)
            try:
                v[i] = kind(value)
            except IndexError:
                raise RuntimeError("index out of range!") from None
        self._change(change)

    def __repr__(self):
        return "<bpy id property array [%d]>" % len(self)

    def __buffer__(self, flags):
        from array import array
        code = self.typecode
        return memoryview(array("b" if code == "b" else code, self._value()))


class Group(_Part):
    __slots__ = ()

    def _value(self):
        return self._owner._bag() if not self._path else _Part._value(self)

    @property
    def name(self):
        """The name of this Group."""
        if not self._path:
            from .rna import is_operator
            if is_operator(self._owner.bl_rna):
                return "system_properties" if self._owner._bag() else "wmOperatorProperties"
            return "user_properties" if self._owner._bag() else ""
        return self._path[-1] if isinstance(self._path[-1], str) else ""

    @name.setter
    def name(self, value):
        if not isinstance(value, str):
            raise TypeError("expected a string!")

    def __len__(self):
        return len(self._value())

    def __iter__(self):
        return IterKeys(list(self._value()))

    def __contains__(self, key):
        if not isinstance(key, str):
            raise TypeError("expected a string")
        return key in self._value()

    def __getitem__(self, key):
        if not isinstance(key, str):
            raise TypeError("only strings are allowed as keys of ID properties")
        v = self._value()
        if key not in v:
            raise KeyError("key not in subgroup dict")
        return wrap(self._owner, self._path + (key,), v[key])

    def __setitem__(self, key, value):
        if not isinstance(key, str):
            raise KeyError("invalid id-property key, expected a string, not a %s" % type(key).__name__)
        new = plain(value, key)
        if not self._path:
            self._owner._store(key, new)
        else:
            self._change(lambda v: v.__setitem__(key, new))

    def __delitem__(self, key):
        if key not in self._value():
            raise KeyError("property not found in group")
        if not self._path:
            self._owner._store(key, None)
        else:
            self._change(lambda v: v.pop(key))

    def keys(self):
        """Return the keys associated with this group as a list of strings."""
        return KeysView(self)

    def values(self):
        return ValuesView(self)

    def items(self):
        return ItemsView(self)

    def get(self, key, default=None, /):
        return self[key] if key in self else default

    def pop(self, key, default=KeyError, /):
        if key not in self:
            if default is KeyError:
                raise KeyError("item not in group")
            return default
        value = self[key]
        value = value.to_dict() if isinstance(value, Group) else value.to_list() if isinstance(value, Array) else value
        del self[key]
        return value

    def update(self, other, /):
        if not hasattr(other, "keys"):
            raise TypeError("expected a dict or an IDPropertyGroup type, not a %s" % type(other).__name__)
        for k in other.keys():
            self[k] = other[k]

    def clear(self):
        for k in list(self._value()):
            del self[k]

    def to_dict(self):
        """Return a purely Python version of the group."""
        return _copy(self._value())

    def __repr__(self):
        return "<bpy id prop: owner=%s, name=\"%s\", address=0x%x>" % (
            '"%s%s"' % (CODES[self._owner.id_data.id_type], self._owner.id_data.name) if self._owner._id else "None", self.name, id(self))



def _copy(v):
    if isinstance(v, dict) and (BYTES in v or NOTHING in v):
        return v[BYTES].encode("latin-1") if BYTES in v else None
    return {k: _copy(x) for k, x in v.items()} if isinstance(v, dict) else list(v) if isinstance(v, list) else v


class _View:
    __slots__ = ("_g",)

    def __init__(self, g):
        self._g = g

    def __len__(self):
        return len(self._g)

    def __iter__(self):
        return self._iter(self._list())

    def __reversed__(self):
        return self._iter(self._list()[::-1])

    def __contains__(self, x):
        return x in self._list()

    def __repr__(self):
        return "<%s \"%s\">" % (type(self).__name__, self._g.name) if self._g._path or self._g._value() else "<%s>" % type(self).__name__


class KeysView(_View):
    __slots__ = ()

    def _list(self):
        return list(self._g._value())


class ValuesView(_View):
    __slots__ = ()

    def _list(self):
        return [self._g[k] for k in self._g]


class ItemsView(_View):
    __slots__ = ()

    def _list(self):
        return [(k, self._g[k]) for k in self._g]


class UIManager:
    """The name tag, limits and default of a custom property."""
    __slots__ = ("_owner", "_key")

    def __init__(self, owner, key):
        self._owner = owner
        self._key = key

    def _kind(self):
        v = self._owner._bag()[self._key]
        n = len(v) if isinstance(v, list) else 0
        x = v[0] if n else v
        return ("BOOLEAN" if isinstance(x, bool) else "INT" if isinstance(x, int) else "FLOAT" if isinstance(x, float) else "STRING" if isinstance(x, str) else "ID"), n

    def _start(self):
        kind, n = self._kind()
        d = {"subtype": "NONE"}
        if kind in ("INT", "FLOAT"):
            big = 2147483647 if kind == "INT" else 3.4028234663852886e+38
            low = -2147483648 if kind == "INT" else -big
            d.update(min=low, max=big, soft_min=low, soft_max=big, step=1 if kind == "INT" else 1.0)
            if kind == "FLOAT":
                d["precision"] = 3
            d["default"] = 0 if kind == "INT" else 0.0
        elif kind == "BOOLEAN":
            d["default"] = False
        elif kind == "STRING":
            d["default"] = ""
        elif kind == "ID":
            v = self._owner._bag()[self._key]
            d["id_type"] = v.id_type if hasattr(v, "id_type") else "OBJECT"
        return d

    def _stored(self):
        return ui_data.setdefault((self._owner._id, self._owner._path, self._key) if self._owner._data is None else (id(self._owner._data), "", self._key), {})

    def update(self, **given):
        """Update the RNA information of the IDProperty used for interaction and display in the user interface."""
        kind, n = self._kind()
        names = {"INT": ("min", "max", "soft_min", "soft_max", "step", "default", "items", "subtype", "description"),
                 "FLOAT": ("min", "max", "soft_min", "soft_max", "step", "precision", "default", "subtype", "description"),
                 "BOOLEAN": ("default", "subtype", "description"), "STRING": ("default", "subtype", "description"), "ID": ("subtype", "description", "id_type")}[kind]
        for k in given:
            if k not in names:
                raise TypeError("update() got an unexpected keyword argument '%s'" % k)
        given = {k: v for k, v in given.items() if v is not None}
        for k, v in given.items():
            if k in ("subtype", "description", "id_type"):
                if not isinstance(v, str):
                    raise TypeError("update() argument %d must be str or None, not %s" % (names.index(k) + 1, type(v).__name__))
            elif k in ("min", "max", "soft_min", "soft_max", "step", "precision"):
                given[k] = _index(v) if kind == "INT" or k == "precision" else _real(v)
        if "subtype" in given:
            known = [i.identifier for i in _subtypes()]
            if given["subtype"] not in known:
                raise ValueError("IDPropertyUIManager.update: '%s' not found in (%s)" % (given["subtype"], ", ".join("'%s'" % k for k in known)))
        if "id_type" in given and given["id_type"] not in CODES:
            raise ValueError("IDPropertyUIManager.update: '%s' not found in (%s)" % (given["id_type"], ", ".join("'%s'" % k for k in CODES)))
        if "default" in given and kind in ("INT", "FLOAT", "BOOLEAN"):
            v, one = given["default"], {"INT": _index, "FLOAT": _real, "BOOLEAN": bool}[kind]
            if hasattr(v, "__len__"):
                if not n:
                    raise TypeError("Only array properties can have array default values")
                given["default"] = [one(x) for x in v]
            else:
                given["default"] = one(v)
        if "items" in given:
            given["items"] = [(i[0], i[1], i[2], 0, i[-1] if len(i) > 3 else k) for k, i in enumerate(given["items"])]
        d = dict(self._start(), **self._stored())
        # A limit that passes the other one takes it along, and the soft ones stay inside.
        for low, high in (("min", "max"), ("soft_min", "soft_max")):
            if low in given:
                d[low] = given[low]
                if low == "min":
                    d["soft_min"] = given["min"]
                d[high] = max(d[low], d[high])
            if high in given:
                d[high] = given[high]
                if high == "max":
                    d["soft_max"] = given["max"]
                d[low] = min(d[low], d[high])
        d.update({k: v for k, v in given.items() if k not in ("min", "max", "soft_min", "soft_max")})
        stored = self._stored()
        stored.clear()
        stored.update(d)
        if "default" in given and self._owner._id and not self._owner._path and self._owner._data is None:
            from _blood import call
            call("doc.set_custom_default", self._owner._id, self._key, given["default"])

    def as_dict(self):
        """Return a dictionary of the property's RNA UI data."""
        return dict(self._start(), **self._stored())

    def clear(self):
        self._stored().clear()

    def update_from(self, other, /):
        if self._kind()[0] != other._kind()[0]:
            raise TypeError("Properties type does not match.")
        self._stored().update(other._stored())


def _index(v):
    if not hasattr(v, "__index__"):
        raise TypeError("'%s' object cannot be interpreted as an integer" % type(v).__name__)
    return v.__index__()


def _real(v):
    if not hasattr(v, "__float__") and not hasattr(v, "__index__"):
        raise TypeError("must be real number, not %s" % type(v).__name__)
    return float(v)


def _subtypes():
    from .schema import struct
    return struct("Property").find("subtype").enum_items


class _Iter:
    """Goes over a view."""
    __slots__ = ("_left",)

    def __init__(self, items):
        self._left = iter(items)

    def __iter__(self):
        return self

    def __next__(self):
        return next(self._left)


class IterKeys(_Iter):
    __slots__ = ()


class IterValues(_Iter):
    __slots__ = ()


class IterItems(_Iter):
    __slots__ = ()


KeysView._iter, ValuesView._iter, ItemsView._iter = IterKeys, IterValues, IterItems
ui_data = {}
#: The two letters that come before the name of a data-block in a file.
CODES = {"ACTION": "AC", "ARMATURE": "AR", "BRUSH": "BR", "CACHEFILE": "CF", "CAMERA": "CA", "COLLECTION": "GR", "CURVE": "CU", "CURVES": "CV", "FONT": "VF", "GREASEPENCIL": "GD",
         "GREASEPENCIL_V3": "GP", "IMAGE": "IM", "KEY": "KE", "LATTICE": "LT", "LIBRARY": "LI", "LIGHT": "LA", "LIGHT_PROBE": "LP", "LINESTYLE": "LS", "MASK": "MS", "MATERIAL": "MA",
         "MESH": "ME", "META": "MB", "MOVIECLIP": "MC", "NODETREE": "NT", "OBJECT": "OB", "PAINTCURVE": "PC", "PALETTE": "PL", "PARTICLE": "PA", "POINTCLOUD": "PT", "SCENE": "SC",
         "SCREEN": "SR", "SOUND": "SO", "SPEAKER": "SK", "TEXT": "TX", "TEXTURE": "TE", "VOLUME": "VO", "WINDOWMANAGER": "WM", "WORKSPACE": "WS", "WORLD": "WO"}

for _c, _n in ((Group, "IDPropertyGroup"), (Array, "IDPropertyArray"), (KeysView, "IDPropertyGroupViewKeys"), (ValuesView, "IDPropertyGroupViewValues"),
               (ItemsView, "IDPropertyGroupViewItems"), (UIManager, "IDPropertyUIManager"),
               (IterKeys, "IDPropertyGroupIterKeys"), (IterValues, "IDPropertyGroupIterValues"), (IterItems, "IDPropertyGroupIterItems")):
    _c.__name__ = _c.__qualname__ = _n
    _c.__module__ = "builtins"

module = types.ModuleType("idprop")
module.types = types.ModuleType("idprop.types")
for _c in (Group, Array, KeysView, ValuesView, ItemsView, UIManager, IterKeys, IterValues, IterItems):
    setattr(module.types, _c.__name__, _c)
sys.modules["idprop"] = module
sys.modules["idprop.types"] = module.types
