# SPDX-License-Identifier: GPL-3.0-or-later
# Ports the keying sets of source/blender/makesrna/intern/rna_animation.cc and rna_scene.cc.
"""Keying sets: which properties are keyed together."""
from _blood import call

from .rna import CollectionSource, class_of, function, getter, make, setter, sources, struct

NEW = {"bl_idname": "KeyingSet", "bl_label": "Keying Set", "bl_description": "", "paths": [], "active_path": 0, "is_path_absolute": True, "use_insertkey_override_needed": False,
       "use_insertkey_override_visual": False, "use_insertkey_needed": False, "use_insertkey_visual": False}


def sets(scene):
    return call("doc.get", scene, "keying_sets")


def put(scene, all):
    call("doc.set_raw", scene, "keying_sets", all)


def keying_set(scene, i):
    return make(class_of(struct("KeyingSet")), scene, "keying_sets[%d]" % i)


def place(self):
    return int(self._path.partition("[")[2].partition("]")[0])


def builtins():
    """Those that scripts registered."""
    from .register import found
    return [cls for (kind, _), cls in found.items() if kind == "KeyingSetInfo"]


def builtin(i):
    cls = builtins()[i]
    return make(class_of(struct("KeyingSet")), 0, "", dict(
        NEW, bl_idname=getattr(cls, "bl_idname", cls.__name__), bl_label=cls.bl_label, bl_description=getattr(cls, "bl_description", "") or "", is_path_absolute=False, paths=[]))


sources["Scene.keying_sets"] = CollectionSource(lambda s: len(sets(s._id)), lambda s, i: keying_set(s._id, i), lambda s: [x["bl_label"] for x in sets(s._id)])
sources["Scene.keying_sets_all"] = CollectionSource(
    lambda s: len(sets(s._id)) + len(builtins()), lambda s, i: keying_set(s._id, i) if i < len(sets(s._id)) else builtin(i - len(sets(s._id))),
    lambda s: [x["bl_label"] for x in sets(s._id)] + [c.bl_label for c in builtins()])
sources["KeyingSet.paths"] = CollectionSource(
    lambda s: len(paths(s)), lambda s, i: make(class_of(struct("KeyingSetPath")), s._id, "%s.paths[%d]" % (s._path, i)) if s._id else None, lambda s: [p["data_path"] for p in paths(s)])


def paths(self):
    return self._data["paths"] if self._data is not None else call("doc.get", self._id, self._path + ".paths")
getter("KeyingSet.type_info")(lambda self: None)


@function("KeyingSets.new")
def new_set(self, idname="KeyingSet", name="KeyingSet"):
    from .objects import unique_name
    scene = self._obj._id
    all = sets(scene)
    idname = unique_name(idname or name or "KeyingSet", [x["bl_idname"] for x in all])
    label = unique_name(name or idname or "Keying Set", [x["bl_label"] for x in all])
    put(scene, all + [dict(NEW, bl_idname=idname, bl_label=label)])
    call("doc.set_raw", scene, "active_keying_set", len(all))
    return keying_set(scene, len(all))


@getter("KeyingSets.active_index", "KeyingSetsAll.active_index")
def active_index(self):
    return call("doc.get", self._obj._id, "active_keying_set")


@setter("KeyingSets.active_index", "KeyingSetsAll.active_index")
def set_active_index(self, v):
    call("doc.set_raw", self._obj._id, "active_keying_set", v)


@getter("KeyingSets.active", "KeyingSetsAll.active")
def active(self):
    i = active_index(self)
    if i >= 0:
        return keying_set(self._obj._id, i) if i < len(sets(self._obj._id)) else None
    return builtin(-i - 2) if i < -1 and -i - 2 < len(builtins()) else None


@setter("KeyingSets.active", "KeyingSetsAll.active")
def set_active(self, v):
    if v is None:
        i = -1
    elif v._id:
        i = place(v)
    else:
        i = next((-k - 2 for k, c in enumerate(builtins()) if getattr(c, "bl_idname", c.__name__) == v.bl_idname), -1)
    set_active_index(self, i)


@function("KeyingSet.refresh")
def refresh(self):
    """Only sets that a script describes are made anew."""


@function("KeyingSetPaths.add")
def add_path(self, target_id, data_path, index=-1, group_method="KEYINGSET", group_name=""):
    ks = self._obj
    all = sets(ks._id)
    mine = all[place(ks)]
    whole = index == -1
    for p in mine["paths"]:
        if p["id"] == target_id and p["data_path"] == data_path and p["array_index"] == (0 if whole else index):
            return None
    mine["paths"].append({
        "id": target_id, "id_type": target_id.id_type if target_id is not None else "OBJECT", "data_path": data_path, "array_index": 0 if whole else index, "use_entire_array": whole,
        "group": group_name, "group_method": group_method, "use_insertkey_override_needed": False, "use_insertkey_override_visual": False, "use_insertkey_needed": False, "use_insertkey_visual": False})
    mine["active_path"] = len(mine["paths"])
    put(ks._id, all)
    return self[len(self) - 1]


@function("KeyingSetPaths.remove")
def remove_path(self, path):
    ks = self._obj
    all = sets(ks._id)
    i = int(path._path.rpartition("[")[2][:-1])
    if path._id != ks._id or i >= len(all[place(ks)]["paths"]):
        raise RuntimeError("Error: Keying set path could not be removed\n")
    del all[place(ks)]["paths"][i]
    all[place(ks)]["active_path"] = 0
    put(ks._id, all)


@function("KeyingSetPaths.clear")
def clear_paths(self):
    ks = self._obj
    all = sets(ks._id)
    all[place(ks)].update(paths=[], active_path=0)
    put(ks._id, all)


def current(self):
    """Which one is active, counting from 1."""
    return call("doc.get", self._obj._id, self._obj._path + ".active_path")


getter("KeyingSetPaths.active_index")(lambda self: max(current(self) - 1, 0))
setter("KeyingSetPaths.active_index")(lambda self, v: call("doc.set_raw", self._obj._id, self._obj._path + ".active_path", v + 1))
getter("KeyingSetPaths.active")(lambda self: self[current(self) - 1] if 0 < current(self) <= len(self) else None)
setter("KeyingSetPaths.active")(lambda self, v: setattr(self, "active_index", int(v._path.rpartition("[")[2][:-1]) if v is not None else -1))
