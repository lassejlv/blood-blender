# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/makesrna/intern/rna_action.cc, rna_fcurve.cc and rna_animation.cc,
# python/intern/bpy_rna_anim.cc and animrig/intern/keyframing.cc.
"""Animation: actions with their slots, layers and channels, F-curves, keys, and `keyframe_insert`.

A curve is known here by its data path and index, which are unique among the curves of a slot, so that it stays the same
one when others come and go."""
import json
import re
from array import array
from functools import lru_cache

from _blood import call

from .data import new_block
from .rna import (PUBLIC, UNSTORED, CollectionSource, block_of, bpy_struct, class_of, function, getter, make, quoted, raw_getter, setter, sources, struct)

INTERPOLATION = ("CONSTANT", "LINEAR", "BEZIER", "BACK", "BOUNCE", "CIRC", "CUBIC", "ELASTIC", "EXPO", "QUAD", "QUART", "QUINT", "SINE")
EASING = ("AUTO", "EASE_IN", "EASE_OUT", "EASE_IN_OUT")
HANDLES = ("FREE", "AUTO", "VECTOR", "ALIGNED", "AUTO_CLAMPED", "ALIGNED")
KEY_TYPES = ("KEYFRAME", "EXTREME", "BREAKDOWN", "JITTER", "MOVING_HOLD", "GENERATED")
MIX = ("REPLACE", "OFFSET", "ADD", "SUBTRACT", "MULTIPLY")
#: The two letters that stand for a kind of data-block, as in DNA_ID_enums.h.
ID_CODES = {"SCENE": "SC", "COLLECTION": "GR", "OBJECT": "OB", "MESH": "ME", "CURVE": "CU", "LIGHT": "LA", "CAMERA": "CA", "MATERIAL": "MA", "WORLD": "WO", "NODETREE": "NT", "ARMATURE": "AR",
            "LATTICE": "LT", "META": "MB", "SPEAKER": "SK", "LIGHT_PROBE": "LP", "VOLUME": "VO", "POINTCLOUD": "PT", "CURVES": "CV", "GREASEPENCIL": "GP", "IMAGE": "IM", "FONT": "VF",
            "SOUND": "SO", "ACTION": "AC", "KEY": "KE", "TEXTURE": "TE", "PARTICLE": "PA", "BRUSH": "BR", "CACHEFILE": "CF", "LINESTYLE": "LS", "MASK": "MS", "MOVIECLIP": "MC",
            "PALETTE": "PL", "PAINTCURVE": "PC", "SCREEN": "SR", "TEXT": "TX", "WINDOWMANAGER": "WM", "WORKSPACE": "WS", "LIBRARY": "LI"}
TYPES = {code: name for name, code in ID_CODES.items()}
#: Where each property of a key is among the numbers that stand for it, and how many it takes.
KEY = {"handle_left": (0, 2), "co": (2, 2), "handle_right": (4, 2), "interpolation": (6, 1), "easing": (7, 1), "handle_left_type": (8, 1), "handle_right_type": (9, 1), "type": (10, 1),
       "select_left_handle": (11, 1), "select_control_point": (12, 1), "select_right_handle": (13, 1), "back": (14, 1), "amplitude": (15, 1), "period": (16, 1)}
WIDTH = 17
NAMES = {"interpolation": INTERPOLATION, "easing": EASING, "handle_left_type": HANDLES, "handle_right_type": HANDLES, "type": KEY_TYPES}
CURVE = ("extrapolation", "auto_smoothing", "select", "active", "visible", "mute", "lock", "disabled", "modifiers_off", "keys", "samples", "group")

PLACE = re.compile(r'^layers\[(\d+)\](?:\.strips\[(\d+)\](?:\.channelbags\[#(-?\d+)\](?:\.fcurves\[("(?:[^"\\]|\\.)*"),(-?\d+)\](?:\.\w+\[(\d+)\])?|\.groups\[(\d+)\])?)?)?')


#: A driver is a curve of the data-block itself.
DRIVER_PLACE = re.compile(r'^animation_data\.drivers\[("(?:[^"\\]|\\.)*"),(-?\d+)\](?:\.\w+\[(\d+)\])?')


@lru_cache(4096)
def place(path):
    """The numbers in a path: layer, strip, slot, data path, index, then the key or the group."""
    if path.startswith("animation_data.drivers"):
        data_path, index, key = DRIVER_PLACE.match(path).groups()
        return 0, 0, 0, json.loads(data_path), int(index), int(key or 0)
    layer, strip, slot, data_path, index, key, group = PLACE.match(path).groups()
    return int(layer), int(strip or 0), int(slot or 0), json.loads(data_path) if data_path else "", int(index or 0), int(key or group or 0)


def curve_call(name, self, *args):
    return call("act." + name, self._id, *place(self._path)[:5], *(memoryview(x) if isinstance(x, array) else x for x in args))


def of(type, n, path):
    return make(class_of(struct(type)), n, path)


def fail(text):
    raise RuntimeError("Error: %s\n" % text)


# Actions

def whole(action):
    return call("act.about", action._id)


def set_whole(action, **new):
    v = dict(zip(("on", "start", "end", "first", "last", "cyclic"), whole(action)), **new)
    call("act.set_about", action._id, v["on"], v["start"], v["end"], v["cyclic"])


getter("Action.is_empty")(lambda self: not call("act.slots", self._id) and not call("act.layers", self._id))
getter("Action.is_action_legacy")(lambda self: not call("act.slots", self._id) and not call("act.layers", self._id))
getter("Action.is_action_layered")(lambda self: True)
getter("Action.use_frame_range")(lambda self: whole(self)[0])
getter("Action.use_cyclic")(lambda self: whole(self)[5])
setter("Action.use_cyclic")(lambda self, v: set_whole(self, cyclic=v))
raw_getter("Action.curve_frame_range")(lambda self: whole(self)[3:5])
raw_getter("Action.frame_range")(lambda self: whole(self)[1:3] if whole(self)[0] else whole(self)[3:5])
#: The ends of a range that is not in use: the document only keeps one that is.
_idle = {}


@setter("Action.use_frame_range")
def set_use_range(self, v):
    on, start, end = whole(self)[:3]
    if on and not v:
        _idle[self._id] = start, end
    start, end = (start, end) if on else _idle.get(self._id, (0.0, 0.0))
    set_whole(self, on=v, start=start, end=end)


def ends(action):
    on, start, end = whole(action)[:3]
    return (start, end) if on else _idle.get(action._id, (0.0, 0.0))


def set_ends(action, start, end):
    if whole(action)[0]:
        set_whole(action, start=start, end=end)
    else:
        _idle[action._id] = start, end


getter("Action.frame_start")(lambda self: ends(self)[0])
getter("Action.frame_end")(lambda self: ends(self)[1])
setter("Action.frame_start")(lambda self, v: set_ends(self, v, max(v, ends(self)[1])))
setter("Action.frame_end")(lambda self, v: set_ends(self, min(v, ends(self)[0]), v))


@setter("Action.frame_range")
def set_frame_range(self, v):
    set_whole(self, on=True, start=v[0], end=v[1])


@function("Action.deselect_keys")
def deselect_keys(self):
    for l in self.layers:
        for s in l.strips:
            for b in s.channelbags:
                for f in b.fcurves:
                    v = numbers(f)
                    for name in ("select_left_handle", "select_control_point", "select_right_handle"):
                        i = KEY[name][0]
                        v[i::WIDTH] = array("f", bytes(4 * (len(v) // WIDTH)))
                    curve_call("set_keys", f, v)


@function("Action.fcurve_ensure_for_datablock")
def ensure_for_block(self, datablock, data_path, index=0, group_name=""):
    a = datablock.animation_data
    if a is None or a.action != self:
        raise RuntimeError("Invalid Input Error: Assign action \"%s\" to \"%s\" before calling this function\n" % (self.name, datablock.name))
    if not data_path:
        raise RuntimeError("Invalid Input Error: F-Curve data path empty, invalid argument\n")
    slot = slot_for_keys(datablock, a)
    first_strip(self)
    owner, p, _ = find_target(datablock, data_path)
    new = (data_path, index) not in [(f.data_path, f.array_index) for f in slot_bag(self, slot).fcurves]
    f = ensure(slot_bag(self, slot), data_path, index, group_name or default_group(datablock, owner, data_path))
    if new and p is not None:
        curve_call("flags", f, p.type != "FLOAT", p.type in ("BOOLEAN", "ENUM"))
    return f


# Slots

def slot(action, handle):
    return of("ActionSlot", action, "slots[#%d]" % handle)


def handle_of(self):
    return int(self._path[len("slots[#"):-1])


def about_slot(self):
    h = handle_of(self)
    for x in call("act.slots", self._id):
        if x[0] == h:
            return x
    raise ReferenceError("StructRNA of type ActionSlot has been removed")


def put_slot(self, field, v):
    call("act.set_slot", self._id, handle_of(self), field, v)


sources["Action.slots"] = CollectionSource(
    lambda a: len(call("act.slots", a._id)), lambda a, i: slot(a._id, call("act.slots", a._id)[i][0]), lambda a: [x[1] for x in call("act.slots", a._id)])
getter("ActionSlot.handle")(handle_of)
getter("ActionSlot.identifier")(lambda self: about_slot(self)[1])
getter("ActionSlot.name_display")(lambda self: about_slot(self)[1][2:])
getter("ActionSlot.active")(lambda self: about_slot(self)[2])
getter("ActionSlot.select")(lambda self: about_slot(self)[3])
getter("ActionSlot.show_expanded")(lambda self: about_slot(self)[4])
setter("ActionSlot.select")(lambda self, v: put_slot(self, "select", v))
setter("ActionSlot.show_expanded")(lambda self, v: put_slot(self, "show_expanded", v))
getter("ActionSlot.target_id_type")(lambda self: TYPES.get(about_slot(self)[1][:2], "UNSPECIFIED"))


@getter("ActionSlot.target_id_type_icon")
def slot_icon(self):
    p = struct("ActionSlot").find("target_id_type")
    return ICONS.get(self.target_id_type, 0) if p is not None else 0


ICONS = {}


def rename_slot(self, text):
    """Those who have the slot remember what it was called."""
    users = slot_users(self)
    put_slot(self, "identifier", text)
    for u in users:
        call("act.assign", u._id, self._id, handle_of(self))


@setter("ActionSlot.identifier")
def set_identifier(self, v):
    if len(v) < 3:
        print("Error: Action slot identifiers should be at least three characters")
        return
    code = about_slot(self)[1][:2]
    if v[:2] != code:
        print("Warning: Attempted to set slot identifier to \"%s\", but the type prefix does not match the slot's 'target_id_type' \"%s\". Setting to \"%s\" instead.\n" % (v, code, code + v[2:]))
    rename_slot(self, code + v[2:])


@setter("ActionSlot.name_display")
def set_display(self, v):
    if not v:
        print("Error: Action slot display names cannot be empty")
        return
    rename_slot(self, about_slot(self)[1][:2] + v)


@setter("ActionSlot.target_id_type")
def set_target(self, v):
    had = about_slot(self)[1]
    if had[:2] != "XX":
        print("WARNING: ignoring assignment to target_id_type of Slot '%s' in Action 'AC%s'. A Slot's target_id_type can only be changed when currently 'UNSPECIFIED'." % (
            had, self.id_data.name))
        return
    put_slot(self, "identifier", ID_CODES.get(v, "XX") + had[2:])


@function("ActionSlot.users")
def slot_users(self):
    h, action = handle_of(self), self._id
    out = []
    for u in call("doc.users", action):
        a = u.animation_data
        if a is not None and a.action is not None and a.action._id == action and a.action_slot_handle == h:
            out.append(u)
    return out


@function("ActionSlot.duplicate")
def duplicate_slot(self):
    return slot(self._id, call("act.slot_copy", self._id, handle_of(self)))


@function("ActionSlots.new")
def new_slot(self, id_type, name):
    if not name:
        fail("Invalid slot name '': name must not be empty.")
    return slot(self._obj._id, call("act.slot_add", self._obj._id, ID_CODES.get(id_type, "XX"), name))


@function("ActionSlots.remove")
def remove_slot(self, action_slot):
    for u in slot_users(action_slot):
        call("act.assign", u._id, self._obj._id, 0)
    if action_slot._id != self._obj._id or not call("act.slot_remove", self._obj._id, handle_of(action_slot)):
        fail("This slot does not belong to this Action")


@getter("ActionSlots.active")
def active_slot(self):
    return next((slot(self._obj._id, x[0]) for x in call("act.slots", self._obj._id) if x[2]), None)


@setter("ActionSlots.active")
def set_active_slot(self, v):
    for x in call("act.slots", self._obj._id):
        if v is None and x[2]:
            call("act.set_slot", self._obj._id, x[0], "active", False)
    if v is not None:
        put_slot(v, "active", True)


PUBLIC["ActionSlot"] = lambda self: "slots" + quoted(about_slot(self)[1])


# Layers and strips

def layers(action):
    return call("act.layers", action._id)


sources["Action.layers"] = CollectionSource(lambda a: len(layers(a)), lambda a, i: of("ActionLayer", a._id, "layers[%d]" % i), lambda a: [x[0] for x in layers(a)])
for _i, _n in enumerate(("name", "influence")):
    getter("ActionLayer." + _n)(lambda self, i=_i: layers(self)[place(self._path)[0]][i])
    setter("ActionLayer." + _n)(lambda self, v, n=_n: call("act.set_layer", self._id, place(self._path)[0], n, v))
sources["ActionLayer.strips"] = CollectionSource(
    lambda l: layers(l)[place(l._path)[0]][3], lambda l, i: of("ActionKeyframeStrip", l._id, "%s.strips[%d]" % (l._path, i)))
getter("ActionStrip.type")(lambda self: "KEYFRAME")


@function("ActionLayers.new")
def new_layer(self, name):
    a = self._obj
    if len(layers(a)):
        fail("An Action may not have more than one layer")
    call("act.layer_add", a._id, name)
    return of("ActionLayer", a._id, "layers[0]")


@function("ActionLayers.remove")
def remove_layer(self, anim_layer):
    i = place(anim_layer._path)[0]
    if anim_layer._id != self._obj._id or i >= len(layers(self._obj)):
        fail("This layer does not belong to this Action")
    call("act.layer_remove", self._obj._id, i)


@function("ActionStrips.new")
def new_strip(self, type="KEYFRAME"):
    l = self._obj
    if len(self):
        fail("A layer may not have more than one strip")
    call("act.strip_add", l._id, place(l._path)[0])
    return self[0]


@function("ActionStrips.remove")
def remove_strip(self, anim_strip):
    l, s = place(anim_strip._path)[:2]
    if anim_strip._id != self._obj._id or s >= len(self):
        fail("This strip does not belong to this layer")
    call("act.strip_remove", self._obj._id, l, s)


def first_strip(action):
    if not len(layers(action)):
        call("act.layer_add", action._id, "Layer")
    if not layers(action)[0][3]:
        call("act.strip_add", action._id, 0)


# Channel bags

def bag(strip, handle):
    return of("ActionChannelbag", strip._id, "%s.channelbags[#%d]" % (strip._path, handle))


def handles(strip):
    return call("act.bags", strip._id, *place(strip._path)[:2])


def slot_bag(action, slot):
    strip = action.layers[0].strips[0]
    h = handle_of(slot)
    if h not in handles(strip):
        call("act.bag_add", action._id, 0, 0, h)
    return bag(strip, h)


sources["ActionKeyframeStrip.channelbags"] = CollectionSource(lambda s: len(handles(s)), lambda s, i: bag(s, handles(s)[i]))
getter("ActionChannelbag.slot_handle")(lambda self: place(self._path)[2])
getter("ActionChannelbag.slot")(lambda self: slot(self._id, place(self._path)[2]))


@function("ActionKeyframeStrip.channelbag")
def find_bag(self, slot, ensure=False):
    if slot is None:
        fail("Cannot return channelbag when slot is None")
    h = handle_of(slot)
    if h not in handles(self):
        if not ensure:
            return None
        call("act.bag_add", self._id, *place(self._path)[:2], h)
    return bag(self, h)


@function("ActionKeyframeStrip.key_insert")
def key_insert(self, slot, data_path, array_index, value, time):
    if slot is None:
        fail("Slot cannot be None")
    return call("act.insert", self._id, handle_of(slot), data_path, array_index, "", time, value, False, False, False, False, False, False, 0) == 0


@function("ActionChannelbags.new")
def new_bag(self, slot):
    h = handle_of(slot)
    if h in handles(self._obj):
        fail("A channelbag for this slot already exists")
    call("act.bag_add", self._obj._id, *place(self._obj._path)[:2], h)
    return bag(self._obj, h)


@function("ActionChannelbags.remove")
def remove_bag(self, channelbag):
    h = place(channelbag._path)[2]
    if channelbag._id != self._obj._id or h not in handles(self._obj):
        fail("This channelbag does not belong to this strip")
    call("act.bag_remove", self._obj._id, *place(self._obj._path)[:2], h)


# Groups

def groups(self):
    return curve_call("groups", self)


def about_group(self):
    g = groups(self)
    i = place(self._path)[5]
    if i >= len(g):
        raise ReferenceError("StructRNA of type ActionGroup has been removed")
    return g[i]


def group(bag, i):
    return of("ActionGroup", bag._id, "%s.groups[%d]" % (bag._path, i))


sources["ActionChannelbag.groups"] = CollectionSource(lambda b: len(groups(b)), group, lambda b: [g[0] for g in groups(b)])
for _i, _n in ((0, "name"), (3, "mute"), (4, "lock"), (5, "select"), (6, "show_expanded"), (7, "show_expanded_graph")):
    getter("ActionGroup." + _n)(lambda self, i=_i: about_group(self)[i])
    setter("ActionGroup." + _n)(lambda self, v, n=_n: curve_call("set_group", self, place(self._path)[5], n, v))


def bag_of(self):
    return of("ActionChannelbag", self._id, self._path[:self._path.index("]", self._path.index("channelbags")) + 1])


sources["ActionGroup.channels"] = CollectionSource(lambda g: about_group(g)[2], lambda g, i: bag_of(g).fcurves[about_group(g)[1] + i])


@function("ActionChannelbagGroups.new")
def new_group(self, name):
    return group(self._obj, curve_call("group_add", self._obj, name))


@function("ActionChannelbagGroups.remove")
def remove_group(self, action_group):
    i = place(action_group._path)[5]
    if bag_of(action_group) != self._obj or i >= len(self) or not curve_call("group_remove", self._obj, i):
        fail("Could not remove the F-Curve Group from the collection because it does not exist in the collection")


def public(self):
    """The path as Blender writes it."""
    l, s, h, path, index, k = place(self._path)
    text = "layers" + quoted(layers(self)[l][0])
    kind = self.bl_rna.identifier
    if kind == "ActionLayer":
        return text
    text += ".strips[%d]" % s
    if kind == "ActionKeyframeStrip":
        return text
    bags = call("act.bags", self._id, l, s)
    text += ".channelbags[%d]" % (bags.index(h) if h in bags else -1)
    if kind == "FCurve":
        return text + ".fcurves[%d]" % [list(x) for x in curves(self)].index([path, index])
    return text + ".groups" + quoted(about_group(self)[0]) if kind == "ActionGroup" else text


for _n in ("ActionLayer", "ActionKeyframeStrip", "ActionChannelbag", "ActionGroup", "FCurve"):
    PUBLIC[_n] = public
UNSTORED.update(("ActionSlot", "ActionLayer", "ActionKeyframeStrip", "ActionChannelbag", "ActionGroup", "FCurve", "Keyframe", "FCurveSample"))


# F-curves

def curve(bag, path, index):
    return of("FCurve", bag._id, "%s.fcurves[%s,%d]" % (bag._path, json.dumps(path, ensure_ascii=False), index))


def curves(bag):
    return curve_call("curves", bag)


sources["ActionChannelbag.fcurves"] = CollectionSource(lambda b: len(curves(b)), lambda b, i: curve(b, *curves(b)[i]))


def ensure(bag, path, index, group):
    f = curve(bag, path, index)
    curve_call("curve_add", f, group or "")
    return f


def has(bag, path, index):
    return [path, index] in [list(x) for x in curves(bag)]


def named(path):
    if not path:
        fail("F-Curve data path empty, invalid argument")


@function("ActionChannelbagFCurves.new")
def new_curve(self, data_path, index=0, group_name=""):
    named(data_path)
    if has(self._obj, data_path, index):
        fail("F-Curve '%s[%d]' already exists in this channelbag" % (data_path, index))
    return ensure(self._obj, data_path, index, group_name)


@function("ActionChannelbagFCurves.ensure")
def ensure_curve(self, data_path, index=0, group_name=""):
    named(data_path)
    return ensure(self._obj, data_path, index, group_name)


@function("ActionChannelbagFCurves.find")
def find_curve(self, data_path, index=0):
    named(data_path)
    return curve(self._obj, data_path, index) if has(self._obj, data_path, index) else None


@function("ActionChannelbagFCurves.new_from_fcurve")
def curve_like(self, source, data_path=None):
    path = data_path or source.data_path
    if has(self._obj, path, source.array_index):
        fail("F-Curve '%s[%d]' already exists in this channelbag" % (path, source.array_index))
    f = ensure(self._obj, path, source.array_index, "")
    curve_call("set_keys", f, numbers(source))
    for n in ("extrapolation", "auto_smoothing", "select", "mute", "lock", "hide"):
        setattr(f, n, getattr(source, n))
    curve_call("set_keys", f, numbers(source))
    return f


@function("ActionChannelbagFCurves.remove")
def remove_curve(self, fcurve):
    if bag_of(fcurve) != self._obj or not has(self._obj, fcurve.data_path, fcurve.array_index):
        fail("F-Curve not found")
    curve_call("curve_remove", fcurve)


@function("ActionChannelbagFCurves.clear")
def clear_curves(self):
    curve_call("curves_clear", self._obj)


def about_curve(self, field):
    return curve_call("curve", self)[CURVE.index(field)]


getter("FCurve.data_path")(lambda self: (curve_call("curve", self), place(self._path)[3])[1])
getter("FCurve.array_index")(lambda self: place(self._path)[4])
getter("FCurve.extrapolation")(lambda self: ("CONSTANT", "LINEAR")[about_curve(self, "extrapolation")])
setter("FCurve.extrapolation")(lambda self, v: curve_call("set_curve", self, "extrapolation", int(v == "LINEAR")))
getter("FCurve.auto_smoothing")(lambda self: ("NONE", "CONT_ACCEL")[about_curve(self, "auto_smoothing")])
setter("FCurve.auto_smoothing")(lambda self, v: curve_call("set_curve", self, "auto_smoothing", v == "CONT_ACCEL"))
getter("FCurve.hide")(lambda self: not about_curve(self, "visible"))
getter("FCurve.is_valid")(lambda self: not about_curve(self, "disabled"))
for _n in ("select", "mute", "lock"):
    getter("FCurve." + _n)(lambda self, n=_n: about_curve(self, n))
for _n in ("select", "mute", "lock", "hide", "is_valid"):
    setter("FCurve." + _n)(lambda self, v, n=_n: curve_call("set_curve", self, n, v))


def beside(self, path, index):
    """The path of a curve that has got another path or index."""
    if self._path.startswith("animation_data"):
        return "animation_data.drivers[%s,%d]" % (json.dumps(path, ensure_ascii=False), index)
    return curve(bag_of(self), path, index)._path


@setter("FCurve.data_path")
def set_data_path(self, v):
    curve_call("set_curve", self, "data_path", v)
    self._path = beside(self, v, self.array_index)


@setter("FCurve.array_index")
def set_array_index(self, v):
    path = self.data_path
    curve_call("set_curve", self, "array_index", v)
    self._path = beside(self, path, v)


@getter("FCurve.is_empty")
def curve_is_empty(self):
    v = curve_call("curve", self)
    return not v[CURVE.index("keys")] and not v[CURVE.index("samples")]


@getter("FCurve.group")
def curve_group(self):
    i = about_curve(self, "group")
    return None if i < 0 else group(bag_of(self), i)


@setter("FCurve.group")
def set_curve_group(self, v):
    if v is None:
        print("ERROR: one of the ID's for the groups to assign to is invalid")
        return
    if self.group == v:
        print("ERROR: F-Curve already belongs to this group")
        return
    curve_call("curve_group", self, v.name)


#: How a curve is colored: the document has no place for it.
_colors = {}


def remember_color(f, prop):
    kind = prop.subtype
    if kind in ("TRANSLATION", "XYZ", "EULER", "COLOR", "COORDINATES"):
        _colors[f._id, f._path] = "AUTO_RGB"
    elif kind == "QUATERNION":
        _colors[f._id, f._path] = "AUTO_YRGB"


getter("FCurve.color_mode")(lambda self: _colors.get((self._id, self._path), "AUTO_RAINBOW"))
setter("FCurve.color_mode")(lambda self, v: _colors.__setitem__((self._id, self._path), v))


@function("FCurve.evaluate")
def evaluate(self, frame):
    return curve_call("evaluate", self, frame)


@function("FCurve.range")
def curve_range(self):
    from mathutils import Vector
    v = numbers(self)
    if not v:
        v = [s for s in samples(self)]
        return Vector((v[0], v[-2])) if v else Vector((0.0, 0.0))
    return Vector((v[KEY["co"][0]], v[len(v) - WIDTH + KEY["co"][0]]))


@function("FCurve.update")
def update(self):
    curve_call("update", self)


@function("FCurve.convert_to_samples")
def to_samples(self, start, end):
    if about_curve(self, "samples"):
        return
    if start >= end:
        fail("Invalid frame range (%d - %d). Start Frame is larger than End Frame" % (start, end))
    curve_call("to_samples", self, start, end - 1)


@function("FCurve.convert_to_keyframes")
def to_keys(self, start, end):
    if not about_curve(self, "samples"):
        fail("F-Curve already has keyframes" if about_curve(self, "keys") else "F-Curve has no sampled points")
    if start >= end:
        fail("Invalid frame range (%d - %d). Start Frame is larger than End Frame" % (start, end))
    curve_call("to_keys", self, start, end)


@function("FCurve.bake")
def bake(self, start, end, step=1.0, remove="IN_RANGE"):
    if start >= end:
        fail("Invalid frame range (%d - %d). Start Frame is larger than End Frame" % (start, end))
    curve_call("bake", self, start, end, step, ("NONE", "IN_RANGE", "OUT_RANGE", "ALL").index(remove))


@function("FCurve.update_autoflags")
def update_autoflags(self, data):
    owner = data
    name = self.data_path.rpartition(".")[2]
    p = owner.bl_rna.find(name)
    if p is None:
        fail("Data does not have a property with this path")
    curve_call("flags", self, p.type != "FLOAT", p.type in ("BOOLEAN", "ENUM"))


def samples(self):
    return memoryview(curve_call("samples", self)).cast("f").tolist()


def sample(f, i):
    v = samples(f)
    return make(class_of(struct("FCurveSample")), f._id, "%s.sampled_points[%d]" % (f._path, i), {"co": v[i * 2:i * 2 + 2], "select": False})


sources["FCurve.sampled_points"] = CollectionSource(lambda f: about_curve(f, "samples"), sample)


# Keys

def numbers(f):
    """All the keys of a curve, `WIDTH` numbers each."""
    v = array("f")
    v.frombytes(curve_call("keys", f))
    return v


def key_at(f, i):
    return of("Keyframe", f._id, "%s.keyframe_points[%d]" % (f._path, i))


def read_key(self):
    v = array("f")
    v.frombytes(curve_call("key", self, place(self._path)[5]))
    return v


def write_key(self, v):
    curve_call("set_key", self, place(self._path)[5], v)


def key_column(f, name):
    at, n = KEY.get("co" if name == "co_ui" else name, (None, 0))
    if at is None:
        return None
    v = numbers(f)
    out = array("f", bytes(4 * n * (len(v) // WIDTH)))
    for k in range(n):
        out[k::n] = v[at + k::WIDTH]
    if name in NAMES:
        return values_of(name)(out)
    return [x != 0 for x in out] if name.startswith("select") else out


def table(name):
    """From the numbers here to those of Blender."""
    items = struct("Keyframe").find(name).enum_items
    return [items[n].value for n in NAMES[name]]


def values_of(name):
    t = table(name)
    return lambda out: [t[int(x)] for x in out]


def set_key_column(f, name, seq):
    at, n = KEY.get(name, (None, 0))
    if at is None:
        return False
    seq = seq.reshape(-1).tolist() if hasattr(seq, "reshape") else seq
    if name in NAMES:
        t = {}
        for i, x in enumerate(table(name)):
            t.setdefault(x, i)
        seq = [t.get(int(x), 0) for x in seq]
    v = numbers(f)
    new = array("f", [float(x) for x in seq])
    for k in range(n):
        v[at + k::WIDTH] = new[k::n]
    curve_call("set_keys", f, v)
    return True


sources["FCurve.keyframe_points"] = CollectionSource(lambda f: about_curve(f, "keys"), key_at, column=key_column, set_column=set_key_column)
for _n in ("handle_left", "co", "handle_right"):
    raw_getter("Keyframe." + _n)(lambda self, at=KEY[_n][0]: list(read_key(self)[at:at + 2]))
raw_getter("Keyframe.co_ui")(lambda self: list(read_key(self)[2:4]))
for _n in NAMES:
    getter("Keyframe." + _n)(lambda self, at=KEY[_n][0], names=NAMES[_n]: names[int(read_key(self)[at])])
for _n in ("select_left_handle", "select_control_point", "select_right_handle"):
    getter("Keyframe." + _n)(lambda self, at=KEY[_n][0]: read_key(self)[at] != 0)
for _n in ("back", "amplitude", "period"):
    getter("Keyframe." + _n)(lambda self, at=KEY[_n][0]: read_key(self)[at])


def key_setter(name):
    at, n = KEY[name]
    names = NAMES.get(name)

    def put(self, v):
        x = read_key(self)
        if n > 1:
            x[at:at + n] = array("f", [float(y) for y in v])
        else:
            x[at] = float(names.index(v)) if names else float(v)
        write_key(self, x)
    setter("Keyframe." + name)(put)


for _n in KEY:
    key_setter(_n)


@setter("Keyframe.co_ui")
def set_co_ui(self, v):
    x = read_key(self)
    move = v[0] - x[2], v[1] - x[3]
    for at in (0, 4):
        x[at] += move[0]
        x[at + 1] += move[1]
    x[2], x[3] = v[0], v[1]
    write_key(self, x)


@function("FCurveKeyframePoints.insert")
def insert_point(self, frame, value, options=frozenset(), keyframe_type="KEYFRAME"):
    f = self._obj
    i = curve_call("key_insert", f, frame, value, "NEEDED" in options, "REPLACE" in options, "FAST" in options, "CYCLE_AWARE" in options, KEY_TYPES.index(keyframe_type))
    return None if i < 0 else key_at(f, i)


@function("FCurveKeyframePoints.add")
def add_points(self, count):
    if count <= 0:
        return
    v = numbers(self._obj)
    v.extend(array("f", [0, 0, 0, 0, 0, 0, INTERPOLATION.index("BEZIER"), 0, HANDLES.index("AUTO_CLAMPED"), HANDLES.index("AUTO_CLAMPED"), 0, 1, 1, 1, 0, 0, 0]) * count)
    curve_call("set_keys", self._obj, v)


@function("FCurveKeyframePoints.remove")
def remove_point(self, keyframe, fast=False):
    i = place(keyframe._path)[5]
    if not keyframe._path.startswith(self._obj._path) or i >= len(self):
        fail("Keyframe not in F-Curve")
    curve_call("key_remove", self._obj, i, fast)


@function("FCurveKeyframePoints.clear")
def clear_points(self):
    curve_call("set_keys", self._obj, array("f"))


for _n, _c in (("sort", "sort"), ("deduplicate", "deduplicate"), ("handles_recalc", "handles")):
    function("FCurveKeyframePoints." + _n)(lambda self, c=_c: curve_call(c, self._obj))


# The animation of a data-block

@setter("AnimData.action")
def set_action(self, v):
    call("act.assign", self._id, v, None)


@getter("AnimData.action_slot")
def action_slot(self):
    a, h = self.action, self.action_slot_handle
    return slot(a._id, h) if a is not None and h and any(x[0] == h for x in call("act.slots", a._id)) else None


@setter("AnimData.action_slot")
def set_action_slot(self, v):
    a = self.action
    if a is None:
        fail("Cannot set slot without an assigned Action.")
    if v is None:
        call("act.assign", self._id, a, 0)
        return
    if v._id != a._id:
        fail("This slot (%s) does not belong to the assigned Action." % v.identifier)
    if v.target_id_type not in ("UNSPECIFIED", block_of(self._id).id_type):
        fail("This slot (%s) is not suitable for this data-block type (%s)" % (v.identifier, ID_CODES[block_of(self._id).id_type]))
    call("act.assign", self._id, a, handle_of(v))


def suitable(self):
    a = self.action
    kind = ID_CODES.get(block_of(self._id).id_type)
    return [] if a is None else [slot(a._id, x[0]) for x in call("act.slots", a._id) if x[1][:2] in ("XX", kind)]


sources["AnimData.action_suitable_slots"] = CollectionSource(lambda s: len(suitable(s)), lambda s, i: suitable(s)[i], lambda s: [x.identifier for x in suitable(s)])


def slot_for_keys(id, data):
    """`assign_action_ensure_slot_for_keying`"""
    if data.action_slot is None:
        action = data.action
        call("act.assign", id._id, action, None)
        if not data.action_slot_handle:
            h = call("act.slot_add", action._id, ID_CODES[id.id_type], id.name)
            call("act.assign", id._id, action, h)
    return data.action_slot


LAST = re.compile(r'^(.*?)(?:(?:^|\.)(\w+)|\[("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')\])$')


def find_target(id, path):
    """The struct a path leads to, the property there, and its name when it is a custom one."""
    m = LAST.match(path)
    if m is None:
        return None, None, None
    before, name, custom = m.group(1), m.group(2), m.group(3)
    try:
        owner = id.path_resolve(before) if before else id
    except ValueError:
        return None, None, None
    if not isinstance(owner, bpy_struct):
        return None, None, None
    if custom is not None:
        key = custom[1:-1].replace('\\"', '"').replace("\\\\", "\\")
        return (owner, None, key) if key in owner.keys() else (None, None, None)
    return owner, owner.bl_rna.find(name), None


def default_group(id, owner, path):
    """`default_channel_group_for_path`"""
    kind = owner.bl_rna.identifier if owner is not None else ""
    if kind == "PoseBone":
        return owner.name
    if kind == "Object" and any(x in path for x in ("location", "rotation", "scale")):
        return "Object Transforms"
    return ""


def parse(self, name, path, index, where=None):
    """`pyrna_struct_anim_args_parse`: the data-block, the struct with the property, the property, the key when it is a custom one, the whole path and the index."""
    where = where or "bpy_struct.%s()" % name
    if path is None:
        raise TypeError("%s() missing required argument 'data_path' (pos 1)" % where)
    if not isinstance(path, str):
        raise TypeError("%s() argument 1 must be str, not %s" % (where, type(path).__name__))
    id = self if self.bl_rna.is_id else self.id_data
    if self.bl_rna.is_id:
        if re.search(r"\w\[\d+\]$", path) and find_target(self, path[:path.rindex("[")])[1] is not None and find_target(self, path[:path.rindex("[")])[1].type != "COLLECTION":
            raise ValueError("%s path includes index, must be a separate argument" % where)
        owner, prop, custom = find_target(self, path)
    else:
        owner, prop, custom = (find_target(self, path) if path.startswith("[") else (self, self.bl_rna.find(path), None))
    if owner is None or prop is None and custom is None:
        raise TypeError('%s property "%s" not found' % (where, path))
    if prop is not None and not prop.is_animatable:
        raise TypeError('%s property "%s" not animatable' % (where, path))
    value = owner[custom] if custom is not None else getattr(owner, prop.identifier)
    many = getattr(prop, "is_array", False) if prop is not None else not isinstance(value, (int, float, str))
    if not many:
        if index != -1:
            raise TypeError('%s index %d was given while property "%s" is not an array' % (where, index, path))
        index = 0
    elif not -1 <= index < len(value):
        raise TypeError('%s index out of range "%s", given %d, array length is %d' % (where, path, index, len(value)))
    full = path if self.bl_rna.is_id else (self.path_from_id(path) if custom is None else self.path_from_id() + path)
    return id, owner, prop, custom, value, many, full, index


def whole_name(self, path):
    """`pyrna_struct_anim_args_parse_no_resolve_fallback`: the path from the data-block, whether or not it leads anywhere."""
    owner = self.path_from_id()
    return owner + (path if path.startswith("[") else "." + path) if owner else path


FLAGS = ("INSERTKEY_NEEDED", "INSERTKEY_VISUAL", "INSERTKEY_REPLACE", "INSERTKEY_AVAILABLE", "INSERTKEY_CYCLE_AWARE")


def keyframe_insert(self, /, data_path=None, *, index=-1, frame=None, group=None, options=frozenset(), keytype="KEYFRAME"):
    """Insert a keyframe on the property given, adding fcurves and animation data when necessary."""
    if not isinstance(options, (set, frozenset)):
        raise TypeError("keyframe_insert() argument 5 must be set, not %s" % type(options).__name__)
    for o in options:
        if o not in FLAGS:
            raise ValueError("bpy_struct.keyframe_insert(): '%s' not found in (%s)" % (o, ", ".join("'%s'" % f for f in FLAGS)))
    if keytype not in KEY_TYPES:
        raise ValueError("bpy_struct.keyframe_insert(): '%s' not found in (%s)" % (keytype, ", ".join("'%s'" % i.identifier for i in struct("Keyframe").find("type").enum_items)))
    id, owner, prop, custom, value, many, path, index = parse(self, "keyframe_insert", data_path, index)
    if frame is None:
        from .context import root
        frame = root.scene.frame_current
    data = id.animation_data_create()
    if data.action is None:
        if "INSERTKEY_AVAILABLE" in options:
            print("Warning: Could not insert keyframe: 1 F-Curve(s) could not be created")
            return False
        call("act.assign", id._id, new_block("ACTION", id.name + "Action"), None)
    slot = slot_for_keys(id, data)
    if "INSERTKEY_VISUAL" in options:
        value = visual(owner, prop, value)
    kind = prop.type if prop is not None else {bool: "BOOLEAN", int: "INT"}.get(type(value[0] if many else value), "FLOAT")
    if kind == "ENUM":
        value = sum(prop.enum_items[x].value for x in value) if prop.is_enum_flag else prop.enum_items[value].value
    elif kind == "STRING" or isinstance(value, str):
        raise TypeError('bpy_struct.keyframe_insert() property "%s" not animatable' % data_path)
    given = group is not None
    if group is None:
        group = default_group(id, owner, path)
    first_strip(data.action)
    done = 0
    values = list(value) if many else [value]
    local = data_time(data, frame)
    for i, x in enumerate(values):
        if index != -1 and i != index:
            continue
        fresh = not has(slot_bag(data.action, slot), path, i)
        if fresh and group == "" and given and not {"INSERTKEY_AVAILABLE", "INSERTKEY_REPLACE"} & set(options):
            # An empty name is a name to Blender: every channel gets a group of its own.
            b = slot_bag(data.action, slot)
            curve_call("curve_add", curve(b, path, i), group_name(b))
            curve_call("flags", curve(b, path, i), kind != "FLOAT", kind in ("BOOLEAN", "ENUM"))
        why = call("act.insert", data.action._id, handle_of(slot), path, i, group, float(local), float(x), kind != "FLOAT", kind in ("BOOLEAN", "ENUM"), "INSERTKEY_NEEDED" in options,
                   "INSERTKEY_AVAILABLE" in options, "INSERTKEY_REPLACE" in options, "INSERTKEY_CYCLE_AWARE" in options, KEY_TYPES.index(keytype))
        done += why == 0
        if fresh and why == 0 and prop is not None:
            remember_color(curve(slot_bag(data.action, slot), path, i), prop)
    return done > 0


def group_name(bag):
    had = [g[0] for g in groups(bag)]
    return next(n for n in ["Group"] + ["Group.%03d" % i for i in range(1, len(had) + 2)] if n not in had)


def data_time(data, frame):
    """`nla_time_remap`: only a strip that is being tweaked moves the time."""
    return frame


def visual(owner, prop, value):
    """`visualkey_get_values`: where a constraint or a parent leaves the object or bone."""
    name = prop.identifier if prop is not None else ""
    kind = owner.bl_rna.identifier
    if name not in ("location", "rotation_euler", "rotation_quaternion", "rotation_axis_angle", "scale") or kind not in ("Object", "PoseBone"):
        return value
    if kind == "Object":
        if owner.parent is None and not any(c.enabled for c in owner.constraints):
            return value
        m = owner.matrix_world
    else:
        m = owner.id_data.convert_space(pose_bone=owner, matrix=owner.matrix, from_space="POSE", to_space="LOCAL")
    if name == "location":
        return m.to_translation()
    if name == "scale":
        return m.to_scale()
    if name == "rotation_euler":
        return m.to_euler(owner.rotation_mode, owner.rotation_euler)
    q = m.to_quaternion()
    if name == "rotation_quaternion":
        return q
    axis, angle = q.to_axis_angle()
    return (angle, *axis)


def keyframe_delete(self, /, data_path=None, *, index=-1, frame=None, group=None, options=frozenset(), keytype="KEYFRAME"):
    """Remove a keyframe from this properties fcurve."""
    id, owner, prop, custom, value, many, path, index = parse(self, "keyframe_delete", data_path, index)
    if frame is None:
        from .context import root
        frame = root.scene.frame_current
    data = id.animation_data
    if data is None or data.action is None:
        raise RuntimeError("Error: No action to delete keys from for ID = %s\n" % id.name)
    if data.action_slot is None or not len(layers(data.action)) or not layers(data.action)[0][3]:
        return False
    b = slot_bag(data.action, data.action_slot)
    done = 0
    for i in range(len(value)) if many and index == -1 else [index]:
        if not has(b, path, i):
            continue
        f = curve(b, path, i)
        if f.lock or f.group is not None and f.group.lock:
            print("Warning: Not deleting keyframe for locked F-Curve '%s' for %s '%s'" % (path, struct(type(id).bl_rna.identifier).name, id.name))
            continue
        if curve_call("key_delete", f, float(frame)):
            done += 1
            if f.is_empty:
                curve_call("curve_remove", f)
    return done > 0


bpy_struct.keyframe_insert = keyframe_insert
bpy_struct.keyframe_delete = keyframe_delete


# Markers

def _markers(self):
    return call("doc.get", self._obj._id, self._path())


@function("TimelineMarkers.new", "ActionPoseMarkers.new")
def new_marker(self, name, frame=1):
    items = _markers(self)
    call("doc.set_raw", self._obj._id, self._path(), items + [{"name": name, "frame": frame, "select": True}])
    return self[len(items)]


@function("TimelineMarkers.remove", "ActionPoseMarkers.remove")
def remove_marker(self, marker):
    at = next((i for i, m in enumerate(self) if m == marker), None)
    if at is None:
        raise RuntimeError("Error: Timeline marker '%s' not found in %s '%s'\n" % (marker.name, self._obj.bl_rna.name.lower(), self._obj.name))
    items = _markers(self)
    del items[at]
    call("doc.set_raw", self._obj._id, self._path(), items)


@function("TimelineMarkers.clear")
def clear_markers(self):
    call("doc.set_raw", self._obj._id, self._path(), [])


# The document keeps the modifiers of curves, but scripts cannot reach them yet.
sources["FCurve.modifiers"] = CollectionSource(lambda f: 0, lambda f, i: None)
