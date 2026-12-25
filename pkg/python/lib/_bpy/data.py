# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/makesrna/intern/rna_main.cc, rna_main_api.cc and rna_ID.cc.
"""`bpy.data`, and what every data-block has."""
from functools import partial
import os

from _blood import call

from . import schema
from .native import fixed, takes
from .rna import (BLOCKS, PLURALS, CollectionSource, block_of, bpy_struct, class_of, from_path, function, functions, getter, kind_index, make, prepared,
                  setter, sources, struct)

EVALUATED = 1 << 52
EVALUATED_DATA = 1 << 53
#: Data-blocks that `Object.to_mesh` made. They are not in `bpy.data`.
temporary = {}
#: Data-blocks of a `temp_data()`: whose they are.
borrowed = {}

class Blocks(CollectionSource):
    """The data-blocks of one kind."""

    def __init__(self, kind):
        self.kind = kind

    def _shown(self, b, obj):
        """Whether `bpy.data`, or the data of a `temp_data()`, has it."""
        return b._id not in temporary and borrowed.get(b._id) == (None if obj is None else obj._data.get("rna:temp"))

    def _all(self, obj=None):
        all = call("doc.all", self.kind)
        return all if not temporary and not borrowed and (obj is None or not obj._data) else [b for b in all if self._shown(b, obj)]

    def count(self, obj):
        return len(self._all(obj))

    # Blender lists them by name, without regard to case.
    def _sorted(self):
        return sorted(zip(call("doc.names", self.kind), call("doc.all", self.kind)), key=lambda x: natural(x[0]))

    def _list(self, obj=None):
        return [b for _, b in self._sorted() if self._shown(b, obj)]

    def item(self, obj, i):
        return self._list(obj)[i]

    def names(self, obj):
        return [n for n, b in self._sorted() if self._shown(b, obj)]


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
        from .kept import KINDS
        return [b for plural in [p for _, p, _ in BLOCKS] + list(KINDS) for b in sources["BlendData." + plural]._list()]


class Trees(Blocks):
    """The node groups: not the trees that belong to a material, a world or a light."""

    def __init__(self):
        Blocks.__init__(self, "NODE_TREE")

    def _all(self, obj=None):
        inside = embedded()
        return [b for b in Blocks._all(self, obj) if b._id not in inside]

    def _list(self, obj=None):
        inside = embedded()
        return [b for b in Blocks._list(self, obj) if b._id not in inside]

    def names(self, obj):
        return [b.name for b in self._list(obj)]


def embedded():
    """Trees that belong to another data-block: the number of the tree, and its owner."""
    return {t._id: b for k in ("MATERIAL", "WORLD", "LIGHT") for b in call("doc.all", k) for t in (call("doc.get", b._id, "node_tree"),) if t is not None}


for _p in struct("BlendData").load().values():
    if _p.type == "COLLECTION":
        if _p.identifier in PLURALS:
            sources["BlendData." + _p.identifier] = Blocks(PLURALS[_p.identifier][1])
            if _p.identifier == "node_groups":
                sources["BlendData.node_groups"] = Trees()
        elif _p.identifier == "all_ids":
            sources["BlendData.all_ids"] = AllBlocks()
        else:
            sources["BlendData." + _p.identifier] = Nothing()


#: The functions that Blender adds to the class itself, and not to its description.
program_methods = {}


def program_method(required="*", optional=""):
    def add(f):
        def method(self, *args, **kw):
            return takes(f.__name__, required, optional)(partial(f, self))(*args, **kw)
        method.__name__, method.__doc__ = f.__name__, f.__doc__
        program_methods[f.__name__] = method
        return f
    return add


def _prepare(cls):
    for name, f in program_methods.items():
        type.__setattr__(cls, name, f)


prepared["BlendData"] = _prepare


@getter("BlendData.filepath")
def filepath(self):
    return call("doc.filepath")


@getter("BlendData.is_saved")
def is_saved(self):
    return call("doc.filepath") != ""


class _File:
    """What is known about the open file. Without a window Blender calls it changed from the first step that a script
    adds to the undo history until there is a new file, whatever happens in between."""
    stepped = False
    #: The version that Blender's own start file was saved with.
    START = (5, 1, 16)
    version = START


def file_changed(name, given):
    """Another file is open."""
    if name == "wm.read_homefile":
        _File.stepped = False
    _File.version = _File.START if name == "wm.read_homefile" else version_of(given.get("filepath") or call("doc.filepath"))


def version_of(path):
    """The version in the header and the GLOB block of a .blend file."""
    from .app import module
    import struct as packing
    try:
        with open(path, "rb") as f:
            raw = f.read(1 << 20)
        if raw[:4] == b"\x28\xb5\x2f\xfd":
            import zstandard
            raw = zstandard.ZstdDecompressor().decompressobj().decompress(raw)
        if raw[:7] != b"BLENDER":
            raise ValueError
        new = raw[7:9].isdigit()
        number = int(raw[13:17] if new else raw[9:12])
        at, head = (17, 32) if new else (12, 24 if raw[7:8] == b"-" else 20)
        while raw[at:at + 4] != b"GLOB":
            at += head + (packing.unpack_from("<q", raw, at + 16)[0] if new else packing.unpack_from("<i", raw, at + 4)[0])
        return number // 100, number % 100, int(raw[at + head:at + head + 4])
    except Exception:
        return module.version_file


@getter("BlendData.is_dirty")
def is_dirty(self):
    import bpy
    return _File.stepped if bpy.app.background else call("doc.dirty")


@getter("BlendData.version")
def version(self):
    return _File.version


@function("BlendData.pack_linked_ids_hierarchy")
def pack_linked_ids_hierarchy(self, root_id):
    if root_id.library is None:
        raise RuntimeError("Error: Only linked IDs can be packed\n")
    raise NotImplementedError("Packing linked data-blocks is not in this port of Blender yet")


_autopack = [False]


@getter("BlendData.use_autopack")
def use_autopack(self):
    return _autopack[0]


@setter("BlendData.use_autopack")
def set_autopack(self, value):
    _autopack[0] = value


@getter("BlendFileColorspace.working_space")
def working_space(self):
    return "Linear Rec.709"


def orphans_purge(self, *args, **kw):
    """Remove (delete) all IDs with no user."""
    names = ("do_local_ids", "do_linked_ids", "do_recursive")
    if len(args) + len(kw) > 3:
        raise TypeError("orphans_purge() takes at most 3 arguments (%d given)" % (len(args) + len(kw)))
    for k in kw:
        if k not in names:
            raise TypeError("orphans_purge() got an unexpected keyword argument '%s'" % k)
    return call("doc.purge") if dict(zip(names, args), **kw).get("do_local_ids", True) else 0


program_methods["orphans_purge"] = orphans_purge


def ids_of(name, subset):
    """The data-blocks of a sequence that a script gave."""
    try:
        subset = list(subset)
    except TypeError:
        raise TypeError(name) from None
    for b in subset:
        if not isinstance(b, bpy_struct) or not b.bl_rna.is_id:
            raise TypeError("Expected an ID type, not %s" % type(b).__name__)
    return subset


def kinds_of(what, v):
    """A set of kinds of data-blocks."""
    if v is None:
        return None
    if not isinstance(v, set):
        raise TypeError("expected set or None, not %s" % type(v).__name__)
    known = sorted(i.identifier for i in struct("KeyingSetPath").find("id_type").enum_items)
    for x in v:
        if x not in known:
            raise ValueError("%s: '%s' not found in (%s)" % (what, x, ", ".join("'%s'" % k for k in known)))
    return v


@program_method("ids")
def batch_remove(self, ids):
    """Remove (delete) several IDs at once."""
    for b in ids_of("batch_remove", ids):
        if b._data is not None:
            from .kept import remove, split
            remove(split(b._path)[0], b)
        elif call("doc.has", b._id):
            call("doc.remove", b)


@program_method("*", "subset key_types value_types")
def user_map(self, subset=None, key_types=None, value_types=None):
    """Returns a mapping of all ID data-blocks in current `bpy.data` to a set of all data-blocks using them."""
    key_types, value_types = kinds_of("key types", key_types), kinds_of("value types", value_types)
    out = {}
    for block in (self.all_ids if subset is None else ids_of("user_map", subset)):
        if subset is not None or not key_types or block.id_type in key_types:
            out[block] = {u for u in users_of(block) if not value_types or u.id_type in value_types}
    return out


def users_of(block):
    from .kept import users_of
    return (call("doc.users", block) if block._data is None else []) + users_of(block)[0]


#: The data-blocks that name a file.
WITH_FILES = {"IMAGE", "FONT", "SOUND", "VOLUME", "MOVIECLIP", "TEXT", "LIBRARY"}


class BlendDataPathMeta:
    """Metadata about a file path visited by :class:`bpy.types.BlendData.file_path_foreach`."""
    __slots__ = ()
    __module__ = "builtins"
    is_expanded = fixed(lambda self: False)
    is_cache = fixed(lambda self: False)
    is_readonly = fixed(lambda self: False)


def file_of(block, flags=("SKIP_PACKED",)):
    """The path of the file that a data-block uses."""
    if block.id_type not in WITH_FILES:
        return None
    path = getattr(block, "filepath", "")
    if not path or path == "<builtin>" or block.id_type == "IMAGE" and block.source in ("GENERATED", "VIEWER"):
        return None
    return None if "SKIP_PACKED" in flags and getattr(block, "packed_file", None) is not None else path


@program_method("*", "subset key_types include_libraries")
def file_path_map(self, subset=None, key_types=None, include_libraries=False):
    """Returns a mapping of all ID data-blocks in current ``bpy.data`` to a set of all file paths used by them."""
    key_types = kinds_of("key types", key_types)
    out = {}
    for block in (self.all_ids if subset is None else ids_of("subset", subset)):
        if subset is not None or not key_types or block.id_type in key_types:
            path = file_of(block)
            out[block] = {path} if path and (include_libraries or block.id_type != "LIBRARY") else set()
    return out


def file_path_foreach(self, *args, **kw):
    """Call ``visit_path_fn`` for the file paths used by all ID data-blocks in current ``bpy.data``."""
    def run(visit_path_fn, subset=None, visit_types=None, flags=("SKIP_PACKED", "SKIP_WEAK_REFERENCES")):
        if type(visit_path_fn) is not type(run):
            raise TypeError("file_path_foreach() argument 1 must be function, not %s" % type(visit_path_fn).__name__)
        visit_types = kinds_of("visit types", visit_types)
        for block in (self.all_ids if subset is None else ids_of("subset", subset)):
            if subset is None and visit_types and block.id_type not in visit_types:
                continue
            path = file_of(block, flags)
            if path is None:
                continue
            new = visit_path_fn(block, path, BlendDataPathMeta())
            if new is None:
                continue
            if not isinstance(new, str):
                raise TypeError("visit_path_fn should return a string or None, not %s for %s \"%s\"" % (type(new).__name__, block.name, path))
            block.filepath = new
    return takes("file_path_foreach", "visit_path_fn", "subset visit_types flags")(run)(*args, **kw)


program_methods["file_path_foreach"] = file_path_foreach


class bpy_rna_data_context:
    """What `bpy.data.temp_data()` answers: other data while it is entered."""
    __slots__ = ("_root",)
    __module__ = "builtins"

    def __enter__(self):
        self._root = make(class_of(struct("BlendData")), 0, "", {"rna:temp": object()})
        return self._root

    def __exit__(self, *args):
        mine = self._root._data["rna:temp"]
        for n in [n for n, whose in borrowed.items() if whose is mine]:
            del borrowed[n]
            if call("doc.has", n):
                call("doc.remove", block_of(n))


@program_method("*", "filepath")
def temp_data(self, filepath=None):
    """A context manager that temporarily creates blender file data."""
    return bpy_rna_data_context()


# New and gone

def new_block(kind, name, *more):
    if len(name.encode()) > 255:
        name = name.encode()[:255].decode("utf-8", "ignore")
    return call("doc.new", kind, name, *more)


def _borrows(f):
    """What a script makes in a `temp_data()` belongs there."""
    def new(self, *args):
        b = f(self, *args)
        mine = self._obj._data.get("rna:temp")
        if mine is not None and b._data is None:
            borrowed[b._id] = mine
        return b
    return new


def _remover(kind):
    def remove(self, block, do_unlink=True, do_id_user=True, do_ui_user=True):
        users = block.users
        if not do_unlink and users > 0:
            raise RuntimeError("Error: %s '%s' must have zero users to be removed, found %d (try with do_unlink=True parameter)\n"
                               % (type(block).__name__, block.name, users))
        call("doc.remove", block)
    return remove


#: The data-blocks that a script put a tag on.
tagged = set()


def _tagger(kind):
    def tag(self, value):
        (tagged.update if value else tagged.difference_update)(b._id for b in call("doc.all", kind))
    return tag


def _simple(kind):
    return lambda self, name, *rest: new_block(kind, name)


for _type, _plural, _kind in BLOCKS:
    _s = struct("BlendData").find(_plural).srna
    if _s is not None:
        function(_s.identifier + ".new")(_simple(_kind))
        function(_s.identifier + ".remove")(_remover(_kind))
        function(_s.identifier + ".tag")(_tagger(_kind))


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
    return call("doc.new_probe", name, type)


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


@getter("ID.is_library_indirect", "ID.is_missing", "ID.is_linked_packed")
def no(self):
    return False


@getter("ID.tag")
def tag(self):
    return self._id in tagged


@setter("ID.tag")
def set_tag(self, value):
    (tagged.add if value else tagged.discard)(self._id)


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
    if not call("act.has", self._id):
        return None
    return from_path(self._id, "animation_data", struct("AnimData"))


@function("ID.animation_data_create")
def animation_data_create(self):
    call("act.create", self._id)
    return self.animation_data


@function("ID.animation_data_clear")
def animation_data_clear(self):
    if call("act.has", self._id):
        call("act.clear", self._id)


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


for _name in list(functions):
    if _name.startswith("BlendData") and _name.endswith((".new", ".load")):
        functions[_name] = _borrows(functions[_name])

root = make(class_of(struct("BlendData")), 0, "", {})


def display(obj):
    return obj.name if isinstance(obj, bpy_struct) else str(obj)
