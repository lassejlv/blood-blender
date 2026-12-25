# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/makesrna/intern/rna_key.cc and the functions for shape keys of rna_object_api.cc.
"""Shape keys. In Blender they are a data-block of their own, `bpy.data.shape_keys["Key"]`; the document keeps them with
their mesh. A key is known here by the mesh and a number that it keeps when others go."""
from array import array

from _blood import call

from .rna import CollectionSource, class_of, function, get, getter, getters, make, raw_getter, setter, sources, struct

NEW = {"name": "", "select": False, "pos": 0.0, "value": 0.0, "interpolation": "KEY_LINEAR", "vertex_group": "", "relative": 0, "mute": False, "lock_shape": False, "slider_min": 0.0, "slider_max": 1.0}
# Its slider decides how far a value goes.
struct("ShapeKey").find("value").hard_min, struct("ShapeKey").find("value").hard_max = -10.0, 10.0
FIELDS = {"select": "select", "mute": "mute", "lock_shape": "lock_shape", "interpolation": "interpolation", "vertex_group": "vertex_group"}


def about(mesh):
    return call("keys.about", mesh)


def store(mesh, v):
    call("keys.set_about", mesh, v)


def meshes():
    """The meshes with keys, in the order of the names their data-blocks have."""
    import bpy
    return [m for m in bpy.data.meshes if about(m._id)]


def key_of(mesh):
    return make(class_of(struct("Key")), mesh, "shape_keys")


def block(mesh, i):
    return make(class_of(struct("ShapeKey")), mesh, "shape_keys.key_blocks[%d]" % i)


def place(self):
    return int(self._path.partition("[")[2].partition("]")[0])


def read(self):
    v = about(self._id)
    i = place(self)
    if not v or i >= len(v["blocks"]):
        raise ReferenceError("StructRNA of type ShapeKey has been removed")
    return v["blocks"][i]


def write(self, **new):
    v = about(self._id)
    v["blocks"][place(self)].update(new)
    store(self._id, v)


def points(mesh, i):
    return memoryview(call("keys.points", mesh, i)).cast("f").tolist()


def set_points(mesh, i, values):
    call("keys.set_points", mesh, i, memoryview(array("f", values)))


def key_name(mesh):
    i = [m._id for m in meshes()].index(mesh)
    return "Key.%03d" % i if i else "Key"


def text(self):
    """What `repr` gives for a key and all that is in it."""
    inside = inner(self)
    return "bpy.data.shape_keys[%r]" % key_name(self._id) + ("." + inside if inside else "")


def inner(self):
    """The path from the data-block of the keys."""
    from .rna import quoted
    rest = self._path[len("shape_keys"):].lstrip(".")
    if not rest:
        return ""
    end = rest.index("]") + 1
    return "key_blocks" + quoted(read(self)["name"]) + rest[end:]


@getter("Mesh.shape_keys")
def shape_keys(self):
    return key_of(self._id) if about(self._id) else None


sources["BlendData.shape_keys"] = CollectionSource(lambda o: len(meshes()), lambda o, i: key_of(meshes()[i]._id), lambda o: [key_name(m._id) for m in meshes()])
sources["Key.key_blocks"] = CollectionSource(lambda o: len(about(o._id)["blocks"]), lambda o, i: block(o._id, i), lambda o: [b["name"] for b in about(o._id)["blocks"]])


@getter("Key.reference_key")
def reference_key(self):
    return block(self._id, 0)


@getter("Key.user")
def user(self):
    from .rna import block_of
    return block_of(self._id)


getter("Key.use_relative")(lambda self: about(self._id)["use_relative"])
getter("Key.eval_time")(lambda self: about(self._id)["eval_time"])


def of_id(name, own):
    """A property that keys have as a data-block, and not as the mesh that holds them."""
    old, prop = getters.get("ID." + name), struct("ID").find(name)

    def read_id(self):
        if self._path == "shape_keys":
            return own(self)
        return old(self) if old else get(self, prop)
    getters["ID." + name] = read_id


of_id("name", lambda self: key_name(self._id))
of_id("name_full", lambda self: key_name(self._id))
of_id("users", lambda self: 1)
of_id("id_type", lambda self: "KEY")


@setter("Key.use_relative")
def set_use_relative(self, value):
    store(self._id, {**about(self._id), "use_relative": value})


@setter("Key.eval_time")
def set_eval_time(self, value):
    store(self._id, {**about(self._id), "eval_time": value})


for _n, _f in FIELDS.items():
    getter("ShapeKey." + _n)(lambda self, f=_f: read(self)[f])
    setter("ShapeKey." + _n)(lambda self, value, f=_f: write(self, **{f: value}))


@getter("ShapeKey.name")
def name(self):
    return read(self)["name"]


@setter("ShapeKey.name")
def set_name(self, value):
    v = about(self._id)
    i = place(self)
    v["blocks"][i]["name"] = unique(value or "Key", [b["name"] for k, b in enumerate(v["blocks"]) if k != i])
    store(self._id, v)


@getter("ShapeKey.frame")
def frame(self):
    return round(read(self)["pos"] * 100.0, 4)


@getter("ShapeKey.value")
def value(self):
    return read(self)["value"]


@setter("ShapeKey.value")
def set_value(self, value):
    b = read(self)
    write(self, value=max(b["slider_min"], min(b["slider_max"], value)))


@getter("ShapeKey.slider_min")
def slider_min(self):
    return read(self)["slider_min"]


@getter("ShapeKey.slider_max")
def slider_max(self):
    return read(self)["slider_max"]


@setter("ShapeKey.slider_min")
def set_slider_min(self, value):
    b = read(self)
    low = min(value, b["slider_max"])
    write(self, slider_min=low, value=max(low, b["value"]))


@setter("ShapeKey.slider_max")
def set_slider_max(self, value):
    b = read(self)
    high = max(value, b["slider_min"])
    write(self, slider_max=high, value=min(high, b["value"]))


@getter("ShapeKey.relative_key")
def relative_key(self):
    return block(self._id, read(self)["relative"])


@setter("ShapeKey.relative_key")
def set_relative_key(self, value):
    if value is not None and value._id == self._id:
        write(self, relative=place(value))


class Points(CollectionSource):
    """The points of a key, read and written as a whole by `foreach_get` and `foreach_set`."""

    def __init__(self):
        self.item_type = struct("ShapeKeyPoint")

    def count(self, obj):
        return len(points(obj._id, place(obj))) // 3

    def item(self, obj, i):
        return make(class_of(struct("ShapeKeyPoint")), obj._id, "%s.data[%d]" % (obj._path, i))

    def names(self, obj):
        return None

    def column(self, obj, attr):
        return points(obj._id, place(obj))

    def set_column(self, obj, attr, seq):
        set_points(obj._id, place(obj), seq)
        return True


sources["ShapeKey.data"] = sources["ShapeKey.points"] = Points()


def point(self):
    return int(self._path.rpartition("[")[2][:-1])


@raw_getter("ShapeKeyPoint.co")
def co(self):
    i = point(self) * 3
    return points(self._id, place(self))[i:i + 3]


@setter("ShapeKeyPoint.co")
def set_co(self, value):
    v, i = points(self._id, place(self)), point(self) * 3
    v[i:i + 3] = value
    set_points(self._id, place(self), v)


def unique(wanted, names):
    base, dot, number = wanted.rpartition(".")
    if not (dot and number.isdigit()):
        base = wanted
    n, new = 1, wanted
    while new in names:
        new = "%s.%03d" % (base, n)
        n += 1
    return new


def state(obj):
    return about(obj._id) or {"active": 0, "show_only": False}


@getter("Object.active_shape_key_index")
def active_index(self):
    return state(self)["active"]


@setter("Object.active_shape_key_index")
def set_active_index(self, value):
    v = about(self.data._id) if self.type == "MESH" else None
    store(self._id, {**state(self), "active": max(0, min(value, len(v["blocks"]) - 1 if v else 0))})


@getter("Object.active_shape_key")
def active_key(self):
    v = about(self.data._id) if self.type == "MESH" else None
    return block(self.data._id, min(state(self)["active"], len(v["blocks"]) - 1)) if v else None


@getter("Object.show_only_shape_key")
def show_only(self):
    return state(self)["show_only"]


@setter("Object.show_only_shape_key")
def set_show_only(self, value):
    store(self._id, {**state(self), "show_only": value})


@function("Object.shape_key_add")
def shape_key_add(self, name="Key", from_mix=True):
    if self.type != "MESH":
        raise NotImplementedError("shape keys of a %s are not in this port of Blender yet" % self.type.lower())
    mesh = self.data._id
    v = about(mesh)
    rest = [0.0] * (len(self.data.vertices) * 3)
    if v is None:
        self.data.vertices.foreach_get("co", rest)
        v = {"blocks": [], "use_relative": True, "eval_time": 0.0}
    else:
        rest = memoryview(call("keys.mixed", self._id)).cast("f").tolist() if from_mix else points(mesh, 0)
    at = len(v["blocks"])
    v["blocks"].append({**NEW, "name": unique(name or "Key", [b["name"] for b in v["blocks"]]), "pos": v["blocks"][-1]["pos"] + 0.1 if at else 0.0, "value": 1.0})
    set_points(mesh, at, rest)
    store(mesh, v)
    return block(mesh, at)


@function("Object.shape_key_remove")
def shape_key_remove(self, key):
    v = about(self.data._id) if self.type == "MESH" else None
    if v is None or key._id != self.data._id or place(key) >= len(v["blocks"]):
        raise RuntimeError("Error: ShapeKey not found\n")
    mesh, i = self.data._id, place(key)
    kept = [points(mesh, k) for k in range(len(v["blocks"])) if k != i]
    del v["blocks"][i]
    for b in v["blocks"]:
        b["relative"] = 0 if b["relative"] == i else b["relative"] - (b["relative"] > i)
    for k, p in enumerate(kept):
        if k >= i:
            set_points(mesh, k, p)
    call("keys.drop_points", mesh, len(kept))
    store(mesh, v if v["blocks"] else None)
    active = state(self)["active"]
    if active > 0:
        set_active_index(self, active - 1)


@function("Object.shape_key_clear")
def shape_key_clear(self):
    if self.type == "MESH":
        call("keys.drop_points", self.data._id, 0)
        store(self.data._id, None)
        store(self._id, None)
