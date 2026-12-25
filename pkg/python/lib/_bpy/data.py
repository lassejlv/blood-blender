# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/makesrna/intern/rna_main.cc, rna_main_api.cc and rna_ID.cc.
"""`bpy.data`, and what every data-block has."""
import os

from _blood import call

from . import schema
from .rna import (BLOCKS, PLURALS, CollectionSource, block_of, bpy_struct, class_of, from_path, function, getter, kind_index, make,
                  sources, struct)

EVALUATED = 1 << 52
EVALUATED_DATA = 1 << 53
#: Data-blocks that `Object.to_mesh` made. They are not in `bpy.data`.
temporary = {}

root = make(class_of(struct("BlendData")), 0, "", {})


class Blocks(CollectionSource):
    """The data-blocks of one kind."""

    def __init__(self, kind):
        self.kind = kind

    def _all(self):
        all = call("doc.all", self.kind)
        return all if not temporary else [b for b in all if b._id not in temporary]

    def count(self, obj):
        return len(self._all())

    # Blender lists them by name, without regard to case.
    def _sorted(self):
        return sorted(zip(call("doc.names", self.kind), call("doc.all", self.kind)), key=lambda x: natural(x[0]))

    def _list(self):
        return [b for _, b in self._sorted() if b._id not in temporary]

    def item(self, obj, i):
        return self._list()[i]

    def names(self, obj):
        return [n for n, b in self._sorted() if b._id not in temporary]


def natural(name):
    """BLI_strcasecmp_natural: `Cube.9` before `Cube.10`."""
    out, digits = [], ""
    for c in name.lower():
        if c.isdigit():
            digits += c
            continue
        if digits:
            out.append((0, int(digits), digits))
            digits = ""
        out.append((1, ord(c), c))
    if digits:
        out.append((0, int(digits), digits))
    return out, name


class Nothing(CollectionSource):
    def __init__(self):
        CollectionSource.__init__(self, lambda obj: 0, lambda obj, i: None, lambda obj: [])


class AllBlocks(CollectionSource):
    def __init__(self):
        CollectionSource.__init__(self, lambda obj: len(self._list()), lambda obj, i: self._list()[i], lambda obj: [b.name for b in self._list()])

    def _list(self):
        return [b for _, plural, kind in BLOCKS for b in sources["BlendData." + plural]._list()]


class Trees(Blocks):
    """The node groups: not the trees that belong to a material, a world or a light."""

    def __init__(self):
        Blocks.__init__(self, "NODE_TREE")

    def _all(self):
        inside = embedded()
        return [b for b in Blocks._all(self) if b._id not in inside]

    def _list(self):
        inside = embedded()
        return [b for b in Blocks._list(self) if b._id not in inside]

    def names(self, obj):
        return [b.name for b in self._list()]


def embedded():
    """Trees that belong to another data-block: the number of the tree, and its owner."""
    return {t._id: b for k in ("MATERIAL", "WORLD", "LIGHT") for b in call("doc.all", k) for t in (call("doc.get", b._id, "node_tree"),) if t is not None}


def window_manager():
    from .context import window_manager
    return window_manager()


for _p in struct("BlendData").load().values():
    if _p.type == "COLLECTION":
        if _p.identifier in PLURALS:
            sources["BlendData." + _p.identifier] = Blocks(PLURALS[_p.identifier][1])
            if _p.identifier == "node_groups":
                sources["BlendData.node_groups"] = Trees()
        elif _p.identifier == "all_ids":
            sources["BlendData.all_ids"] = AllBlocks()
        elif _p.identifier == "window_managers":
            sources["BlendData.window_managers"] = CollectionSource(lambda obj: 1, lambda obj, i: window_manager(), lambda obj: ["WinMan"])
        else:
            sources["BlendData." + _p.identifier] = Nothing()


def program_method(f):
    """A function that Blender adds to the class itself, and not to its description."""
    type.__setattr__(class_of(struct("BlendData")), f.__name__, f)
    return f


@getter("BlendData.filepath")
def filepath(self):
    return call("doc.filepath")


@getter("BlendData.is_saved")
def is_saved(self):
    return call("doc.filepath") != ""


@getter("BlendData.is_dirty")
def is_dirty(self):
    return call("doc.dirty")


@getter("BlendData.version")
def version(self):
    from .app import module
    return module.version_file


@getter("BlendData.use_autopack")
def use_autopack(self):
    return False


@program_method
def orphans_purge(self, *, do_local_ids=True, do_linked_ids=True, do_recursive=False):
    """Remove (delete) all IDs with no user."""
    return call("doc.purge")


def ids_of(subset):
    """The data-blocks of an iterable that a script gave."""
    out = []
    for b in subset:
        if not isinstance(b, bpy_struct) or not b.bl_rna.is_id:
            raise TypeError("Expected an ID type in `subset` iterable, not %s" % type(b).__name__)
        out.append(b)
    return out


@program_method
def batch_remove(self, ids, /):
    """Remove (delete) several IDs at once."""
    out = []
    for b in ids:
        if not isinstance(b, bpy_struct) or not b.bl_rna.is_id:
            raise TypeError("Expected an ID type, not %s" % type(b).__name__)
        out.append(b)
    for b in out:
        if call("doc.has", b._id):
            call("doc.remove", b)


@program_method
def user_map(self, *, subset=None, key_types=None, value_types=None):
    """Returns a mapping of all ID data-blocks in current `bpy.data` to a set of all data-blocks using them."""
    out = {}
    for block in (self.all_ids if subset is None else ids_of(subset)):
        users = {u for u in call("doc.users", block) if not value_types or u.id_type in value_types}
        if not key_types or block.id_type in key_types:
            out[block] = users
    return out


# New and gone

def new_block(kind, name, *more):
    if len(name.encode()) > 255:
        name = name.encode()[:255].decode("utf-8", "ignore")
    return call("doc.new", kind, name, *more)


def _remover(kind):
    def remove(self, block, do_unlink=True, do_id_user=True, do_ui_user=True):
        users = block.users
        if not do_unlink and users > 0:
            raise RuntimeError("Error: %s '%s' must have zero users to be removed, found %d (try with do_unlink=True parameter)\n"
                               % (type(block).__name__, block.name, users))
        call("doc.remove", block)
    return remove


def _simple(kind):
    return lambda self, name, *rest: new_block(kind, name)


for _type, _plural, _kind in BLOCKS:
    _s = struct("BlendData").find(_plural).srna
    if _s is not None:
        function(_s.identifier + ".new")(_simple(_kind))
        function(_s.identifier + ".remove")(_remover(_kind))
        function(_s.identifier + ".tag")(lambda self, value: None)


@function("BlendDataObjects.new")
def new_object(self, name, object_data):
    kinds = ("Mesh", "Curve", "Light", "Camera", "MetaBall", "Armature", "Lattice", "Speaker", "LightProbe", "Volume", "PointCloud", "Curves", "GreasePencil")
    if object_data is not None and not any(a.identifier in kinds for a in object_data.bl_rna.ancestors()):
        raise TypeError("Error: ID type '%s' is not valid for an object" % object_data.name)
    return new_block("OBJECT", name, object_data)


@function("BlendDataLights.new")
def new_light(self, name, type):
    light = new_block("LIGHT", name)
    light.type = type
    return block_of(light._id)


@function("BlendDataCurves.new")
def new_curve(self, name, type):
    curve = new_block("CURVE", name)
    call("doc.set_raw", curve, "kind", type)
    curve = block_of(curve._id)
    if type != "FONT":
        curve.dimensions = "3D" if type == "SURFACE" else curve.dimensions
    return curve


@function("BlendDataProbes.new")
def new_probe(self, name, type):
    probe = new_block("LIGHT_PROBE", name)
    call("doc.set_raw", probe, "type", type)
    return block_of(probe._id)


@function("BlendDataMaterials.new")
def new_material(self, name):
    from .nodes import default_tree
    m = new_block("MATERIAL", name)
    call("doc.set_raw", m, "node_tree", default_tree("MATERIAL"))
    return m


@function("BlendDataWorlds.new")
def new_world(self, name):
    from .nodes import default_tree
    w = new_block("WORLD", name)
    call("doc.set_raw", w, "node_tree", default_tree("WORLD"))
    return w


@function("BlendDataNodeTrees.new")
def new_tree(self, name, type):
    kinds = {v: k for k, v in schema.REFINE["NodeTree"].items()}
    if type not in kinds:
        raise TypeError("bpy_prop_collection.new(): error with argument 2, \"type\" - enum \"%s\" not found in (%s)" % (type, ", ".join("'%s'" % k for k in kinds)))
    tree = new_block("NODE_TREE", name)
    call("doc.tree_kind", tree, kinds[type])
    return block_of(tree._id)


@function("BlendDataImages.new")
def new_image(self, name, width, height, alpha=False, float_buffer=False, stereo3d=False, is_data=False, tiled=False):
    from .images import create
    return create(name, width, height, alpha, float_buffer, is_data, tiled)


@function("BlendDataImages.load")
def load_image(self, filepath, check_existing=False):
    from .images import load
    return load(self, filepath, check_existing)


@function("BlendDataFonts.load")
def load_font(self, filepath, check_existing=False):
    font = new_block("FONT", os.path.splitext(os.path.basename(filepath))[0])
    font.filepath = filepath
    return font


@function("BlendDataSounds.load")
def load_sound(self, filepath, check_existing=False):
    if check_existing:
        for s in self:
            if s.filepath == filepath:
                return s
    if not os.path.isfile(filepath):
        raise RuntimeError("Error: Cannot read '%s': No such file or directory\n" % filepath)
    sound = new_block("SOUND", os.path.basename(filepath))
    sound.filepath = filepath
    return sound


@function("BlendDataMeshes.new_from_object")
def mesh_from_object(self, object, preserve_all_data_layers=False, depsgraph=None):
    from .objects import mesh_of
    return mesh_of(object, object.data.name if object.data else object.name)


# Every data-block

def original_id(n):
    return n & ~(EVALUATED | EVALUATED_DATA)


@getter("ID.id_type")
def id_type(self):
    names = {"META_BALL": "META", "NODE_TREE": "NODETREE", "LIGHT_PROBE": "LIGHT_PROBE", "POINT_CLOUD": "POINTCLOUD", "GREASE_PENCIL": "GREASEPENCIL_V3"}
    kind = BLOCKS[kind_index(self._id)][2]
    if self._id & EVALUATED_DATA:
        kind = "MESH"
    known = [i.identifier for i in struct("ID").find("id_type").enum_items]
    for n in (kind, names.get(kind, ""), kind.replace("_", "")):
        if n in known:
            return n
    return kind


@getter("ID.name_full")
def name_full(self):
    lib = self.library
    return self.name + (" [%s]" % lib.name if lib else "")


@getter("ID.session_uid")
def session_uid(self):
    return self._id & 0xffffffff


@getter("ID.is_evaluated")
def is_evaluated(self):
    return bool(self._id & (EVALUATED | EVALUATED_DATA))


@getter("ID.original")
def original(self):
    n = original_id(self._id)
    if self._id & EVALUATED_DATA:
        return call("doc.get", n, "data")
    return block_of(n)


@getter("ID.is_runtime_data")
def is_runtime_data(self):
    return self._id in temporary


@getter("ID.is_embedded_data")
def is_embedded_data(self):
    return self.bl_rna.find("nodes") is not None and self._id in embedded()


@getter("ID.is_library_indirect", "ID.is_missing", "ID.is_linked_packed", "ID.tag")
def no(self):
    return False


@getter("ID.is_editable")
def is_editable(self):
    return self.library is None


@getter("ID.use_extra_user")
def use_extra_user(self):
    return False


@getter("ID.asset_data", "ID.library_weak_reference", "ID.preview", "ID.override_library")
def none(self):
    return None


@getter("ID.animation_data", "Object.animation_data", "Scene.animation_data", "Mesh.animation_data", "Curve.animation_data", "Light.animation_data",
        "Camera.animation_data", "Material.animation_data", "World.animation_data", "NodeTree.animation_data", "Armature.animation_data",
        "Lattice.animation_data", "MetaBall.animation_data", "Speaker.animation_data", "Volume.animation_data", "PointCloud.animation_data",
        "Curves.animation_data", "GreasePencil.animation_data", "Collection.animation_data", "Action.animation_data", "Image.animation_data",
        "LightProbe.animation_data")
def animation_data(self):
    if not call("doc.get", self._id, "animation_data").get("allocated"):
        return None
    return from_path(self._id, "animation_data", struct("AnimData"))


@function("ID.animation_data_create")
def animation_data_create(self):
    call("doc.set_raw", self._id, "animation_data.allocated", True)
    return self.animation_data


@function("ID.animation_data_clear")
def animation_data_clear(self):
    if call("doc.get", self._id, "animation_data").get("allocated"):
        call("doc.set_raw", self._id, "animation_data.allocated", False)


@function("ID.copy")
def copy(self):
    new = block_of(call("doc.copy", original_id(self._id))._id)
    if self.id_type == "IMAGE":
        from .images import copied
        copied(self, new)
    return new


@function("ID.evaluated_get")
def evaluated_get(self, depsgraph):
    from .rna import make
    n = self._id | EVALUATED if self.bl_rna.identifier == "Object" else self._id
    return make(type(self), n, "")


@function("ID.user_clear")
def user_clear(self):
    pass


@function("ID.user_remap")
def user_remap(self, new_id):
    if new_id is not None and type(new_id).bl_rna.identifier != type(self).bl_rna.identifier:
        raise RuntimeError("Error: '%s' is not of the same type as '%s'\n" % (new_id.name, self.name))
    call("doc.remap", self, new_id)


@getter("ID.users")
def users(self):
    return (1 if self.id_type == "SCENE" else call("doc.user_count", self)) + bool(self.use_fake_user)


@function("ID.user_of_id")
def user_of_id(self, id):
    return sum(u == self for u in call("doc.users", id))


@function("ID.rename")
def rename(self, name, mode="NEVER"):
    old = self.name
    other = None
    for b in getattr(root, BLOCKS[kind_index(self._id)][1]):
        if b.name == name and b != self:
            other = b
    if other is not None and (mode == "ALWAYS" or mode == "SAME_ROOT" and other.name.partition(".")[0] == old.partition(".")[0]):
        other.name = name + ".rename"
        self.name = name
        other.name = name
        return "RENAMED_COLLISION_FORCED"
    if old == name:
        return "UNCHANGED"
    self.name = name
    return "RENAMED_NO_COLLISION" if other is None else "RENAMED_COLLISION_ADJUSTED"


@function("ID.update_tag")
def update_tag(self, refresh=set()):
    pass


@function("ID.make_local")
def make_local(self, *args):
    return self


@function("ID.asset_mark", "ID.asset_clear", "ID.asset_generate_preview")
def nothing(self):
    pass


@function("ID.preview_ensure")
def preview_ensure(self):
    from .rna import class_of
    return make(class_of(struct("ImagePreview")), 0, "", {})


def display(obj):
    return obj.name if isinstance(obj, bpy_struct) else str(obj)
