# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/intern/bpy_driver.cc.
# and the drivers in bpy_rna_anim.cc, rna_fcurve.cc and editors/animation/drivers.cc.
"""Drivers: `driver_add`, `driver_remove`, their variables and targets, and the expressions that need Python."""
import re
import sys

from _blood import call

from .rna import CollectionSource, _kept, bpy_struct, block_of, function, getter, make, quoted, setter, sources, step, struct, class_of
from .animation import curve_call, fail, find_target, of, parse, place, whole_name

_space = {}

SAFE = ("False", "None", "True", "abs", "bool", "complex", "divmod", "enumerate", "filter", "float", "int", "len", "list", "map", "max", "min", "pow", "range", "round",
        "set", "sorted", "str", "sum", "tuple", "zip")


def safe_names():
    import bl_math
    import math
    from mathutils import noise
    names = [n for n in dir(math) if not n.startswith("_")] + [n for n in dir(bl_math) if not n.startswith("_")]
    return list(SAFE) + names + ["noise"] + [n for n in dir(noise) if not n.startswith("_")]


def namespace():
    """The names that expressions can use, and that scripts can add to."""
    if not _space:
        import bl_math
        import bpy
        import math
        from mathutils import noise
        _space.update({"__builtins__": __builtins__, "bpy": bpy, "noise": noise})
        _space.update({k: v for k, v in vars(math).items() if not k.startswith("_")})
        _space.update({k: v for k, v in vars(bl_math).items() if not k.startswith("_")})
    return _space


# Expressions

#: Drivers whose expression failed, by data-block, path and index.
_failed = set()
_compiled = {}


def update():
    """Brings the scene up to date. The program works out what it understands and asks for the rest, which can change what
    others ask."""
    call("scene.forget_answers")
    for _ in range(16):
        call("scene.update")
        asked = call("scene.asked")
        if not asked:
            return
        for key, owner, path, index, expression, names, values, frame in asked:
            call("scene.answered", key, owner, answer(owner, path, index, expression, dict(zip(names, values)), frame))


def answer(id, path, index, expression, names, frame):
    space = namespace()
    space["frame"] = frame
    here = (id._id, path, index)
    if _of(here, "use_self"):
        names["self"] = find_target(id, path)[0]
        names["depsgraph"] = None
    try:
        code = _compiled.get(expression)
        if code is None:
            code = _compiled[expression] = compile(expression, "<bpy driver>", "eval")
        value = float(eval(code, space, names))
        _failed.discard(here)
        return value if value == value and abs(value) != float("inf") else 0.0
    except Exception:
        if here not in _failed:
            print("Error in PyDriver: expression failed: %s" % expression, file=sys.stderr)
            import traceback
            traceback.print_exc()
        _failed.add(here)
        return 0.0


# Curves with a driver

def drivers(id):
    return [tuple(x) for x in call("act.drivers", id)]


def curve(id, path, index):
    import json
    return of("FCurve", id, "animation_data.drivers[%s,%d]" % (json.dumps(path, ensure_ascii=False), index))


sources["AnimData.drivers"] = CollectionSource(lambda a: len(drivers(a._id)), lambda a, i: curve(a._id, *drivers(a._id)[i]))


def _of(here, name):
    """What the document has no place for: `use_self`."""
    return _settings.get(here, {}).get(name, False)


_settings = {}


def here(driver):
    """The data-block, path and index of the curve that a driver, a variable or a target belongs to."""
    i = int(re.match(r"animation_data\.drivers\[(\d+)\]", driver._path).group(1))
    return (driver._id,) + drivers(driver._id)[i]


@getter("FCurve.driver")
def driver(self):
    if not self._path.startswith("animation_data"):
        return None
    at = place(self._path)[3:5]
    return of("Driver", self._id, "animation_data.drivers[%d].driver" % drivers(self._id).index(at))


def start_value(value):
    """The expression of a new driver: what the property is now."""
    if isinstance(value, bool) or isinstance(value, int):
        return str(value)
    if not isinstance(value, float):
        return ""
    text = "%.3f" % value
    text = text.rstrip("0")
    return text + "0" if text.endswith(".") else text


def driver_add(self, *args):
    """Adds driver(s) to the given property."""
    path, index = arguments("driver_add", args)
    id, owner, prop, custom, value, many, full, index = parse(self, "driver_add", path, index, "bpy_struct.driver_add():")
    values = [value] if not many else list(value)
    if not isinstance(values[0], (bool, int, float)) and not (prop is not None and prop.type == "ENUM"):
        raise TypeError('bpy_struct.driver_add(): property "%s" not animatable' % path)
    places = [index] if index != -1 else list(range(len(values)))
    there = drivers(id._id)
    for i in places:
        if (full, i) not in there:
            call("act.driver_new", id._id, full, i)
            curve(id._id, full, i).driver.expression = start_value(values[i])
            _failed.discard((id._id, full, i))
    made = [curve(id._id, full, i) for i in places]
    return made if many and index == -1 else made[0]


def arguments(name, args):
    if not args:
        raise TypeError("%s() takes at least 1 argument (0 given)" % name)
    if len(args) > 2:
        raise TypeError("%s() takes at most 2 arguments (%d given)" % (name, len(args)))
    if not isinstance(args[0], str):
        raise TypeError("%s() argument 1 must be str, not %s" % (name, type(args[0]).__name__))
    if len(args) > 1 and not hasattr(args[1], "__index__"):
        raise TypeError("'%s' object cannot be interpreted as an integer" % type(args[1]).__name__)
    return args[0], args[1] if len(args) > 1 else -1


def driver_remove(self, *args):
    """Remove driver(s) from the given property."""
    path, index = arguments("driver_remove", args)
    id = self if self.bl_rna.is_id else self.id_data
    full = path if self.bl_rna.is_id else whole_name(self, path)
    gone = [d for d in drivers(id._id) if d[0] == full and index in (-1, d[1])]
    for d in gone:
        call("act.driver_remove", id._id, *d)
        _settings.pop((id._id,) + d, None)
    return bool(gone)


type.__setattr__(bpy_struct, "driver_add", driver_add)
type.__setattr__(bpy_struct, "driver_remove", driver_remove)


@function("AnimDataDrivers.new")
def new(self, data_path, index=0):
    if (data_path, index) in drivers(self._obj._id):
        fail("Driver '%s[%d]' already exists" % (data_path, index))
    call("act.driver_new", self._obj._id, data_path, index)
    return curve(self._obj._id, data_path, index)


@function("AnimDataDrivers.remove")
def remove(self, driver):
    if driver._id != self._obj._id or not driver._path.startswith("animation_data"):
        fail("Driver not found in this animation data")
    call("act.driver_remove", driver._id, *place(driver._path)[3:5])


@function("AnimDataDrivers.find")
def find(self, data_path, index=0):
    if not data_path:
        fail("F-Curve data path empty, invalid argument")
    return curve(self._obj._id, data_path, index) if (data_path, index) in drivers(self._obj._id) else None


@function("AnimDataDrivers.from_existing")
def from_existing(self, src_driver=None):
    if src_driver is None or src_driver.driver is None:
        fail("No valid driver data to create copy of")
    path, index = place(src_driver._path)[3:5]
    raw = call("doc.get", src_driver._id, src_driver.driver._path)
    call("act.driver_new", self._obj._id, path, index)
    n = len(drivers(self._obj._id)) - 1
    # The copy and the original can have the same path, so it is the last one, and not the one that a look-up finds.
    call("doc.set_raw", self._obj._id, "animation_data.drivers[%d].driver" % n, raw)
    return curve(self._obj._id, path, index)


# Drivers

@getter("Driver.is_valid")
def is_valid(self):
    return here(self) not in _failed


@setter("Driver.is_valid")
def set_valid(self, value):
    (_failed.discard if value else _failed.add)(here(self))


@getter("Driver.use_self")
def use_self(self):
    return _of(here(self), "use_self")


@setter("Driver.use_self")
def set_use_self(self, value):
    _settings.setdefault(here(self), {})["use_self"] = value


@setter("Driver.expression")
def set_expression(self, value):
    call("doc.set", self._id, step(self._path, "expression"), value)
    _failed.discard(here(self))


@getter("Driver.is_simple_expression")
def is_simple_expression(self):
    return call("act.is_simple", self.expression, [v.name for v in self.variables])


@function("ChannelDriverVariables.new")
def new_variable(self):
    names = [v.name for v in self]
    name = "var"
    n = 1
    while name in names:
        name, n = "var_%03d" % n, n + 1
    items = call("doc.get", self._obj._id, self._path())
    call("doc.set_raw", self._obj._id, self._path(), items + [{"name": name, "targets": [{}]}])
    return self[len(items)]


@function("ChannelDriverVariables.remove")
def remove_variable(self, variable):
    items = call("doc.get", self._obj._id, self._path())
    i = next((i for i, v in enumerate(self) if v == variable), None)
    if i is None:
        fail("Driver variable not found in this driver")
    del items[i]
    call("doc.set_raw", self._obj._id, self._path(), items)


@setter("DriverVariable.type")
def set_type(self, value):
    call("doc.set", self._id, step(self._path, "type"), value)
    path = step(self._path, "targets")
    targets = call("doc.get", self._id, path)
    wanted = 2 if value in ("ROTATION_DIFF", "LOC_DIFF") else 1
    if len(targets) != wanted:
        call("doc.set_raw", self._id, path, (targets + [{}])[:wanted])


@setter("DriverVariable.name")
def set_name(self, value):
    owner = self._path.rpartition("[")[0]
    names = call("doc.column", self._id, owner, "name")
    i = names.index(self.name)
    others = names[:i] + names[i + 1:]
    new, n = value, 1
    while new in others:
        new, n = "%s_%03d" % (value, n), n + 1
    # By place: setting an item by the very name that goes away is refused.
    call("doc.set_raw", self._id, "%s[%d].name" % (owner, i), new)
    self._path = owner + quoted(new)


@getter("DriverVariable.is_name_valid")
def is_name_valid(self):
    import keyword
    return self.name.isidentifier() and not keyword.iskeyword(self.name) and not self.name.startswith("_")


@getter("DriverTarget.id_type")
def id_type(self):
    id = call("doc.get", self._id, step(self._path, "id"))
    return id.id_type if id is not None else _kept.get((self._id, step(self._path, "id_type")), "OBJECT")


@setter("DriverTarget.id_type")
def set_id_type(self, value):
    if value != self.id_type:
        call("doc.set", self._id, step(self._path, "id"), None)
    _kept[self._id, step(self._path, "id_type")] = value


getter("DriverTarget.is_fallback_used")(lambda self: False)
