# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/intern/bpy_props.cc.
"""`bpy.props`: properties that scripts add to types."""
import sys
import types

from _blood import call

from . import schema
from .rna import (MISSING, PropertyDeferred, Slot, bpy_prop_collection, bpy_struct, bpy_struct_meta_idprop, checked, class_of, extra, make, step,
                  schema as _schema, struct, to_python)

KINDS = {"BoolProperty": "BOOLEAN", "BoolVectorProperty": "BOOLEAN", "IntProperty": "INT", "IntVectorProperty": "INT", "FloatProperty": "FLOAT",
         "FloatVectorProperty": "FLOAT", "StringProperty": "STRING", "EnumProperty": "ENUM", "PointerProperty": "POINTER", "CollectionProperty": "COLLECTION"}
OPTIONS = {"HIDDEN", "SKIP_SAVE", "SKIP_PRESET", "ANIMATABLE", "LIBRARY_EDITABLE", "PROPORTIONAL", "TEXTEDIT_UPDATE", "PATH_SUPPORTS_BLEND_RELATIVE",
           "OUTPUT_PATH", "PATH_SUPPORTS_TEMPLATES", "SUPPORTS_TEMPLATES"}
SUBTYPES = {
    "BOOLEAN": {"NONE", "COLOR", "TRANSLATION", "DIRECTION", "VELOCITY", "ACCELERATION", "MATRIX", "EULER", "QUATERNION", "AXISANGLE", "XYZ", "XYZ_LENGTH", "COLOR_GAMMA", "COORDINATES", "LAYER", "LAYER_MEMBER"},
    "INT": {"NONE", "PIXEL", "UNSIGNED", "PERCENTAGE", "FACTOR", "ANGLE", "TIME", "TIME_ABSOLUTE", "DISTANCE", "DISTANCE_CAMERA", "POWER", "TEMPERATURE", "WAVELENGTH", "COLOR_TEMPERATURE", "FREQUENCY"},
    "STRING": {"NONE", "FILE_PATH", "DIR_PATH", "FILE_NAME", "BYTE_STRING", "PASSWORD"},
}
SUBTYPES["FLOAT"] = SUBTYPES["INT"] | SUBTYPES["BOOLEAN"]
UNITS = {"NONE", "LENGTH", "AREA", "VOLUME", "ROTATION", "TIME", "TIME_ABSOLUTE", "VELOCITY", "ACCELERATION", "MASS", "CAMERA", "POWER", "TEMPERATURE", "WAVELENGTH", "COLOR_TEMPERATURE", "FREQUENCY"}
SUBTYPE_UNITS = {"DISTANCE": "LENGTH", "ANGLE": "ROTATION", "TRANSLATION": "LENGTH", "XYZ_LENGTH": "LENGTH", "EULER": "ROTATION", "AXISANGLE": "ROTATION", "VELOCITY": "VELOCITY",
                 "ACCELERATION": "ACCELERATION", "DISTANCE_CAMERA": "CAMERA", "TIME": "TIME", "TIME_ABSOLUTE": "TIME_ABSOLUTE", "POWER": "POWER", "TEMPERATURE": "TEMPERATURE",
                 "WAVELENGTH": "WAVELENGTH", "COLOR_TEMPERATURE": "COLOR_TEMPERATURE", "FREQUENCY": "FREQUENCY"}

module = types.ModuleType("bpy.props", "This module defines properties to extend Blender's internal data.")

_COMMON = ("name", "description", "translation_context", "options", "override", "tags", "update", "deprecated")
_ACCESS = ("get", "set", "get_transform", "set_transform")
KEYWORDS = {
    "BoolProperty": _COMMON + _ACCESS + ("default", "subtype"),
    "BoolVectorProperty": _COMMON + _ACCESS + ("default", "subtype", "size"),
    "IntProperty": _COMMON + _ACCESS + ("default", "min", "max", "soft_min", "soft_max", "step", "subtype"),
    "IntVectorProperty": _COMMON + _ACCESS + ("default", "min", "max", "soft_min", "soft_max", "step", "subtype", "size"),
    "FloatProperty": _COMMON + _ACCESS + ("default", "min", "max", "soft_min", "soft_max", "step", "precision", "subtype", "unit"),
    "FloatVectorProperty": _COMMON + _ACCESS + ("default", "min", "max", "soft_min", "soft_max", "step", "precision", "subtype", "unit", "size"),
    "StringProperty": _COMMON + _ACCESS + ("default", "maxlen", "subtype", "search", "search_options"),
    "EnumProperty": _COMMON + _ACCESS + ("items", "default"),
    "PointerProperty": tuple(k for k in _COMMON if k != "deprecated") + ("type", "poll", "deprecated"),
    "CollectionProperty": tuple(k for k in _COMMON if k != "update") + ("type",),
}


class Maker:
    """A function of `bpy.props`. What it is given is looked at when the property gets its class."""

    def __init__(self, name):
        self.__name__ = self.__qualname__ = name
        self.__module__ = "bpy.props"

    def __call__(self, *args, **kw):
        return PropertyDeferred(self, kw)

    def __repr__(self):
        return "<built-in function %s>" % self.__name__


for _n in KINDS:
    setattr(module, _n, Maker(_n))


def RemoveProperty(cls, **kw):
    """Removes a dynamically defined property."""
    if "attr" not in kw:
        raise TypeError("RemoveProperty() missing required argument 'attr' (pos 1)")
    attr = kw["attr"]
    if not isinstance(attr, str):
        raise TypeError("RemoveProperty() argument 1 must be str, not %s" % type(attr).__name__)
    if not isinstance(cls, type) or getattr(cls, "bl_rna", None) is None:
        raise TypeError("RemoveProperty: struct rna not available for this type")
    s = cls.__dict__.get("bl_rna")
    if s is None or attr not in s.own or not s.own[attr].is_runtime:
        raise TypeError("RemoveProperty: '%s' not a defined dynamic property" % attr)
    # As in Blender, the class keeps what the script assigned to it.
    type.__setattr__(cls, attr, s.own.pop(attr).deferred)


RemoveProperty.__module__ = "bpy.props"
module.RemoveProperty = RemoveProperty
sys.modules["bpy.props"] = module


def enum_items(items):
    out = []
    for k, i in enumerate(items):
        if i is None:
            # A separator in the menu.
            continue
        i = tuple(i)
        if not 3 <= len(i) <= 5:
            raise TypeError("EnumProperty(...): expected a tuple containing (identifier, name, description) and optionally an icon name and unique number")
        icon, number = "NONE", k
        if len(i) == 4:
            if isinstance(i[3], int):
                number = i[3]
            else:
                icon = i[3]
        elif len(i) == 5:
            icon, number = i[3], i[4]
        out.append([i[0], i[1], i[2], icon, number])
    return out


def build(identifier, d, owner=""):
    """The property that a deferred one becomes."""
    f, kw = d.function.__name__, dict(d.keywords)
    for k in kw:
        if k not in KEYWORDS[f] and k != "attr":
            raise TypeError("'%s' is an invalid keyword argument for %s()" % (k, f))
    kind = KINDS[f]
    raw = {"id": identifier, "t": kind, "n": kw.get("name", ""), "d": kw.get("description", "")}
    options = set(kw.get("options", {"ANIMATABLE"}))
    bad = options - OPTIONS - ({"ENUM_FLAG"} if f == "EnumProperty" else set())
    if bad:
        raise TypeError("%s(options={...}): '%s' not found in (%s)" % (f, sorted(bad)[0], ", ".join("'%s'" % o for o in sorted(OPTIONS))))
    if "HIDDEN" in options:
        raw["h"] = 1
    if "ANIMATABLE" in options:
        raw["an"] = 1
    subtype = kw.get("subtype", "NONE")
    if kind in SUBTYPES:
        if subtype not in SUBTYPES[kind]:
            raise TypeError("%s(..., subtype='%s'): '%s' not found in (%s)" % (f, subtype, subtype, ", ".join("'%s'" % s for s in sorted(SUBTYPES[kind]))))
        if subtype != "NONE":
            raw["st"] = subtype
        unit = kw.get("unit", "NONE")
        if unit not in UNITS:
            raise TypeError("%s(unit='%s'): '%s' not found" % (f, unit, unit))
        unit = unit if unit != "NONE" else SUBTYPE_UNITS.get(subtype, "NONE")
        if unit != "NONE" and kind == "FLOAT":
            raw["u"] = unit
    zero = {"BOOLEAN": False, "INT": 0, "FLOAT": 0.0}.get(kind)
    if f.endswith("VectorProperty"):
        size = kw.get("size", 3)
        dims = list(size) if isinstance(size, (tuple, list)) else [size]
        n = 1
        for k in dims:
            n *= k
        if n < 1 or len(dims) == 1 and n > 32:
            raise TypeError("%s(size=%d): size must be between 0 and 32" % (f, n))
        raw["a"] = n
        if len(dims) > 1:
            raw["ad"] = dims
        from .rna import leaves
        v = leaves(kw["default"], len(dims)) if "default" in kw else [zero] * n
        if len(v) != n:
            raise ValueError("%s(default=sequence): sequence length mismatch, expected %d, not %d" % (f, n, len(v)))
        raw["v"] = [type(zero)(x) for x in v]
    elif kind in ("BOOLEAN", "INT", "FLOAT"):
        v = kw.get("default", zero)
        if kind == "BOOLEAN" and not isinstance(v, bool) and v not in (0, 1):
            raise TypeError("%s(default=...): expected True/False or 0/1" % f)
        if kind == "INT" and not hasattr(v, "__index__"):
            raise TypeError("'%s' object cannot be interpreted as an integer" % type(v).__name__)
        raw["v"] = type(zero)(v)
    if kind in ("INT", "FLOAT"):
        big = 2147483647 if kind == "INT" else 3.4028234663852886e+38
        low = -2147483648 if kind == "INT" else -big
        lo, hi = kw.get("min", low), kw.get("max", big)
        lo, hi = max(lo, low), min(hi, big)
        slo, shi = max(kw.get("soft_min", low), lo), min(kw.get("soft_max", big), hi)
        raw["l"] = [type(zero)(x) for x in (lo, hi, slo, shi)] + [type(zero)(kw.get("step", 1 if kind == "INT" else 3))] + ([kw.get("precision", 2)] if kind == "FLOAT" else [])
        from mathutils._base import single
        if kind == "FLOAT":
            raw["v"] = single(raw["v"]) if isinstance(raw["v"], list) else single([raw["v"]])[0]
            raw["l"][:4] = single(raw["l"][:4])
    elif kind == "STRING":
        v = kw.get("default", "")
        if not isinstance(v, str):
            raise TypeError("StringProperty() argument 'default' must be str, not %s" % type(v).__name__)
        raw["v"] = v
        raw["nn"] = 1
        raw.pop("an", None)
        if kw.get("maxlen"):
            raw["m"] = kw["maxlen"] + 1
    elif kind == "ENUM":
        items = kw.get("items")
        if items is None:
            raise TypeError("EnumProperty() missing required argument 'items'")
        flag = "ENUM_FLAG" in options
        if callable(items):
            raw["e"] = []
            raw["v"] = kw.get("default", "" if not flag else [])
        else:
            raw["e"] = enum_items(items)
            names = [i[0] for i in raw["e"]]
            v = kw.get("default")
            if isinstance(v, (set, frozenset)) or flag:
                flag = True
                v = v or ()
                for x in v:
                    if x not in names:
                        raise TypeError("EnumProperty(..., default={%r}): not found in enum members" % x)
                raw["v"] = sorted(v)
            else:
                if v is not None and v not in names:
                    raise TypeError("EnumProperty(..., default='%s'): not found in enum members" % v)
                raw["v"] = names[0] if v is None and names else v or ""
        if flag:
            raw["fl"] = 1
            for k, i in enumerate(raw["e"]):
                given = tuple([x for x in items if x is not None][k])
                if len(given) < 4 or len(given) == 4 and not isinstance(given[3], int):
                    i[4] = 1 << k
    elif kind in ("POINTER", "COLLECTION"):
        t = kw.get("type")
        if t is None:
            raise TypeError("%s() missing required argument 'type'" % f)
        s = getattr(t, "bl_rna", None) if isinstance(t, type) else None
        ok = s is not None and (any(a.identifier == "PropertyGroup" for a in s.ancestors()) or kind == "POINTER" and s.is_id)
        if not ok:
            raise TypeError("%s(...) expected an RNA type derived from %.200s" % (f, "ID or PropertyGroup" if kind == "POINTER" else "PropertyGroup") if isinstance(t, type) and s is not None else
                            "%s(...): expected an RNA type, failed with: %s, missing bl_rna attribute from '%.200s' instance (may not be registered)" % (f, f + "(...)", type(t).__name__))
        raw["f"] = s.identifier
        if kind == "POINTER" and not s.is_id:
            # A group is part of its owner: it is there from the start, and is not replaced.
            raw["ro"] = 1
            raw.pop("an", None)
    p = schema.make_property(raw)
    p.is_runtime = True
    p.is_skip_save = "SKIP_SAVE" in options
    p.is_skip_preset = "SKIP_PRESET" in options
    p.is_library_editable = "LIBRARY_EDITABLE" in options
    p.is_overridable = "LIBRARY_OVERRIDABLE" in kw.get("override", ())
    p.tags = set(kw.get("tags", ()))
    p.translation_context = kw.get("translation_context", "*")
    p.deferred = d
    for k in ("get", "set", "update", "poll", "get_transform", "set_transform", "search"):
        if kw.get(k) is not None and not callable(kw[k]):
            raise TypeError("%s keyword: expected a function type, not a %s" % (k, type(kw[k]).__name__))
    p.on = {k: kw[k] for k in ("get", "set", "update", "poll", "get_transform", "set_transform", "search") if kw.get(k) is not None}
    if kind == "ENUM" and callable(kw["items"]):
        p.items_from = kw["items"]
    p.is_readonly = "ro" in raw or "get" in p.on and "set" not in p.on
    if p.name == "" and "name" not in kw:
        p.name = identifier
    return p


def define_on(cls, name, d):
    """Adds a property to a type."""
    s = cls.__dict__.get("bl_rna") or cls.bl_rna
    if name.startswith("_"):
        raise ValueError('bpy_struct "%s" registration error: \'%s\' %s could not register because it starts with an \'_\'' % (s.identifier, name, d.function.__name__))
    try:
        p = build(name, d, s.identifier)
    except (TypeError, ValueError, AttributeError) as e:
        print("%s: %s" % (type(e).__name__, e), file=sys.stderr)
        raise ValueError("bpy_struct \"%s\" registration error: '%s' %s could not register (see previous error)" % (s.identifier, name, d.function.__name__)) from None
    s.add(p)
    type.__setattr__(cls, name, Slot(p, s))


# Values

def dynamic_items(obj, p):
    f = getattr(p, "items_from", None)
    if f is None:
        return None
    from .context import root
    return enum_items(f(obj, root))


def storage(obj):
    """The dictionary that a value is kept in, and a function that writes it back."""
    if obj._data is not None:
        return obj._data, None
    if obj._path:
        return extra(obj), None
    bag = {k[4:]: v for k, v in call("doc.custom", obj._id).items() if k.startswith("rna:")}
    return bag, lambda name, v: call("doc.set_custom", obj._id, "rna:" + name, v)


_live = {}


def raw_value(obj, p):
    bag, write = storage(obj)
    v = bag.get(p.identifier, MISSING)
    return p.start() if v is MISSING or not fits(p, v) else v


def fits(p, v):
    """Whether a stored value still has the type of the property, which a script may have registered again."""
    if p.type == "STRING":
        return isinstance(v, str)
    if p.type == "POINTER":
        return v is None or isinstance(v, bpy_struct)
    if p.type == "ENUM":
        return isinstance(v, (str, int, list, set))
    return isinstance(v, list) and len(v) == p.array_length if p.is_array else isinstance(v, (int, float))


def nested(obj, p):
    """The dictionary or list of a pointer or collection property, always the same one."""
    bag, write = storage(obj)
    name = p.identifier
    empty = {} if p.type == "POINTER" else []
    if write is None:
        v = bag.get(name)
        if type(v) is not type(empty):
            v = bag[name] = empty
        return v
    key = obj._id, name
    v = _live.get(key)
    if type(v) is not type(empty):
        v = _live[key] = bag[name] if type(bag.get(name)) is type(empty) else empty
    return v


def changed(obj):
    """Writes what is kept in a data-block after something inside it changed."""
    for (n, name), v in list(_live.items()):
        if call("doc.has", n):
            call("doc.set_custom", n, "rna:" + name, storable(v))


def storable(v):
    if isinstance(v, dict):
        return {k: storable(x) for k, x in v.items()}
    if isinstance(v, set):
        return sorted(v)
    return [storable(x) for x in v] if isinstance(v, list) else v


def read(obj, p):
    on = p.on
    if p.type == "COLLECTION":
        return bpy_prop_collection(obj, p, nested(obj, p))
    if p.type == "POINTER":
        s = p.fixed_type
        if s.is_id:
            v = raw_value(obj, p)
            return v if v is not None and call("doc.has", v) else None
        return make(class_of(s), obj._id, step(obj._path, p.identifier), nested(obj, p))
    if "get" in on:
        v = on["get"](obj)
        if p.type == "ENUM":
            items = dynamic_items(obj, p) or [[i.identifier, 0, 0, 0, i.value] for i in p.enum_items]
            if p.is_enum_flag:
                return {i[0] for i in items if v & i[4]}
            return next((i[0] for i in items if i[4] == v), "")
        return to_python(obj, p, list(v) if p.type != "STRING" and p.is_array else v)
    v = raw_value(obj, p)
    if p.type == "ENUM":
        if p.is_enum_flag:
            v = set(v)
        elif hasattr(p, "items_from"):
            items = dynamic_items(obj, p)
            names = [i[0] for i in items]
            if isinstance(v, int):
                v = next((i[0] for i in items if i[4] == v), "")
            if v not in names:
                v = names[0] if names else ""
    if "get_transform" in on:
        v = on["get_transform"](obj, v, True)
    return to_python(obj, p, v)


def assign(obj, p, value, prefix):
    if p.type == "COLLECTION":
        raise AttributeError('bpy_struct: attribute "%s" from "%s" is read-only' % (p.identifier, obj.bl_rna.identifier))
    if p.type == "POINTER" and not p.fixed_type.is_id:
        raise AttributeError('bpy_struct: attribute "%s" from "%s" is read-only' % (p.identifier, obj.bl_rna.identifier))
    items = dynamic_items(obj, p) if p.type == "ENUM" else None
    if items is not None:
        names = [i[0] for i in items]
        for x in (value if p.is_enum_flag else [value]):
            if not isinstance(x, str):
                raise TypeError("%s expected a string enum, not %s" % (prefix, type(x).__name__))
            if x not in names:
                raise TypeError("%s enum \"%s\" not found in (%s)" % (prefix, x, ", ".join("'%s'" % n for n in names)))
        v = set(value) if p.is_enum_flag else value
    else:
        v = checked(value, p, prefix, obj.bl_rna)
        if p.type == "POINTER" and v is not None and "poll" in p.on and not p.on["poll"](obj, v):
            return
        if p.type == "FLOAT":
            from mathutils._base import single
            v = single(v) if p.is_array else single([v])[0]
        if p.type == "STRING" and p.length_max:
            v = v.encode()[:p.length_max - 1].decode("utf-8", "ignore")
    store_raw(obj, p, v)


def store_raw(obj, p, v):
    on = p.on
    if "set_transform" in on:
        v = on["set_transform"](obj, v, raw_value(obj, p), True)
    if "set" in on:
        if p.type == "ENUM":
            items = dynamic_items(obj, p) or [[i.identifier, 0, 0, 0, i.value] for i in p.enum_items]
            v = sum(i[4] for i in items if i[0] in v) if p.is_enum_flag else next(i[4] for i in items if i[0] == v)
        on["set"](obj, tuple(v) if isinstance(v, list) else v)
    elif "get" in on:
        raise AttributeError('bpy_struct: attribute "%s" from "%s" is read-only' % (p.identifier, obj.bl_rna.identifier))
    else:
        bag, write = storage(obj)
        if isinstance(v, set):
            v = sorted(v)
        if write is None:
            bag[p.identifier] = v
            if _live and obj._id:
                changed(obj)
        else:
            write(p.identifier, storable(v))
    if "update" in on:
        from .context import root
        try:
            on["update"](obj, root)
        except Exception:
            # Blender prints it and goes on.
            import traceback
            traceback.print_exc()


def as_custom(obj, p, v):
    """A value as Blender keeps it in a group, where a script finds it as `group["name"]`."""
    if p is None or v is None:
        return v
    if p.type == "BOOLEAN":
        return [int(x) for x in v] if p.is_array else int(v)
    if p.type == "ENUM":
        items = dynamic_items(obj, p)
        values = {i.identifier: i.value for i in p.enum_items} if items is None else {i[0]: i[4] for i in items}
        if isinstance(v, str):
            return values.get(v, 0)
        return sum(values.get(x, 0) for x in v) if isinstance(v, (list, set)) else v
    return v


def from_custom(p, v):
    """The other way round."""
    if p.type == "BOOLEAN":
        return [bool(x) for x in v] if p.is_array and isinstance(v, list) else bool(v)
    if p.type == "ENUM" and isinstance(v, int):
        return [i.identifier for i in p.enum_items if v & i.value] if p.is_enum_flag else next((i.identifier for i in p.enum_items if i.value == v), v)
    if p.type == "FLOAT" and isinstance(v, int):
        return float(v)
    return v


def collection_add(c):
    item = {}
    c._items.append(item)
    if c._obj._id:
        changed(c._obj)
    return make(class_of(c._prop.fixed_type), c._obj._id, "%s[%d]" % (c._path(), len(c._items) - 1), item)

