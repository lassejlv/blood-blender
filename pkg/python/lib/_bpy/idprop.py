# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/generic/idprop_py_api.cc and idprop_py_ui_api.cc.
"""Custom properties: values, arrays and groups that scripts keep on data."""
import sys
import types


def plain(value, name=""):
    """A value as it is stored, or an exception for what cannot be."""
    from .rna import bpy_struct
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        if not -0x80000000 <= value <= 0x7fffffff:
            raise OverflowError("signed integer is " + ("greater than maximum" if value > 0 else "less than minimum"))
        return value
    if isinstance(value, (float, str)):
        return value
    if isinstance(value, bytes):
        return value.decode("utf-8", "surrogateescape")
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
                raise KeyError("invalid id-property key, keys must be strings, not a %s" % type(k).__name__)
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
            raise TypeError("only floats, ints, booleans and dicts are allowed in ID property arrays")
        raise TypeError("only floats, ints, booleans and dicts are allowed in ID property arrays")
    raise TypeError("invalid id-property type %s not supported" % type(value).__name__)


def wrap(owner, path, value):
    if isinstance(value, dict):
        return Group(owner, path)
    if isinstance(value, list):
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

    def __copy__(self):
        return self

    @property
    def id_data(self):
        return self._owner.id_data


class Array(_Part):
    __slots__ = ()

    @property
    def typecode(self):
        v = self._value()
        x = v[0] if v else 0.0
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
            return v[i]
        try:
            return v[i]
        except IndexError:
            raise IndexError("array index out of range") from None

    def __setitem__(self, i, value):
        kind = {"b": bool, "i": int, "d": float}[self.typecode]

        def change(v):
            if isinstance(i, slice):
                new = [kind(x) for x in value]
                if len(new) != len(v[i]):
                    raise TypeError("idprop.array[slice] = value: size mismatch in assignment")
                v[i] = new
                return
            if kind is not float and not isinstance(value, int):
                raise TypeError("expected an int type" if kind is int else "expected a bool type")
            try:
                v[i] = kind(value)
            except IndexError:
                raise IndexError("array assignment index out of range") from None
        self._change(change)

    def __repr__(self):
        return "<bpy id property array [%d]>" % len(self)

    def __eq__(self, other):
        return self.to_list() == list(other) if hasattr(other, "__iter__") else NotImplemented

    __hash__ = None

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
        return str(self._path[-1]) if self._path else ""

    @name.setter
    def name(self, value):
        if not isinstance(value, str):
            raise TypeError("expected a string!")

    def __len__(self):
        return len(self._value())

    def __iter__(self):
        return iter(list(self._value()))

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
            raise TypeError("only strings are allowed as subgroup keys")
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
            raise TypeError("expected an object with keys")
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
            '"%s"' % self._owner.name if self._owner._id else "None", self.name, id(self))

    def __eq__(self, other):
        return isinstance(other, Group) and self._owner == other._owner and self._path == other._path

    __hash__ = None


def _copy(v):
    return {k: _copy(x) for k, x in v.items()} if isinstance(v, dict) else list(v) if isinstance(v, list) else v


class _View:
    __slots__ = ("_g",)

    def __init__(self, g):
        self._g = g

    def __len__(self):
        return len(self._g)

    def __iter__(self):
        return iter(self._list())

    def __reversed__(self):
        return reversed(self._list())

    def __contains__(self, x):
        return x in self._list()

    def __repr__(self):
        return "%s(%r)" % (type(self).__name__, self._list())


class KeysView(_View):
    __slots__ = ()

    def _list(self):
        return list(self._g._value())

    def isdisjoint(self, other):
        return set(self._list()).isdisjoint(other)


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
        d = {}
        if kind in ("INT", "FLOAT"):
            big = 2147483647 if kind == "INT" else 1.7976931348623157e+308
            low = -2147483648 if kind == "INT" else -big
            zero = 0 if kind == "INT" else 0.0
            d.update(min=low, max=big, soft_min=low, soft_max=big, step=1 if kind == "INT" else 1.0)
            if kind == "FLOAT":
                d["precision"] = 3
            d["default"] = [zero] * n if n else zero
        elif kind == "BOOLEAN":
            d["default"] = [False] * n if n else False
        elif kind == "STRING":
            d["default"] = ""
        d["subtype"] = "NONE"
        return d

    def _stored(self):
        return ui_data.setdefault((self._owner._id, self._owner._path, self._key) if self._owner._data is None else (id(self._owner._data), "", self._key), {})

    def update(self, *, subtype=None, description=None, default=None, min=None, max=None, soft_min=None, soft_max=None,
               step=None, precision=None, id_type=None, items=None):
        """Update the RNA information of the IDProperty used for interaction and display in the user interface."""
        d = self._stored()
        given = dict(subtype=subtype, description=description, default=default, min=min, max=max, soft_min=soft_min,
                     soft_max=soft_max, step=step, precision=precision, id_type=id_type, items=items)
        given = {k: v for k, v in given.items() if v is not None}
        have = dict(self._start(), **d)
        if "min" in given:
            given.setdefault("soft_min", given["min"] if have.get("soft_min", 0) < given["min"] or "soft_min" not in d else have["soft_min"])
            if have["max"] < given["min"]:
                given.setdefault("max", given["min"])
        if "max" in given:
            given.setdefault("soft_max", given["max"] if have.get("soft_max", 0) > given["max"] or "soft_max" not in d else have["soft_max"])
        d.update(given)
        if default is not None and not isinstance(default, (dict,)) and self._owner._id and not self._owner._path:
            from _blood import call
            call("doc.set_custom_default", self._owner._id, self._key, plain(default))

    def as_dict(self):
        """Return a dictionary of the property's RNA UI data."""
        d = dict(self._start())
        d.update(self._stored())
        return d

    def clear(self):
        self._stored().clear()

    def update_from(self, other, /):
        self._stored().update(other._stored())


ui_data = {}

for _c, _n in ((Group, "IDPropertyGroup"), (Array, "IDPropertyArray"), (KeysView, "IDPropertyGroupViewKeys"), (ValuesView, "IDPropertyGroupViewValues"),
               (ItemsView, "IDPropertyGroupViewItems"), (UIManager, "IDPropertyUIManager")):
    _c.__name__ = _c.__qualname__ = _n
    _c.__module__ = "idprop.types"

module = types.ModuleType("idprop")
module.types = types.ModuleType("idprop.types")
for _c in (Group, Array, KeysView, ValuesView, ItemsView, UIManager):
    setattr(module.types, _c.__name__, _c)
sys.modules["idprop"] = module
sys.modules["idprop.types"] = module.types
