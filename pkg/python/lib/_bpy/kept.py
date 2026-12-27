# SPDX-License-Identifier: GPL-3.0-or-later
# Ports the parts of source/blender/makesrna/intern/rna_main_api.cc, rna_text_api.cc, rna_palette.cc and
# source/blender/blenkernel/intern/text.cc that scripts reach through `bpy.data`.
"""The data-blocks that `pkg/core` has no place for: texts, brushes, palettes, textures, line styles, masks, particle
settings, and the screens and workspaces of a new file. They live here while the program runs, and are not saved."""
import json
import lzma
import os

from _blood import call

from . import schema
from .rna import CollectionSource, Method, Slot, bpy_struct, class_of, function, getter, make, prepared, setter, sources, struct, tell

#: The list in `bpy.data`: its type, what `id_type` calls it, and whether a new one has a user, and a fake one.
KINDS = {
    "brushes": ("Brush", "BRUSH", 0, True), "linestyles": ("FreestyleLineStyle", "LINESTYLE", 0, False), "masks": ("Mask", "MASK", 0, True),
    "palettes": ("Palette", "PALETTE", 0, True), "particles": ("ParticleSettings", "PARTICLE", 0, False), "texts": ("Text", "TEXT", 0, True),
    "textures": ("Texture", "TEXTURE", 0, False), "screens": ("Screen", "SCREEN", 1, False), "workspaces": ("WorkSpace", "WORKSPACE", 1, False),
    "window_managers": ("WindowManager", "WINDOWMANAGER", 1, False),
}
ROOT = "@"
lists = {k: {} for k in KINDS}
_state = {"next": 0, "ready": False, "empty": False}


class Gone(dict):
    """The data of a data-block that was removed."""

    def __init__(self, name):
        self.name = name

    def _fail(self, *args):
        raise ReferenceError("StructRNA of type %s has been removed" % self.name)
    get = __getitem__ = __setitem__ = __contains__ = setdefault = _fail


def is_kept(obj):
    return obj._path.startswith(ROOT)


def split(path):
    """The list, the number and the rest of a path such as `@screens/3.areas[0]`."""
    head, _, rest = path[1:].partition(".")
    kind, _, n = head.partition("/")
    return kind, int(n), rest


def text(obj):
    """What `repr` shows."""
    kind, n, rest = split(obj._path)
    block = lists[kind].get(n)
    if block is None:
        return str(obj)
    out = "bpy.data.%s[%r]" % (kind, block._data.get("name", ""))
    if not rest:
        return out
    return out + ("..." + obj.bl_rna.identifier if obj.bl_rna.pathless or obj.bl_rna.identifier in ("AssetLibraryReference", "PaletteColor") or kind == "window_managers" else "." + rest)


def unique(kind, name, but=None):
    taken = {b._data["name"] for b in lists[kind].values() if b is not but and b._data is not (but._data if but is not None else None)}
    while len(name.encode()) > 255:
        name = name[:-1]
    if name not in taken:
        return name
    base, dot, digits = name.rpartition(".")
    if not (dot and digits.isdigit()):
        base = name
    n = 1
    while "%s.%03d" % (base, n) in taken:
        n += 1
    return "%s.%03d" % (base, n)


def rename(obj, name):
    kind, _, rest = split(obj._path)
    obj._data["name"] = name if rest else unique(kind, name or KINDS[kind][0], obj)


def add(kind, data, type=None):
    _state["next"] += 1
    n = _state["next"]
    obj = make(class_of(struct(type or KINDS[kind][0])), 0, "%s%s/%d" % (ROOT, kind, n), data)
    lists[kind][n] = obj
    return obj


def new(kind, name, of=None, **more):
    ready()
    tell("bpy.data." + kind)
    data = {"name": unique(kind, name or KINDS[kind][0]), "use_fake_user": KINDS[kind][3], "rna:users": KINDS[kind][2]}
    data.update(more)
    return add(kind, data, of)


def retype(obj, type):
    """A texture of another type is of another class: the list has a new object for the same data."""
    kind, n, _ = split(obj._path)
    obj._data["type"] = type
    lists[kind][n] = make(class_of(struct(schema.REFINE["Texture"].get(type, "Texture"))), 0, obj._path, obj._data)


def owner(obj):
    kind, n, _ = split(obj._path)
    return lists[kind].get(n)


def _blocks_in(v):
    if isinstance(v, bpy_struct):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from _blocks_in(x)
    elif type(v) is list and v and not isinstance(v[0], (int, float, str)):
        for x in v:
            yield from _blocks_in(x)


def users_of(obj):
    """How many of the kept data-blocks, and of the properties that only scripts set, point at one."""
    from .rna import _kept
    found = [b for k in lists for b in lists[k].values() for x in _blocks_in(b._data) if x == obj]
    return found, sum(1 for v in _kept.values() if isinstance(v, bpy_struct) and v == obj)


def remove(kind, obj):
    ready()
    if obj is None or not is_kept(obj) or split(obj._path)[0] != kind:
        raise TypeError("Expected a %s" % KINDS[kind][0])
    from .rna import _kept
    for k in [k for k, v in _kept.items() if isinstance(v, bpy_struct) and v == obj]:
        del _kept[k]
    for b in users_of(obj)[0]:
        for k in [k for k, v in b._data.items() if isinstance(v, bpy_struct) and v == obj]:
            b._data[k] = None
    lists[kind].pop(split(obj._path)[1], None)
    obj._data = Gone(type(obj).__name__)


class Kept(CollectionSource):
    def __init__(self, kind):
        self.kind = kind

    def _list(self):
        from .data import natural
        ready()
        return sorted(lists[self.kind].values(), key=lambda b: natural(b._data["name"]))

    def count(self, obj):
        ready()
        return len(lists[self.kind])

    def item(self, obj, i):
        return self._list()[i]

    def names(self, obj):
        return [b._data["name"] for b in self._list()]


# The start of a new file

def _linked(v):
    """Puts data-blocks in place of the names that startup.json.xz has for them."""
    if type(v) is dict:
        if "rna:block" in v:
            from .data import root
            kind, name = v["rna:block"]
            if kind in KINDS:
                return next((b for b in lists[kind].values() if b._data["name"] == name), None)
            return getattr(root, kind).get(name)
        return {k: _linked(x) for k, x in v.items()}
    return [_linked(x) for x in v] if type(v) is list and v and type(v[0]) is dict else v


def ready():
    """Reads the start of a new file when a script first asks for it."""
    if _state["ready"]:
        return
    _state["ready"] = True
    with lzma.open(os.path.join(os.path.dirname(__file__), "startup.json.xz"), "rt", encoding="utf-8") as f:
        table = json.load(f)
    if _state["empty"]:
        table["linestyles"] = table["palettes"] = []
    made = [add(kind, data, data.pop("rna:type")) for kind in KINDS for data in table.get(kind, ())]
    for b in made:
        for k in list(b._data):
            b._data[k] = _linked(b._data[k])


def clear(empty=False):
    """A new file: what scripts made is gone, and the start is as before. An empty one has no line style and no palette."""
    for kind in KINDS:
        if kind == "window_managers":
            continue
        for b in lists[kind].values():
            b._data = Gone(type(b).__name__)
        lists[kind].clear()
    manager = dict(lists["window_managers"])
    lists["window_managers"].clear()
    _state["empty"] = empty
    if _state["ready"]:
        _state["ready"] = False
        ready()
        for n, b in manager.items():
            fresh = next(iter(lists["window_managers"].values()))
            keep = {k: v for k, v in b._data.items() if k not in ("windows", "name")}
            fresh._data.update(keep)
            b._data = fresh._data


# What every data-block has

def _users(self):
    found, others = users_of(self)
    return self._data.get("rna:users", 0) + len(found) + others + bool(self._data.get("use_fake_user"))


def _library(self):
    return None


READ = {
    "users": _users, "name_full": lambda self: self._data["name"] if "name" in self._data else self.name, "library": _library,
    "id_type": lambda self: KINDS[split(self._path)[0]][1], "session_uid": lambda self: split(self._path)[1] | 0x40000000,
    "is_evaluated": lambda self: self._data.get("rna:evaluated", False), "original": lambda self: lists[split(self._path)[0]][split(self._path)[1]],
    "is_runtime_data": lambda self: False, "is_embedded_data": lambda self: False, "animation_data": lambda self: None,
    "tag": lambda self: self._data.get("tag", False),
}


def _copy(self):
    import copy
    kind, _, _ = split(self._path)

    def fresh(v):
        return {k: fresh(x) for k, x in v.items()} if type(v) is dict else [fresh(x) for x in v] if type(v) is list else copy.copy(v) if type(v) is set else v
    data = fresh(self._data)
    data["name"] = unique(kind, data["name"])
    data["rna:users"] = 0
    return add(kind, data, type(self).__name__)


def _rename(self, name, mode="NEVER"):
    kind = split(self._path)[0]
    old = self.name
    other = next((b for b in lists[kind].values() if b._data["name"] == name and b != self), None)
    if other is not None and (mode == "ALWAYS" or mode == "SAME_ROOT" and other.name.partition(".")[0] == old.partition(".")[0]):
        other._data["name"] = ""
        self._data["name"] = name
        other._data["name"] = unique(kind, name, other)
        return "RENAMED_COLLISION_FORCED"
    if old == name:
        return "UNCHANGED"
    rename(self, name)
    return "RENAMED_NO_COLLISION" if other is None else "RENAMED_COLLISION_ADJUSTED"


def _remap(self, new):
    for b in users_of(self)[0]:
        for k in [k for k, v in b._data.items() if isinstance(v, bpy_struct) and v == self]:
            b._data[k] = new


def _no_animation(self):
    raise NotImplementedError("Animation of a %s is not in this port of Blender yet" % type(self).__name__)


CALL = {
    "copy": _copy, "rename": _rename, "user_remap": _remap, "user_clear": lambda self: self._data.__setitem__("rna:users", 0),
    "user_of_id": lambda self, id: sum(b == self for b in users_of(id)[0]), "evaluated_get": lambda self, depsgraph: self,
    "animation_data_create": _no_animation, "animation_data_clear": lambda self: None,
}


def _write_tag(self, value):
    self._data["tag"] = value


@getter("AreaSpaces.active")
def active_space(self):
    return self[0] if len(self) else None


# The window shows the scene that the document is at.
@getter("Window.scene")
def window_scene(self):
    return call("scene.current")


@setter("Window.scene")
def set_window_scene(self, scene):
    call("scene.set_current", scene)


@getter("Window.view_layer")
def window_layer(self):
    from .objects import current_layer
    return current_layer()


def prepare(cls):
    """Gives the class of a kept data-block its own way to read what every data-block has."""
    base = struct("ID")
    for name, read in READ.items():
        p = struct(cls.__name__).find(name)
        if p is None:
            continue
        slot = Slot(p, base)
        slot.read = read
        slot.write = _write_tag if name == "tag" else None
        type.__setattr__(cls, name, slot)
    for name, run in CALL.items():
        m = Method(base.own_functions[name], base)
        m.run = run
        type.__setattr__(cls, name, m)


for _kind, (_type, _, _, _) in KINDS.items():
    sources["BlendData." + _kind] = Kept(_kind)
    prepared[_type] = prepare


# New and gone

def _new(kind):
    return lambda self, name, *rest: new(kind, name)


def _removed(kind):
    def run(self, block, do_unlink=True, do_id_user=True, do_ui_user=True):
        users = block.users - bool(block.use_fake_user)
        if not do_unlink and users > 0:
            raise RuntimeError("Error: %s '%s' must have zero users to be removed, found %d (try with do_unlink=True parameter)\n"
                               % (struct(KINDS[kind][0]).name, block.name, users))
        remove(kind, block)
    return run


def _tagged(kind):
    def run(self, value):
        ready()
        for b in lists[kind].values():
            b._data["tag"] = value
    return run


for _kind in KINDS:
    _s = struct("BlendData").find(_kind).srna
    if _s is not None:
        for _name, _make in (("new", _new), ("remove", _removed), ("tag", _tagged)):
            function(_s.identifier + "." + _name)(_make(_kind))


@function("BlendDataTextures.new")
def new_texture(self, name, type):
    return new("textures", name, schema.REFINE["Texture"].get(type, "Texture"), type=type)


@function("BlendDataBrushes.new")
def new_brush(self, name, mode="TEXTURE_PAINT"):
    use = {"SCULPT": "use_paint_sculpt", "VERTEX_PAINT": "use_paint_vertex", "WEIGHT_PAINT": "use_paint_weight", "TEXTURE_PAINT": "use_paint_image",
           "SCULPT_CURVES": "use_paint_sculpt_curves"}
    modes = {n: k == mode for k, n in use.items() if struct("Brush").find(n) is not None}
    return new("brushes", name, **modes)


@function("BlendDataMasks.new")
def new_mask(self, name):
    return new("masks", name or "Mask", frame_start=1, frame_end=100)


# Texts

def _lines(self):
    lines = self._data.get("lines")
    if not lines:
        lines = self._data["lines"] = [{"body": ""}]
    return lines


@function("BlendDataTexts.new")
def new_text(self, name):
    return new("texts", name, lines=[{"body": ""}])


@function("BlendDataTexts.load")
def load_text(self, filepath, internal=False):
    import bpy
    path = bpy.path.abspath(filepath)
    try:
        with open(path, encoding="utf-8", errors="replace", newline="") as f:
            body = f.read()
    except OSError as e:
        raise RuntimeError("Error: Cannot read '%s': %s\n" % (filepath, e.strerror)) from None
    b = new("texts", os.path.basename(path), filepath="" if internal else filepath, is_in_memory=internal)
    _put(b, body)
    b._data["is_dirty"] = False
    return b


def _put(self, body):
    self._data["lines"] = [{"body": x} for x in body.split("\n")]


def _place(self, name):
    lines = _lines(self)
    line, at = self._data.get(name, (0, 0))
    line = min(max(line, 0), len(lines) - 1)
    return line, min(max(at, 0), len(lines[line]["body"]))


def _cursor(self, line, at, select):
    lines = _lines(self)
    line = min(max(line, 0), len(lines) - 1)
    at = min(max(at, 0), len(lines[line]["body"]))
    self._data["rna:select"] = line, at
    if not select:
        self._data["rna:current"] = line, at


@function("Text.as_string")
def as_string(self):
    return "\n".join(x["body"] for x in _lines(self))


@function("Text.from_string")
def from_string(self, text):
    _put(self, text)
    _to_end(self)
    self._data["is_dirty"] = True


@function("Text.clear")
def clear_text(self):
    self._data["lines"] = [{"body": ""}]
    _cursor(self, 0, 0, False)
    self._data["is_dirty"] = True


def _to_end(self):
    lines = _lines(self)
    _cursor(self, len(lines) - 1, len(lines[-1]["body"]), False)


@function("Text.write")
def write_text(self, text):
    write(self, text)
    # `rna_Text_write` leaves the cursor at the end of the text.
    _to_end(self)


def write(self, text):
    lines = _lines(self)
    (a, i), (b, j) = sorted((_place(self, "rna:current"), _place(self, "rna:select")))
    parts = (lines[a]["body"][:i] + text).split("\n")
    at = len(parts[-1])
    tail = lines[b]["body"][j:]
    parts[-1] += tail
    lines[a:b + 1] = [{"body": x} for x in parts]
    _cursor(self, a + len(parts) - 1, at, False)
    self._data["is_dirty"] = True


@function("Text.cursor_set")
def cursor_set(self, line, character=0, select=False):
    _cursor(self, line, character, select)


@function("Text.select_set")
def select_set(self, line_start, char_start, line_end, char_end):
    def end(n):
        return n + len(_lines(self)) if n < 0 else n

    def last(line, n):
        body = _lines(self)[min(max(line, 0), len(_lines(self)) - 1)]["body"]
        return n + len(body) + 1 if n < 0 else n
    a, b = end(line_start), end(line_end)
    _cursor(self, a, last(a, char_start), False)
    _cursor(self, b, last(b, char_end), True)


@function("Text.is_syntax_highlight_supported")
def is_syntax_highlight_supported(self):
    return os.path.splitext(self.name)[1].lower() in (".py", ".osl", ".glsl", ".pov", ".inc", ".ini", ".mcr", ".mac") or "." not in self.name


def _text_slots(cls):
    prepare(cls)

    def slot(name, read, write=None):
        s = Slot(struct("Text").find(name), struct("Text"))
        s.read, s.write = read, write
        type.__setattr__(cls, name, s)

    def line(name):
        def read(self):
            i = _place(self, name)[0]
            return make(class_of(struct("TextLine")), 0, "%s.lines[%d]" % (self._path, i), _lines(self)[i])
        return read
    slot("current_line", line("rna:current"))
    slot("select_end_line", line("rna:select"))
    for name, key in (("current", "rna:current"), ("select_end", "rna:select")):
        slot(name + "_line_index", lambda self, key=key: _place(self, key)[0], lambda self, v, key=key: self._data.__setitem__(key, (v, _place(self, key)[1])))
        slot(name + "_character", lambda self, key=key: _place(self, key)[1], lambda self, v, key=key: self._data.__setitem__(key, (_place(self, key)[0], v)))
    slot("is_in_memory", lambda self: not self._data.get("filepath"))
    type.__setattr__(cls, "region_as_string", region_as_string)
    type.__setattr__(cls, "region_from_string", region_from_string)


def _region(self, range):
    """`py_parse_optional_region`"""
    if range is not None:
        try:
            (a, i), (b, j) = range
        except (TypeError, ValueError):
            raise TypeError("range must be 2-item sequence, not %s" % type(range).__name__) from None
        select_set(self, a, i, b, j)
    return sorted((_place(self, "rna:current"), _place(self, "rna:select")))


def region_as_string(self, *, range=None):
    """The text of a range, or of the selection."""
    (a, i), (b, j) = _region(self, range)
    lines = [x["body"] for x in _lines(self)[a:b + 1]]
    lines[-1] = lines[-1][:j]
    lines[0] = lines[0][i:]
    return "\n".join(lines)


def region_from_string(self, body, /, *, range=None):
    """Puts text in the place of a range, or of the selection."""
    _region(self, range)
    write(self, body)


prepared["Text"] = _text_slots


# Palettes

@function("PaletteColors.new")
def new_color(self):
    items = self._obj._data.setdefault("colors", [])
    items.append({"color": [0.0, 0.0, 0.0]})
    self._obj._data["rna:active"] = len(items) - 1
    return self._at(len(items) - 1)


@getter("PaletteColors.active")
def active_color(self):
    i = self._obj._data.get("rna:active", 0)
    return self._at(i) if i < len(self) else None


@setter("PaletteColors.active")
def set_active_color(self, color):
    self._obj._data["rna:active"] = next((i for i, c in enumerate(self) if c == color), 0)


@function("PaletteColors.remove")
def remove_color(self, color):
    items = self._obj._data.setdefault("colors", [])
    i = next((i for i, x in enumerate(items) if color is not None and x is color._data), None)
    if i is None:
        raise RuntimeError("Error: Palette '%s' does not contain color given\n" % self._obj.name)
    del items[i]
    self._obj._data["rna:active"] = min(self._obj._data.get("rna:active", 0), max(len(items) - 1, 0))


@function("PaletteColors.clear")
def clear_colors(self):
    self._obj._data.setdefault("colors", []).clear()

