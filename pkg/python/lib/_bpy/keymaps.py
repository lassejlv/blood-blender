# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/makesrna/intern/rna_wm_api.cc and what it needs of source/blender/windowmanager/intern/wm_keymap.cc.
"""Shortcuts: the key configurations that scripts and add-ons fill. Nothing listens to them yet."""
import json
import os

from .rna import CollectionSource, class_of, function, getter, make, setter, sources, struct

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "keymaps.json"), encoding="utf-8") as _f:
    TABLE = json.load(_f)
MODIFIERS = ("shift", "ctrl", "alt", "oskey", "hyper")
WORDS = {name: words for name, _, _, words in TABLE["maps"] if words}


def new(type_name, **data):
    return make(class_of(struct(type_name)), 0, "", data)


def config(name, user=False, maps=()):
    return new("KeyConfig", name=name, is_user_defined=user, preferences=None, _maps=[keymap(*m) for m in maps])


def keymap(name, space="EMPTY", region="WINDOW", modal=False):
    return new("KeyMap", name=name, bl_owner_id="", space_type=space, region_type=region, is_modal=modal, is_user_modified=False, show_expanded_items=False, show_expanded_children=False,
               _items=[], _next=1)


class _Configs:
    all = None


def configs():
    if _Configs.all is None:
        own = [(name, space, region, words is not None) for name, space, region, words in TABLE["maps"]]
        _Configs.all = [config("Blender", False, own), config("Blender addon"), config("Blender user", False, own)]
        _Configs.active = _Configs.all[0]
    return _Configs.all


sources["WindowManager.keyconfigs"] = CollectionSource(lambda o: len(configs()), lambda o, i: configs()[i], lambda o: [k._data["name"] for k in configs()])
sources["KeyConfig.keymaps"] = CollectionSource(lambda o: len(o._data["_maps"]), lambda o, i: o._data["_maps"][i], lambda o: [k._data["name"] for k in o._data["_maps"]])
sources["KeyMap.keymap_items"] = CollectionSource(lambda o: len(o._data["_items"]), lambda o, i: o._data["_items"][i], lambda o: [k._data["idname"] for k in o._data["_items"]])


def words(keymap):
    return WORDS.get(keymap._data["name"]) or [["NONE", "", "", "NONE", 0]]


def word(row):
    return new("EnumPropertyItem", identifier=row[0], name=row[1], description=row[2], icon=row[3], value=row[4])


sources["KeyMap.modal_event_values"] = CollectionSource(lambda o: len(words(o)), lambda o, i: word(words(o)[i]), lambda o: [w[0] for w in words(o)])


@getter("KeyConfigurations.active")
def active(self):
    configs()
    return _Configs.active


@setter("KeyConfigurations.active")
def set_active(self, value):
    configs()
    _Configs.active = value


#: Whether Blender's own scripts are loaded. Until then a Blender without a window has no default configuration, and
#: they do without the shortcuts of their tools.
READY = False


@getter("KeyConfigurations.default")
def default(self):
    return configs()[0] if READY else None


for _n, _i in (("addon", 1), ("user", 2)):
    getter("KeyConfigurations." + _n)(lambda self, i=_i: configs()[i])


@function("KeyConfigurations.new")
def new_config(self, name):
    for k in configs():
        if k._data["name"] == name:
            k._data["_maps"].clear()
            return k
    _Configs.all.append(config(name, True))
    return _Configs.all[-1]


@function("KeyConfigurations.remove")
def remove_config(self, keyconfig):
    if keyconfig not in configs():
        raise RuntimeError("Error: KeyConfig '%s' cannot be removed\n" % keyconfig.name)
    _Configs.all.remove(keyconfig)
    if _Configs.active == keyconfig:
        _Configs.active = _Configs.all[0]


@function("KeyConfigurations.update")
def update(self, keep_properties=False):
    return None


def find(maps, name, space, region):
    for k in maps:
        d = k._data
        if d["name"] == name and d["space_type"] == space and d["region_type"] == region:
            return k
    return None


@function("KeyMaps.new")
def new_keymap(self, name, space_type="EMPTY", region_type="WINDOW", modal=False, tool=False):
    maps = self._obj._data["_maps"]
    k = find(maps, name, space_type, region_type)
    if k is None:
        k = keymap(name, space_type, region_type, modal)
        maps.append(k)
    return k


@function("KeyMaps.remove")
def remove_keymap(self, keymap):
    maps = self._obj._data["_maps"]
    if keymap not in maps:
        raise RuntimeError("Error: KeyMap '%s' cannot be removed\n" % keymap.name)
    maps.remove(keymap)


@function("KeyMaps.clear")
def clear(self):
    if not self._obj.is_user_defined:
        raise RuntimeError("Error: Not a user defined KeyConfig\n")
    self._obj._data["_maps"].clear()


@function("KeyMaps.find")
def find_keymap(self, name, space_type="EMPTY", region_type="WINDOW"):
    return find(self._obj._data["_maps"], name, space_type, region_type)


@function("KeyMaps.find_modal")
def find_modal(self, name):
    return None


@function("KeyMaps.find_match")
def find_match(self, keymap):
    return find(self._obj._data["_maps"], keymap.name, keymap.space_type, keymap.region_type)


@function("KeyMap.active")
def active_keymap(self):
    return find(configs()[2]._data["_maps"], self.name, self.space_type, self.region_type) or self


@function("KeyMap.restore_to_default", "KeyMap.restore_item_to_default")
def restore(self, *item):
    return None


def add(keymap, head, **data):
    d = keymap._data
    item = new("KeyMapItem", id=d["_next"], active=True, show_expanded=False, is_user_modified=False, is_user_defined=False, **data)
    d["_next"] += 1
    d["_items"].insert(0 if head else len(d["_items"]), item)
    return item


def held(any, *mods):
    """-1 stands for any."""
    return dict(zip(MODIFIERS, [-1] * 5 if any else [max(-1, min(1, int(m))) for m in mods]))


@function("KeyMapItems.new")
def new_item(self, idname, type, value, any=False, shift=0, ctrl=0, alt=0, oskey=0, hyper=0, key_modifier="NONE", direction="ANY", repeat=False, head=False):
    if self._obj.is_modal:
        raise RuntimeError("Error: Not a non-modal keymap\n")
    return add(self._obj, head, idname=idname, propvalue="NONE", type=type, value=value, key_modifier=key_modifier, direction=direction, repeat=repeat, _props=None,
               **held(any, shift, ctrl, alt, oskey, hyper))


@function("KeyMapItems.new_modal")
def new_modal(self, propvalue, type, value, any=False, shift=0, ctrl=0, alt=0, oskey=0, hyper=0, key_modifier="NONE", direction="ANY", repeat=False):
    if not self._obj.is_modal:
        raise RuntimeError("Error: Not a modal keymap\n")
    known = [w[0] for w in words(self._obj)]
    return add(self._obj, False, idname="", propvalue=propvalue if propvalue in known else "NONE", type=type, value=value, key_modifier=key_modifier, direction=direction, repeat=repeat,
               _props=None, **held(any, shift, ctrl, alt, oskey, hyper))


def copied(props):
    if props is None:
        return None
    return type(props)._copy(props) if hasattr(type(props), "_copy") else make(type(props), props._id, props._path, dict(props._data))


@function("KeyMapItems.new_from_item")
def new_from_item(self, item, head=False):
    if self._obj.is_modal == bool(item.idname):
        raise RuntimeError("Error: Cannot mix modal/non-modal items\n")
    d = {k: v for k, v in item._data.items() if k not in ("id", "active", "show_expanded", "is_user_modified", "is_user_defined", "_props")}
    return add(self._obj, head, _props=copied(item._data["_props"]), **d)


@function("KeyMapItems.remove")
def remove_item(self, item):
    items = self._obj._data["_items"]
    if item not in items:
        raise RuntimeError("Error: KeyMapItem '%s' not found in KeyMap '%s'\n" % (item.idname, self._obj.name))
    items.remove(item)


@function("KeyMapItems.from_id")
def from_id(self, id):
    return next((i for i in self._obj._data["_items"] if i.id == id), None)


@function("KeyMapItems.find_match")
def find_match_item(self, keymap, item):
    return next((i for i in self._obj._data["_items"] if i.idname == item.idname and same_event(i, item)), None)


@getter("KeyMapItem.name")
def item_name(self):
    from .ops import operator_struct, upper
    if not self.idname:
        return self.propvalue
    try:
        return operator_struct(upper(self.idname)).name
    except Exception:
        return upper(self.idname)


@getter("KeyMapItem.properties")
def item_properties(self):
    from .ops import operator_struct, upper
    d = self._data
    if d["_props"] is None and d["idname"]:
        try:
            d["_props"] = make(class_of(operator_struct(upper(d["idname"]))), 0, "", {})
        except Exception:
            d["_props"] = new("OperatorProperties")
    return d["_props"]


@setter("KeyMapItem.idname")
def set_idname(self, value):
    if value != self._data["idname"]:
        self._data["idname"], self._data["_props"] = value, None


@getter("KeyMapItem.map_type")
def map_type(self):
    return next((k for k, types in TABLE["kinds"].items() if self._data["type"] in types), "KEYBOARD")


@setter("KeyMapItem.map_type")
def set_map_type(self, value):
    if value != map_type(self):
        self._data["type"] = {"KEYBOARD": "A", "MOUSE": "LEFTMOUSE", "NDOF": "NDOF_MOTION", "TEXTINPUT": "TEXTINPUT", "TIMER": "TIMER"}[value]
        self._data["value"] = "PRESS"


@setter("KeyMapItem.type")
def set_type(self, value):
    """Only keys of the same kind."""
    known = TABLE["types"].get(map_type(self))
    if known and value not in known:
        raise TypeError('bpy_struct: item.attr = val: enum "%s" not found in (%s)' % (value, ", ".join("'%s'" % k for k in known)))
    self._data["type"] = value


@getter("KeyMapItem.any")
def any_modifier(self):
    return all(self._data[m] == -1 for m in MODIFIERS)


@setter("KeyMapItem.any")
def set_any(self, value):
    for m in MODIFIERS:
        self._data[m] = -1 if value else 0


for _m in MODIFIERS:
    getter("KeyMapItem.%s_ui" % _m)(lambda self, m=_m: bool(self._data[m]))
    setter("KeyMapItem.%s_ui" % _m)(lambda self, value, m=_m: self._data.__setitem__(m, int(value)))


@function("KeyMapItem.to_string")
def to_string(self, compact=False):
    d = self._data
    out = [TABLE["modifiers"][m] for m in MODIFIERS if d[m] == 1]

    def key(name):
        given = TABLE["names"].get(name)
        return given[compact] if given else next(e.name for e in struct("KeyMapItem").find("type").enum_items if e.identifier == name)
    if d["key_modifier"] != "NONE":
        out.append(key(d["key_modifier"]))
    if d["type"] != "NONE":
        out.append({"DOUBLE_CLICK": "dbl-", "CLICK_DRAG": "drag-"}.get(d["value"], "") + key(d["type"]))
    return " ".join(out)


def same_event(a, b):
    """WM_keymap_item_compare"""
    a, b = a._data, b._data
    if not a["active"] or not b["active"]:
        return False
    if "ANY" not in (a["value"], b["value"]):
        if a["value"] != b["value"]:
            return False
        if a["value"] == "CLICK_DRAG" and a["direction"] != b["direction"]:
            return False
    return a["type"] == b["type"] and a["key_modifier"] == b["key_modifier"] and all(-1 in (a[m], b[m]) or a[m] == b[m] for m in MODIFIERS)


@function("KeyMapItem.compare")
def compare(self, item):
    return item is not None and same_event(self, item)
