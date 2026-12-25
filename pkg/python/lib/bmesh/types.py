# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/bmesh/bmesh_py_types.cc, bmesh_py_types_customdata.cc, bmesh_py_types_meshdata.cc
# and bmesh_py_types_select.cc.
"""The classes of `bmesh`. The mesh itself is in the program: an element here is its number there."""
from weakref import WeakValueDictionary

from _blood import call
from mathutils import Matrix
from mathutils import _vector
from mathutils._base import parse

FLT_MAX = 3.4028234663852886e+38


def refs(data):
    return memoryview(data).cast("Q").tolist()


def floats(data):
    return memoryview(data).cast("f").tolist()


class Wrapped:
    """Connects a vector to the place it was read from."""
    __slots__ = ("get", "set")

    def __init__(self, get, set):
        self.get = get
        self.set = set

    def read(self, v):
        try:
            v._v = self.get()
        except ReferenceError:
            return False
        return True

    def write(self, v):
        self.set(v._v)
        return True


def connected(get, set):
    v = _vector.make(get())
    v._cb = Wrapped(get, set)
    return v


def boolean(v, what):
    try:
        n = v.__index__()
    except AttributeError:
        raise TypeError("'%s' object cannot be interpreted as an integer" % type(v).__name__) from None
    if n not in (0, 1):
        raise TypeError("Python number not a bool (0/1)")
    return bool(n)


def flag01(v):
    """PyC_ParseBool"""
    if not hasattr(v, "__index__") or v.__index__() not in (0, 1):
        raise ValueError("expected a bool or int (0/1), got %s" % type(v).__name__)
    return bool(v.__index__())


def sticky(v):
    """PyC_ParseStringEnum"""
    known = ("SHARED_LOCATION", "DISABLED", "SHARED_VERTEX")
    if not isinstance(v, str):
        raise ValueError("expected a string, got %s" % type(v).__name__)
    if v not in known:
        raise ValueError("expected a string in %s, got '%s'" % (known, v))
    return v


class _Held:
    """Something of a mesh: it is gone when the mesh or the element is."""
    __slots__ = ("_bm", "_n", "__weakref__")

    def __new__(cls, *args):
        raise TypeError("cannot create '%s' instances" % cls.__name__)

    def __eq__(self, other):
        return self is other or type(self) is type(other) and self._bm is other._bm and self._n == other._n

    def __hash__(self):
        return hash((id(self._bm), self._n))


def flag(name, doc=""):
    def get(self):
        return call("bm.get", self._bm._id, self._kind, self._n, name)

    def put(self, value):
        call("bm.set", self._bm._id, self._kind, self._n, name, boolean(value, ""))
    return property(get, put, None, doc)


def fact(name, doc=""):
    return property(lambda self: call("bm.get", self._bm._id, self._kind, self._n, name), None, None, doc)


def vector(name):
    def get(self):
        bm, kind, n = self._bm, self._kind, self._n
        return connected(lambda: floats(call("bm.get", bm._id, kind, n, name)), lambda v: call("bm.set", bm._id, kind, n, name, v))

    def put(self, value):
        call("bm.set", self._bm._id, self._kind, self._n, name, parse(value, 3, 3, "%s.%s" % (type(self).__name__, name)))
    return property(get, put)


def group(name, kind):
    return property(lambda self: BMElemSeq._make(self._bm, kind, lambda: refs(call("bm.links", self._bm._id, self._kind, self._n, name)), self))


def one(name, kind):
    return property(lambda self: self._bm._element(kind, refs(call("bm.links", self._bm._id, self._kind, self._n, name))[0]))


class _Element(_Held):
    __slots__ = ()
    _kind = ""

    @property
    def index(self):
        """Index of this element."""
        return call("bm.get", self._bm._id, self._kind, self._n, "index")

    @index.setter
    def index(self, value):
        if not hasattr(value, "__index__"):
            raise TypeError("'%s' object cannot be interpreted as an integer" % type(value).__name__)
        call("bm.set", self._bm._id, self._kind, self._n, "index", value.__index__())

    tag = flag("tag")

    @property
    def is_valid(self):
        """True when this element is valid (hasn't been removed)."""
        return self._bm.is_valid and call("bm.alive", self._bm._id, self._kind, self._n)

    def __repr__(self):
        if not self.is_valid:
            return "<%s dead at 0x%x>" % (type(self).__name__, id(self))
        more = {"v": lambda: "", "e": lambda: ", verts=(%s)" % ", ".join("0x%x/%d" % (id(v), v.index) for v in self.verts),
                "f": lambda: ", totverts=%d" % len(self.verts), "l": lambda: ", vert=0x%x/%d, edge=0x%x/%d, face=0x%x/%d" % (
                    id(self.vert), self.vert.index, id(self.edge), self.edge.index, id(self.face), self.face.index)}[self._kind]()
        return "<%s(0x%x), index=%d%s>" % (type(self).__name__, id(self), self.index, more)

    def _layer(self, key):
        if not isinstance(key, BMLayerItem):
            raise AttributeError("BMElem[key]: invalid key, must be a BMLayerItem")
        if key._access._kind != self._kind:
            raise ValueError("Layer/Element type mismatch, expected (%s) got layer type (%s)" % (type(self).__name__, ELEMENTS[key._access._kind].__name__))
        if key._bm is not self._bm:
            raise ValueError("BMElem[layer]: layer is from another mesh")
        return key

    def __getitem__(self, key):
        return self._layer(key)._read(self)

    def __setitem__(self, key, value):
        self._layer(key)._write(self, value)

    def __delitem__(self, key):
        key = self._layer(key)
        key._write(self, key._access._start())

    def copy_from(self, other):
        """Copy values from another element of matching type."""
        if type(other) is not type(self):
            raise TypeError("expected element of type '%s' not '%s'" % (type(self).__name__, type(other).__name__))
        if other is not self and other._bm is self._bm:
            call("bm.do", self._bm._id, "copy_from", self._kind, self._n, other._n)


def same_mesh(bm, items, prefix):
    for x in items:
        if x._bm is not bm:
            raise ValueError("%s: BMesh data of type %s is from another mesh" % (prefix, type(x).__name__))


class _Selectable(_Element):
    __slots__ = ()
    select = flag("select")
    hide = flag("hide")

    def select_set(self, select):
        """Set the selection."""
        self.select = select

    def hide_set(self, hide):
        """Set the hide state."""
        call("bm.do", self._bm._id, "hide_set", self._kind, self._n, boolean(hide, ""))

    def normal_update(self):
        """Update the normal."""
        call("bm.do", self._bm._id, "normal_update", self._kind, self._n)


def calc(self, name, *more):
    return call("bm.calc", self._bm._id, name, self._kind, self._n, *more)


def calc_vector(self, name, *more):
    return _vector.make(floats(calc(self, name, *more)))


def angle(self, name, fallback, given, text):
    a = calc(self, name)
    if a > -9.0 if name != "edge_angle" else a >= 0.0:
        return a
    if given:
        return fallback
    raise ValueError(text)


MISSING = object()


class BMVert(_Selectable):
    """The BMesh vertex type"""
    __slots__ = ()
    _kind = "v"
    co, normal = vector("co"), vector("normal")
    link_edges, link_faces, link_loops = group("link_edges", "e"), group("link_faces", "f"), group("link_loops", "l")
    is_manifold, is_wire, is_boundary = fact("is_manifold"), fact("is_wire"), fact("is_boundary")

    def copy_from_face_interp(self, face):
        """Interpolate the customdata from a face onto this vert."""
        expect(face, BMFace, "copy_from_face_interp")
        same_mesh(self._bm, (face,), "BMVert.copy_from_face_interp(face)")
        call("bm.do", self._bm._id, "vert_face_interp", self._n, face._n)

    def copy_from_vert_interp(self, vert_pair, fac):
        """Interpolate the customdata from a vert between 2 other verts."""
        pair = elements(self._bm, vert_pair, BMVert, 2, 2, "BMVert.copy_from_vert_interp(...)")
        call("bm.do", self._bm._id, "vert_vert_interp", self._n, pair, min(max(float(fac), 0.0), 1.0))

    def calc_edge_angle(self, fallback=MISSING):
        """Return the angle between this vert's two connected edges."""
        return angle(self, "edge_angle", fallback, fallback is not MISSING, "BMVert.calc_edge_angle(): vert must connect to exactly 2 edges")

    def calc_shell_factor(self):
        """Return a multiplier calculated based on the sharpness of the vertex."""
        return calc(self, "shell_factor")


class BMEdge(_Selectable):
    """The BMesh edge connecting 2 verts"""
    __slots__ = ()
    _kind = "e"
    seam, smooth = flag("seam"), flag("smooth")
    verts, link_faces, link_loops = group("verts", "v"), group("link_faces", "f"), group("link_loops", "l")
    is_manifold, is_contiguous, is_convex, is_wire, is_boundary = fact("is_manifold"), fact("is_contiguous"), fact("is_convex"), fact("is_wire"), fact("is_boundary")

    def other_vert(self, vert):
        """Return the other vertex on this edge or None if the vertex is not used by this edge."""
        expect(vert, BMVert, "BMEdge.other_vert(...)")
        same_mesh(self._bm, (vert,), "BMEdge.other_vert(vert)")
        a, b = self.verts
        return b if vert == a else a if vert == b else None

    def calc_length(self):
        """The length between both verts."""
        return calc(self, "length")

    def calc_face_angle(self, fallback=MISSING):
        """The angle between two connected faces in radians."""
        return angle(self, "face_angle", fallback, fallback is not MISSING, "BMEdge.calc_face_angle(): edge doesn't use 2 faces")

    def calc_face_angle_signed(self, fallback=MISSING):
        """The signed angle between two connected faces in radians."""
        return angle(self, "face_angle_signed", fallback, fallback is not MISSING, "BMEdge.calc_face_angle_signed(): edge doesn't use 2 faces")

    def calc_tangent(self, loop):
        """Return the tangent at this edge relative to a face (pointing inward into the face)."""
        if type(loop) is not BMLoop:
            raise TypeError("BMEdge.calc_tangent() argument 1 must be BMLoop, not %s" % type(loop).__name__)
        return calc_vector(self, "tangent", loop._n)


class BMFace(_Selectable):
    """The BMesh face with 3 or more sides"""
    __slots__ = ()
    _kind = "f"
    smooth, uv_select = flag("smooth"), flag("uv_select")
    normal = vector("normal")
    verts, edges, loops = group("verts", "v"), group("edges", "e"), group("loops", "l")

    @property
    def material_index(self):
        """The face's material index."""
        return call("bm.get", self._bm._id, "f", self._n, "material_index")

    @material_index.setter
    def material_index(self, value):
        if not hasattr(value, "__index__"):
            raise TypeError("'%s' object cannot be interpreted as an integer" % type(value).__name__)
        if not 0 <= value <= 32766:
            raise ValueError("material index outside of usable range (0 - 32766)")
        call("bm.set", self._bm._id, "f", self._n, "material_index", value.__index__())

    def uv_select_set(self, select):
        call("bm.do", self._bm._id, "uv_face", self._n, boolean(select, ""))

    def copy_from_face_interp(self, face, vert=True):
        """Interpolate the customdata from another face onto this one."""
        expect(face, BMFace, "BMFace.copy_from_face_interp(face)")
        same_mesh(self._bm, (face,), "BMFace.copy_from_face_interp(face)")
        call("bm.do", self._bm._id, "face_face_interp", self._n, face._n, bool(vert))

    def copy(self, *, verts=True, edges=True):
        """Make a copy of this face."""
        return self._bm._element("f", refs(call("bm.make", self._bm._id, "copy_face", self._n, bool(verts), bool(edges)))[0])

    def calc_area(self):
        return calc(self, "area")

    def calc_perimeter(self):
        return calc(self, "perimeter")

    def calc_tangent_edge(self):
        return calc_vector(self, "tangent_edge")

    def calc_tangent_edge_pair(self):
        return calc_vector(self, "tangent_edge_pair")

    def calc_tangent_edge_diagonal(self):
        return calc_vector(self, "tangent_edge_diagonal")

    def calc_tangent_vert_diagonal(self):
        return calc_vector(self, "tangent_vert_diagonal")

    def calc_center_median(self):
        return calc_vector(self, "center_median")

    def calc_center_median_weighted(self):
        return calc_vector(self, "center_median_weighted")

    def calc_center_bounds(self):
        return calc_vector(self, "center_bounds")

    def normal_flip(self):
        """Reverses winding of a face, which flips its normal."""
        call("bm.do", self._bm._id, "normal_flip", self._n)


class BMLoop(_Element):
    """This is normally accessed from BMFace.loops where each face loop represents a corner of the face."""
    __slots__ = ()
    _kind = "l"
    uv_select_vert, uv_select_edge = flag("uv_select_vert"), flag("uv_select_edge")
    vert, edge, face = one("vert", "v"), one("edge", "e"), one("face", "f")
    link_loop_next, link_loop_prev = one("link_loop_next", "l"), one("link_loop_prev", "l")
    link_loop_radial_next, link_loop_radial_prev = one("link_loop_radial_next", "l"), one("link_loop_radial_prev", "l")
    link_loops = group("link_loops", "l")
    is_convex = fact("is_convex")

    def uv_select_vert_set(self, select):
        call("bm.do", self._bm._id, "uv_vert", self._n, boolean(select, ""))

    def uv_select_edge_set(self, select):
        call("bm.do", self._bm._id, "uv_edge", self._n, boolean(select, ""))

    def copy_from_face_interp(self, face, vert=True, multires=True):
        """Interpolate the customdata from a face onto this loop (the loops vert should overlap the face)."""
        expect(face, BMFace, "BMLoop.copy_from_face_interp(face)")
        same_mesh(self._bm, (face,), "BMLoop.copy_from_face_interp(face)")
        call("bm.do", self._bm._id, "loop_face_interp", self._n, face._n, bool(vert))

    def calc_angle(self):
        """Return the angle at this loop's corner of the face."""
        return calc(self, "angle")

    def calc_normal(self):
        """Return normal at this loop's corner of the face."""
        return calc_vector(self, "normal")

    def calc_tangent(self):
        """Return the tangent at this loop's corner of the face (pointing inward into the face)."""
        return calc_vector(self, "tangent")


def expect(x, cls, prefix):
    if type(x) is not cls:
        raise TypeError("%s: %s expected, not '%s'" % (prefix, cls.__name__, type(x).__name__))
    if not x.is_valid:
        raise ReferenceError("BMesh data of type %s has been removed" % cls.__name__)


def elements(bm, items, cls, least, most, prefix, unique=True):
    """The numbers of the elements in a sequence, after the checks of BPy_BMElem_PySeq_As_Array."""
    try:
        items = list(items)
    except TypeError:
        raise TypeError(prefix) from None
    if not least <= len(items) <= most:
        raise TypeError("%s: sequence incorrect size, expected [%d - %d], given %d" % (prefix, least, most if most < 2 ** 62 else -1, len(items)))
    for i, x in enumerate(items):
        if type(x) is not cls:
            raise TypeError("%s: expected (%s), not '%s'" % (prefix, cls.__name__, type(x).__name__))
        if not x.is_valid:
            raise TypeError("%s: %d %s has been removed" % (prefix, i, cls.__name__))
        if x._bm is not bm:
            raise ValueError("%s: %d (%s) is from another mesh" % (prefix, i, cls.__name__))
    out = [x._n for x in items]
    if unique and len(set(out)) != len(out):
        raise ValueError("%s: found the same (%s) used multiple times" % (prefix, cls.__name__))
    return out


ELEMENTS = {"v": BMVert, "e": BMEdge, "f": BMFace, "l": BMLoop}


class BMIter:
    """Internal BMesh type for looping over verts/faces/edges, used for iterating over BMElemSeq types."""
    __slots__ = ("_items", "_bm", "_kind")

    def __iter__(self):
        return self

    def __next__(self):
        for n in self._items:
            if call("bm.alive", self._bm._id, self._kind, n):
                return self._bm._element(self._kind, n)
        raise StopIteration


class BMElemSeq:
    """General sequence type used for accessing any sequence of BMVert, BMEdge, BMFace, BMLoop."""
    __slots__ = ("_bm", "_kind", "_refs", "_of")

    @classmethod
    def _make(cls, bm, kind, get, of=None):
        self = object.__new__(cls)
        self._bm, self._kind, self._refs, self._of = bm, kind, get, of
        return self

    def __new__(cls, *args):
        raise TypeError("cannot create '%s' instances" % cls.__name__)

    def _all(self):
        return self._refs()

    def __len__(self):
        return len(self._all())

    def __bool__(self):
        return len(self) > 0

    def __getitem__(self, key):
        if isinstance(key, slice):
            if key.step not in (None, 1):
                raise TypeError("BMElemSeq[slice]: slice steps not supported")
            return [self._bm._element(self._kind, n) for n in self._all()[key]]
        if not hasattr(key, "__index__"):
            raise AttributeError("BMElemSeq[key]: invalid key, key must be an int")
        self._look_up()
        all, i = self._all(), key.__index__()
        at = i + len(all) if i < 0 else i
        if not 0 <= at < len(all):
            raise IndexError("BMElemSeq[index]: index %d out of range" % at)
        return self._bm._element(self._kind, all[at])

    def _look_up(self):
        pass

    def __iter__(self):
        it = object.__new__(BMIter)
        it._items, it._bm, it._kind = iter(self._all()), self._bm, self._kind
        return it

    def __contains__(self, x):
        return type(x) is ELEMENTS[self._kind] and x._bm is self._bm and x._n in self._all()

    def index_update(self):
        """Initialize the index values of this sequence."""
        if self._of is None:
            call("bm.index_update", self._bm._id, self._kind)
            return
        for i, x in enumerate(self):
            x.index = i

    def __repr__(self):
        if not self._bm.is_valid:
            return "<%s dead at 0x%x>" % (type(self).__name__, id(self))
        return "<%s object at 0x%x>" % (type(self).__name__, id(self))


def qsort(keys, reverse):
    """`BLI_qsort_r`: the order of the keys. Those that are equal come as Blender leaves them."""
    a = list(range(len(keys)))

    def cmp(x, y):
        p, q = keys[a[x]], keys[a[y]]
        r = (p > q) - (p < q)
        return -r if reverse else r

    def swap(x, y):
        a[x], a[y] = a[y], a[x]

    def med3(x, y, z):
        if cmp(x, y) < 0:
            return y if cmp(y, z) < 0 else z if cmp(x, z) < 0 else x
        return y if cmp(y, z) > 0 else x if cmp(x, z) < 0 else z

    def insertion(at, n):
        for m in range(at + 1, at + n):
            k = m
            while k > at and cmp(k - 1, k) > 0:
                swap(k, k - 1)
                k -= 1

    def run(at, n):
        while True:
            if n < 7:
                insertion(at, n)
                return
            m = at + n // 2
            if n > 7:
                first, last = at, at + n - 1
                if n > 40:
                    d = n // 8
                    first, m, last = med3(first, first + d, first + 2 * d), med3(m - d, m, m + d), med3(last - 2 * d, last - d, last)
                m = med3(first, m, last)
            swap(at, m)
            pa = pb = at + 1
            pc = pd = at + n - 1
            swapped = False
            while True:
                while pb <= pc:
                    r = cmp(pb, at)
                    if r > 0:
                        break
                    if r == 0:
                        swapped = True
                        swap(pa, pb)
                        pa += 1
                    pb += 1
                while pb <= pc:
                    r = cmp(pc, at)
                    if r < 0:
                        break
                    if r == 0:
                        swapped = True
                        swap(pc, pd)
                        pd -= 1
                    pc -= 1
                if pb > pc:
                    break
                swap(pb, pc)
                swapped = True
                pb += 1
                pc -= 1
            if not swapped:
                insertion(at, n)
                return
            end = at + n
            r = min(pa - at, pb - pa)
            for k in range(r):
                swap(at + k, pb - r + k)
            r = min(pd - pc, end - pd - 1)
            for k in range(r):
                swap(pb + k, end - r + k)
            r = pb - pa
            if r > 1:
                run(at, r)
            r = pd - pc
            if r <= 1:
                return
            at, n = end - r, r

    run(0, len(a))
    return a


class _Whole(BMElemSeq):
    """All vertices, edges or faces of a mesh."""
    __slots__ = ()

    def __len__(self):
        return call("bm.len", self._bm._id, self._kind)

    def _look_up(self):
        if self._kind not in self._bm._tables:
            raise IndexError("BMElemSeq[index]: outdated internal index table, run ensure_lookup_table() first")

    def _all(self):
        t = self._bm._tables.get(self._kind)
        if t is None:
            t = refs(call("bm.refs", self._bm._id, self._kind))
        return t

    def ensure_lookup_table(self):
        """Ensure internal data needed for int subscription is initialized with verts/edges/faces."""
        if self._kind not in self._bm._tables:
            self._bm._tables[self._kind] = refs(call("bm.refs", self._bm._id, self._kind))

    @property
    def layers(self):
        """Custom-data layers (read-only)."""
        return ACCESS[self._kind]._make(self._bm)

    def _new(self, what, *args):
        n = refs(call("bm.make", self._bm._id, what, *args))[0]
        self._bm._stale()
        return self._bm._element(self._kind, n)

    def sort(self, *, key=None, reverse=False):
        """Sort the elements of this sequence, using an optional custom sort key."""
        items = list(self)
        if key is None:
            values = [x.index for x in items]
        else:
            if not callable(key):
                raise TypeError("the 'key' argument is not a callable object")
            values = [key(x) for x in items]
            for v in values:
                if not isinstance(v, (int, float)):
                    raise ValueError("the value returned by the 'key' function is not a number")
        order = qsort(values, bool(reverse))
        new = refs(call("bm.sort", self._bm._id, self._kind, [items[i]._n for i in order]))
        kept = self._bm._elements
        for x in items:
            kept.pop((self._kind, x._n), None)
        # What a script holds stays at its place, where another element is now. Blender does the same.
        for x, n in zip(items, new):
            x._n = n
            kept[self._kind, n] = x
        self._bm._stale()

    def _remove(self, x, name):
        expect(x, ELEMENTS[self._kind], name)
        same_mesh(self._bm, (x,), name)
        call("bm.make", self._bm._id, "remove", self._kind, x._n)
        self._bm._stale()


def source_number(bm, source, cls, prefix):
    if source is None:
        return 0
    if type(source) is not cls:
        raise TypeError("expected %s or None, not %s" % (cls.__name__, type(source).__name__))
    same_mesh(bm, (source,), prefix)
    return source._n


class BMVertSeq(_Whole):
    __slots__ = ()

    def new(self, co=(0.0, 0.0, 0.0), source=None):
        """Create a new vertex."""
        co = parse(co, 3, 3, "verts.new(co)")
        return self._new("vert", co, source_number(self._bm, source, BMVert, "verts.new(...)"))

    def remove(self, vert):
        """Remove a vert."""
        self._remove(vert, "verts.remove(vert)")


class BMEdgeSeq(_Whole):
    __slots__ = ()

    def new(self, verts, source=None):
        """Create a new edge from a given pair of verts."""
        source = source_number(self._bm, source, BMEdge, "edges.new(...)")
        return self._new("edge", elements(self._bm, verts, BMVert, 2, 2, "edges.new(...)"), source)

    def remove(self, edge):
        """Remove an edge."""
        self._remove(edge, "edges.remove(...)")

    def get(self, verts, fallback=None):
        """Return an edge which uses the verts passed."""
        n = refs(call("bm.make", self._bm._id, "find_edge", elements(self._bm, verts, BMVert, 2, 2, "edges.get(...)")))
        return self._bm._element("e", n[0]) if n else fallback


class BMFaceSeq(_Whole):
    __slots__ = ()

    def new(self, verts, source=None):
        """Create a new face from a given set of verts."""
        source = source_number(self._bm, source, BMFace, "faces.new(...)")
        return self._new("face", elements(self._bm, verts, BMVert, 3, 2 ** 63 - 1, "faces.new(...)"), source)

    def remove(self, face):
        """Remove a face."""
        self._remove(face, "faces.remove(...)")

    def get(self, verts, fallback=None):
        """Return a face which uses the verts passed."""
        n = refs(call("bm.make", self._bm._id, "find_face", elements(self._bm, verts, BMVert, 1, 2 ** 63 - 1, "faces.get(...)")))
        return self._bm._element("f", n[0]) if n else fallback

    @property
    def active(self):
        """Active face."""
        n = refs(call("bm.mesh", self._bm._id, "active_face"))
        return self._bm._element("f", n[0]) if n else None

    @active.setter
    def active(self, value):
        if value is not None and type(value) is not BMFace:
            raise TypeError("faces.active = f: expected BMFace or None, not %s" % type(value).__name__)
        if value is not None:
            same_mesh(self._bm, (value,), "faces.active = f")
        call("bm.mesh", self._bm._id, "set_active_face", 0 if value is None else value._n)


class BMLoopSeq:
    __slots__ = ("_bm",)

    @property
    def layers(self):
        """Custom-data layers (read-only)."""
        return BMLayerAccessLoop._make(self._bm)


# Selection history

class BMEditSelIter:
    __slots__ = ("_items",)

    def __iter__(self):
        return self

    def __next__(self):
        return next(self._items)


class BMEditSelSeq:
    """The elements that were selected, in order."""
    __slots__ = ("_bm",)

    def _list(self):
        return [self._bm._element(kind, n) for kind, n in call("bm.mesh", self._bm._id, "history")]

    @property
    def active(self):
        """The last selected element or None."""
        all = self._list()
        return all[-1] if all else None

    def __len__(self):
        return len(self._list())

    def __getitem__(self, i):
        all = self._list()
        if isinstance(i, slice):
            if i.step not in (None, 1):
                raise TypeError("BMElemSeq[slice]: slice steps not supported")
            return all[i]
        if not hasattr(i, "__index__"):
            raise AttributeError("BMElemSeq[key]: invalid key, key must be an int")
        try:
            return all[i]
        except IndexError:
            raise IndexError("BMElemSeq[index]: index %d out of range" % i) from None

    def __iter__(self):
        it = object.__new__(BMEditSelIter)
        it._items = iter(self._list())
        return it

    def __contains__(self, x):
        return x in self._list()

    def validate(self):
        """Ensures all elements in the selection history are selected."""
        call("bm.mesh", self._bm._id, "history_validate")

    def clear(self):
        """Empties the selection history."""
        call("bm.mesh", self._bm._id, "history_clear")

    def _check(self, x, name):
        if type(x) not in (BMVert, BMEdge, BMFace):
            raise TypeError("%s: expected a BMVert/BMedge/BMFace not a %s" % (name.replace("()", "(...)"), type(x).__name__))
        same_mesh(self._bm, (x,), name)

    def add(self, element):
        """Add an element to the selection history (no action taken if its already added)."""
        self._check(element, "select_history.add()")
        call("bm.mesh", self._bm._id, "history_add", element._kind, element._n)

    def discard(self, element):
        """Discard an element from the selection history."""
        self._check(element, "select_history.discard()")
        call("bm.mesh", self._bm._id, "history_remove", element._kind, element._n)

    def remove(self, element):
        """Remove an element from the selection history."""
        self._check(element, "select_history.remove()")
        if not call("bm.mesh", self._bm._id, "history_remove", element._kind, element._n):
            raise ValueError("select_history.remove(...): element not found in selection history")


# Layers

class BMDeformVert:
    """The weights of a vertex: group number to weight."""
    __slots__ = ("_v", "_layer")

    def _dict(self):
        return dict(call("bm.layer_get", self._v._bm._id, "v", "deform", "", self._v._n))

    def _put(self, d):
        call("bm.layer_set", self._v._bm._id, "v", "deform", "", self._v._n, [[k, w] for k, w in d.items()])

    def __len__(self):
        return len(self._dict())

    def __contains__(self, key):
        if not isinstance(key, int):
            raise TypeError("BMDeformVert.__contains__: expected an int, not %s" % type(key).__name__)
        return key in self._dict()

    def __getitem__(self, key):
        if not isinstance(key, int):
            raise TypeError("BMDeformVert keys must be integers, not %s" % type(key).__name__)
        d = self._dict()
        if key not in d:
            raise KeyError("BMDeformVert[key] = x: key not found")
        return d[key]

    def __setitem__(self, key, value):
        if not isinstance(key, int):
            raise TypeError("BMDeformVert keys must be integers, not %s" % type(key).__name__)
        if key < 0:
            raise KeyError("BMDeformVert[key] = x: weight keys cannot be negative")
        d = self._dict()
        d[key] = min(max(float(value), 0.0), 1.0)
        self._put(d)

    def __delitem__(self, key):
        d = self._dict()
        if key not in d:
            raise KeyError("del BMDeformVert[key]: key not found")
        del d[key]
        self._put(d)

    def keys(self):
        return list(self._dict())

    def values(self):
        return list(self._dict().values())

    def items(self):
        return list(self._dict().items())

    def get(self, key, default=None, /):
        if not isinstance(key, int):
            raise TypeError("get() argument 1 must be int, not %s" % type(key).__name__)
        return self._dict().get(key, default)

    def clear(self):
        self._put({})


class BMLoopUV:
    __slots__ = ("_l", "_layer")

    @property
    def uv(self):
        """Loops UV (as a 2D Vector)."""
        l, layer = self._l, self._layer
        return connected(lambda: layer._raw(l), lambda v: layer._put(l, v))

    @uv.setter
    def uv(self, value):
        self._layer._put(self._l, parse(value, 2, 2, "BMLoopUV.uv"))

    def _pin(self):
        return ".pn." + self._layer.name

    @property
    def pin_uv(self):
        """UV pin state."""
        if self._pin() not in call("bm.layers", self._l._bm._id, "l", "bool"):
            return False
        return call("bm.layer_get", self._l._bm._id, "l", "bool", self._pin(), self._l._n)

    @pin_uv.setter
    def pin_uv(self, value):
        if self._pin() not in call("bm.layers", self._l._bm._id, "l", "bool"):
            call("bm.layer_add", self._l._bm._id, "l", "bool", self._pin())
        call("bm.layer_set", self._l._bm._id, "l", "bool", self._pin(), self._l._n, boolean(value, ""))


class BMVertSkin:
    """What the Skin modifier knows about a vertex."""
    __slots__ = ("_v", "_layer")

    @property
    def radius(self):
        """Vert skin radii (as a 2D Vector)."""
        v = self._v
        return connected(lambda: floats(call("bm.layer_get", v._bm._id, "v", "uv", SKIN[0], v._n)), lambda x: call("bm.layer_set", v._bm._id, "v", "uv", SKIN[0], v._n, x))

    @radius.setter
    def radius(self, value):
        call("bm.layer_set", self._v._bm._id, "v", "uv", SKIN[0], self._v._n, parse(value, 2, 2, "BMVertSkin.radius"))


#: The attributes that hold it.
SKIN = ("skin_modifier_radius", "skin_modifier_root", "skin_modifier_loose")
for _i, _n in ((1, "use_root"), (2, "use_loose")):
    setattr(BMVertSkin, _n, property(lambda self, n=SKIN[_i]: call("bm.layer_get", self._v._bm._id, "v", "bool", n, self._v._n),
                                     lambda self, x, n=SKIN[_i]: call("bm.layer_set", self._v._bm._id, "v", "bool", n, self._v._n, boolean(x, ""))))


class BMLayerItem:
    """Exposes a single custom data layer."""
    __slots__ = ("_access", "_name", "_bm")

    def __init__(self, access, name):
        self._access, self._name, self._bm = access, name, access._bm

    @property
    def name(self):
        """The layers unique name (read-only)."""
        return self._name

    def __repr__(self):
        return "<BMLayerItem %r (%d)>" % (self._name, self._access.keys().index(self._name)) if self._name in self._access.keys() else "<BMLayerItem dead>"

    def copy_from(self, other):
        """Return a copy of the layer."""
        if not isinstance(other, BMLayerItem):
            raise TypeError("layer.copy_from(...): expected BMLayerItem, not '%s'" % type(other).__name__)
        if (other._access._kind, other._access._type) != (self._access._kind, self._access._type):
            raise ValueError("layer.copy_from(...): layer type mismatch")
        if other._name != self._name:
            for x in {"v": self._bm.verts, "e": self._bm.edges, "f": self._bm.faces}.get(self._access._kind) or [l for f in self._bm.faces for l in f.loops]:
                self._put(x, other._raw(x))

    def _raw(self, x):
        v = call("bm.layer_get", self._bm._id, x._kind, self._access._type, self._name, x._n)
        return floats(v) if isinstance(v, bytes) else v

    def _put(self, x, v):
        call("bm.layer_set", self._bm._id, x._kind, self._access._type, self._name, x._n, v)

    def _read(self, x):
        type = self._access._type
        if type in ("float_vector", "float_color", "color"):
            return connected(lambda: self._raw(x), lambda v: self._put(x, v))
        if type == "uv":
            self._raw(x)
            uv = object.__new__(BMLoopUV)
            uv._l, uv._layer = x, self
            return uv
        if type == "skin":
            s = object.__new__(BMVertSkin)
            s._v, s._layer = x, self
            return s
        if type == "deform":
            d = object.__new__(BMDeformVert)
            d._v, d._layer = x, self
            return d
        v = self._raw(x)
        return v.encode("utf-8", "surrogateescape") if type == "string" else v

    def _write(self, x, value):
        type = self._access._type
        if type == "uv":
            if not isinstance(value, BMLoopUV):
                raise TypeError("expected BMLoopUV, not a %s" % value.__class__.__name__)
            value = value._layer._raw(value._l)
        elif type == "deform":
            if not isinstance(value, BMDeformVert):
                raise TypeError("expected BMDeformVert, not a %s" % value.__class__.__name__)
            value = [[k, w] for k, w in value._dict().items()]
        elif type in ("float_vector", "float_color", "color"):
            n = 3 if type == "float_vector" else 4
            value = parse(value, n, n, "BMElem[%s] = value" % type)
        elif type == "string":
            if not isinstance(value, bytes):
                raise TypeError("expected bytes, not a %s" % value.__class__.__name__)
            value = value[:255].decode("utf-8", "surrogateescape")
        elif type == "bool":
            value = boolean(value, "")
        elif type == "int":
            if not hasattr(value, "__index__"):
                raise TypeError("'%s' object cannot be interpreted as an integer" % value.__class__.__name__)
            value = value.__index__()
        elif not hasattr(value, "__float__") and not hasattr(value, "__index__"):
            raise TypeError("expected a float, not a %s" % value.__class__.__name__)
        else:
            value = float(value)
        self._put(x, value)


class BMLayerCollection:
    """Gives access to a collection of custom data layers of the same type and behaves like Python dictionaries."""
    __slots__ = ("_bm", "_kind", "_type")

    def _start(self):
        return {"bool": False, "int": 0, "float": 0.0, "float_vector": (0.0,) * 3, "float_color": (0.0,) * 4, "color": (0.0,) * 4, "string": b""}[self._type]

    @property
    def is_singleton(self):
        """True if there can exists only one layer of this type (read-only)."""
        return self._type in ("deform", "skin")

    @property
    def active(self):
        """The active layer of this type (read-only)."""
        names = self.keys()
        if not names:
            return None
        chosen = self._bm._active.get((self._kind, self._type))
        return BMLayerItem(self, chosen if chosen in names else names[0])

    def keys(self):
        if self._type == "skin":
            return [""] if SKIN[0] in call("bm.layers", self._bm._id, "v", "uv") else []
        return call("bm.layers", self._bm._id, self._kind, self._type)

    def values(self):
        return [BMLayerItem(self, n) for n in self.keys()]

    def items(self):
        return [(n, BMLayerItem(self, n)) for n in self.keys()]

    def get(self, key, default=None):
        if not isinstance(key, str):
            raise TypeError("get() argument 1 must be str, not %s" % type(key).__name__)
        return BMLayerItem(self, key) if key in self.keys() else default

    def new(self, name=""):
        """Create a new layer."""
        if self.is_singleton and self.keys():
            raise ValueError("layers.new(): is a singleton, use verify() instead")
        if self._type == "skin":
            for t, n in zip(("uv", "bool", "bool"), SKIN):
                call("bm.layer_add", self._bm._id, "v", t, n)
            for v in self._bm.verts:
                call("bm.layer_set", self._bm._id, "v", "uv", SKIN[0], v._n, (0.0, 0.0))
            return BMLayerItem(self, "")
        if not name and not self.is_singleton:
            name = {"float": "Float", "int": "Int", "bool": "Boolean", "float_vector": "Float3", "float_color": "Color", "color": "Col", "string": "String", "uv": "Float2"}[self._type]
        return BMLayerItem(self, call("bm.layer_add", self._bm._id, self._kind, self._type, name))

    def verify(self):
        """Create a new layer or return an existing active layer."""
        return self.active or self.new()

    def remove(self, layer):
        """Remove a layer."""
        if not isinstance(layer, BMLayerItem) or layer._bm is not self._bm or (layer._access._kind, layer._access._type) != (self._kind, self._type) or layer._name not in self.keys():
            raise ValueError("layers.remove(x): x not in layers")
        call("bm.layer_remove", self._bm._id, self._kind, self._type, layer._name)

    def __len__(self):
        return len(self.keys())

    def __contains__(self, key):
        return isinstance(key, str) and key in self.keys()

    def __iter__(self):
        return iter(self.values())

    def __getitem__(self, key):
        names = self.keys()
        if isinstance(key, str):
            if key not in names:
                raise KeyError("BMLayerCollection[key]: key \"%s\" not found" % key)
            return BMLayerItem(self, key)
        if isinstance(key, slice):
            if key.step not in (None, 1):
                raise TypeError("BMLayerCollection[slice]: slice steps not supported")
            return [BMLayerItem(self, n) for n in names[key]]
        if not hasattr(key, "__index__"):
            raise AttributeError("BMLayerCollection[key]: invalid key, key must be an int")
        try:
            return BMLayerItem(self, names[key])
        except IndexError:
            raise IndexError("BMLayerCollection[index]: index %d out of range" % key) from None

    def __repr__(self):
        return "<BMLayerCollection object at 0x%x>" % id(self)


class _Access:
    __slots__ = ("_bm",)
    _kind = ""

    @classmethod
    def _make(cls, bm):
        self = object.__new__(cls)
        self._bm = bm
        return self


def _layers(type):
    def get(self):
        c = object.__new__(BMLayerCollection)
        c._bm, c._kind, c._type = self._bm, self._kind, type
        return c
    return property(get)


ACCESS = {}
for _kind, _name in (("v", "Vert"), ("e", "Edge"), ("f", "Face"), ("l", "Loop")):
    _space = {t: _layers(t) for t in ("bool", "color", "float", "float_color", "float_vector", "int", "string")}
    if _kind == "v":
        _space.update({t: _layers(t) for t in ("deform", "shape", "skin")})
    if _kind == "l":
        _space["uv"] = _layers("uv")
    ACCESS[_kind] = type("BMLayerAccess" + _name, (_Access,), dict(_space, __slots__=(), _kind=_kind, __module__="bmesh.types"))
BMLayerAccessVert, BMLayerAccessEdge, BMLayerAccessFace, BMLayerAccessLoop = ACCESS.values()


# The mesh

class BMesh:
    """The BMesh data structure"""
    __slots__ = ("_id", "_elements", "_tables", "_active", "_of", "__weakref__")

    def __new__(cls, *args):
        raise TypeError("cannot create 'BMesh' instances")

    @classmethod
    def _make(cls, n, of=None):
        self = object.__new__(cls)
        self._id, self._elements, self._tables, self._active, self._of = n, WeakValueDictionary(), {}, {}, of
        return self

    def _element(self, kind, n):
        x = self._elements.get((kind, n))
        if x is None:
            x = object.__new__(ELEMENTS[kind])
            x._bm, x._n = self, n
            self._elements[kind, n] = x
        return x

    def _stale(self):
        """Elements came or went: the tables for `verts[3]` are out of date."""
        self._tables.clear()

    def __del__(self):
        if getattr(self, "_id", 0) and self._of is None:
            try:
                call("bm.free", self._id)
            except Exception:
                pass

    @property
    def is_valid(self):
        """True when this element is valid (hasn't been removed)."""
        return self._id != 0

    @property
    def is_wrapped(self):
        """True when this mesh is owned by blender (typically the editmode BMesh)."""
        return self._of is not None

    def _whole(self, cls, kind):
        self._check()
        return cls._make(self, kind, None)

    def _check(self):
        if not self._id:
            raise ReferenceError("BMesh data of type BMesh has been removed")

    @property
    def verts(self):
        """This meshes vert sequence (read-only)."""
        return self._whole(BMVertSeq, "v")

    @property
    def edges(self):
        """This meshes edge sequence (read-only)."""
        return self._whole(BMEdgeSeq, "e")

    @property
    def faces(self):
        """This meshes face sequence (read-only)."""
        return self._whole(BMFaceSeq, "f")

    @property
    def loops(self):
        """This meshes loops (read-only)."""
        self._check()
        s = object.__new__(BMLoopSeq)
        s._bm = self
        return s

    @property
    def select_history(self):
        """Sequence of selected items (the last is displayed as active)."""
        self._check()
        s = object.__new__(BMEditSelSeq)
        s._bm = self
        return s

    @select_history.setter
    def select_history(self, value):
        self._check()
        call("bm.mesh", self._id, "history_clear")
        for x in value:
            self.select_history.add(x)

    @property
    def select_mode(self):
        """The selection mode, values can be {'VERT', 'EDGE', 'FACE'}, can't be assigned an empty set."""
        n = call("bm.mesh", self._id, "select_mode")
        return {name for k, name in ((1, "VERT"), (2, "EDGE"), (4, "FACE")) if n & k}

    @select_mode.setter
    def select_mode(self, value):
        if not isinstance(value, (set, frozenset)):
            raise TypeError("bm.select_mode expected a set, not %s" % type(value).__name__)
        known = {"VERT": 1, "EDGE": 2, "FACE": 4}
        for x in value:
            if x not in known:
                raise ValueError("bm.select_mode: '%s' not found in (%s)" % (x, list(known)))
        if not value:
            raise TypeError("bm.select_mode: cannot assign an empty value")
        call("bm.mesh", self._id, "set_select_mode", sum(known[x] for x in value))

    @property
    def uv_select_sync_valid(self):
        return call("bm.mesh", self._id, "sync")

    @uv_select_sync_valid.setter
    def uv_select_sync_valid(self, value):
        call("bm.mesh", self._id, "set_sync", boolean(value, ""))

    def copy(self):
        """Return a copy of this BMesh."""
        self._check()
        new = BMesh._make(call("bm.copy", self._id))
        new._active.update(self._active)
        return new

    def clear(self):
        """Clear all mesh data."""
        self._check()
        call("bm.clear", self._id)
        self._stale()

    def free(self):
        """Explicitly free the BMesh data from memory, causing exceptions on further access."""
        if self._id:
            if self._of is None:
                call("bm.free", self._id)
            else:
                _edit.pop(self._of, None)
            self._id = 0

    def to_mesh(self, mesh):
        """Writes this BMesh data into an existing Mesh data-block."""
        self._check()
        if type(mesh).__name__ != "Mesh":
            raise TypeError("expected 'Mesh' type found '%s' instead" % type(mesh).__name__)
        if mesh.is_editmode:
            raise ValueError("to_mesh(): Mesh '%s' is in editmode" % mesh.name)
        call("bm.to_mesh", self._id, mesh)

    def from_object(self, object, depsgraph, *, cage=False, face_normals=True, vertex_normals=True):
        """Initialize this bmesh from existing object data-block (only meshes are currently supported)."""
        self._check()
        if object.type != "MESH" and not object.to_mesh():
            raise ValueError("from_object(...): Object '%s' has no usable mesh data" % object.name)
        self._fill(object.evaluated_get(depsgraph).data)

    def from_mesh(self, mesh, *, face_normals=True, vertex_normals=True, use_shape_key=False, shape_key_index=0):
        """Initialize this bmesh from existing mesh data-block."""
        self._check()
        if type(mesh).__name__ != "Mesh":
            raise TypeError("expected 'Mesh' type found '%s' instead" % type(mesh).__name__)
        self._fill(mesh)

    def _fill(self, mesh):
        call("bm.from_mesh", self._id, mesh._id)
        self._stale()
        active = mesh.uv_layers.active
        if active is not None:
            self._active["l", "uv"] = active.name

    def select_flush_mode(self, *, flush_down=False):
        """Flush selection based on the current mode current BMesh.select_mode."""
        call("bm.mesh", self._id, "select_flush_mode", bool(flush_down))

    def select_flush(self, select):
        """Flush selection from vertices, independent of the current selection mode."""
        call("bm.mesh", self._id, "select_flush", boolean(select, ""))

    def _uv(self, what, *args):
        uv = self.loops.layers.uv
        call("bm.uv", self._id, what, uv.keys().index(uv.active.name) if uv.keys() else -1, *args)

    def _uv_ready(self, prefix, shared=False):
        if not self.uv_select_sync_valid:
            raise ValueError("%s: bm.uv_select_sync_valid: must be true" % prefix)
        if shared and not self.loops.layers.uv.keys():
            raise ValueError("%s: failed, no UV layer found" % prefix)

    def uv_select_flush_mode(self, *, flush_down=False):
        """Flush selection based on the current mode current BMesh.select_mode."""
        self._check()
        self._uv("flush_mode", flag01(flush_down))

    def uv_select_flush(self, select, /):
        """Flush selection from UV vertices to edges & faces."""
        self._check()
        select = boolean(select, "")
        self._uv_ready("uv_select_flush(...)")
        self._uv("flush", select)

    def uv_select_flush_shared(self, select, /):
        """Flush selection from UV vertices to contiguous UV's independent of the current selection mode."""
        self._check()
        select = boolean(select, "")
        self._uv_ready("uv_select_flush_shared(...)")
        self._uv("flush_shared", select)

    def uv_select_sync_from_mesh(self, *, sticky_select_mode="SHARED_LOCATION"):
        """Sync selection from mesh to UVs."""
        self._check()
        how = sticky(sticky_select_mode)
        if how == "SHARED_LOCATION" and not self.loops.layers.uv.keys():
            raise ValueError("sticky_select_mode='SHARED_LOCATION' requires UV's")
        self._uv("from_mesh", how)

    def uv_select_sync_to_mesh(self, /):
        """Sync selection from UVs to the mesh."""
        self._check()
        self._uv_ready("uv_select_sync_to_mesh(...)")
        self._uv("to_mesh")

    def _uv_set(self, name, select, how, kinds, given):
        self._check()
        prefix, select, how = name + "(...)", flag01(select), sticky(how)
        self._uv_ready(prefix, how == "SHARED_LOCATION")
        given = [None if x is None else list(x) for x in given]
        for x in given:
            if x and all(hasattr(i, "_bm") and i.is_valid and i._bm is x[0]._bm for i in x) and x[0]._bm is not self:
                raise ValueError("%s: elements must be from a singe BMesh" % prefix)
        lists = [[] if x is None else elements(self, x, cls, 0, 2 ** 63 - 1, prefix) for cls, x in zip(kinds, given)]
        uv = self.loops.layers.uv
        at = uv.keys().index(uv.active.name) if how == "SHARED_LOCATION" else -1
        call("bm.uv", self._id, "set" if kinds[0] is BMLoop else "set_from_mesh", at, select, *lists)

    def uv_select_foreach_set(self, select, /, *, loop_verts=None, loop_edges=None, faces=None, sticky_select_mode="SHARED_LOCATION"):
        """Set the UV selection state for loop-vertices, loop-edges & faces."""
        self._uv_set("uv_select_foreach_set", select, sticky_select_mode, (BMLoop, BMLoop, BMFace), (loop_verts, loop_edges, faces))

    def uv_select_foreach_set_from_mesh(self, select, /, *, verts=None, edges=None, faces=None, sticky_select_mode="SHARED_LOCATION"):
        """Select or de-select mesh elements, updating the UV selection."""
        self._uv_set("uv_select_foreach_set_from_mesh", select, sticky_select_mode, (BMVert, BMEdge, BMFace), (verts, edges, faces))

    def normal_update(self):
        """Update normals of mesh faces and verts."""
        self._check()
        call("bm.mesh", self._id, "normal_update")

    def transform(self, matrix, *, filter=None):
        """Transform the mesh (optionally filtering flagged data only)."""
        self._check()
        if not isinstance(matrix, Matrix):
            raise TypeError("transform() argument 1 must be Matrix, not %s" % type(matrix).__name__)
        if len(matrix) != 4 or len(matrix[0]) != 4:
            raise ValueError("expected a 4x4 matrix")
        known = {"SELECT": 1, "HIDE": 2, "SEAM": 4, "SMOOTH": 8, "TAG": 16}
        only = 0
        for x in filter or ():
            if x not in known:
                raise ValueError("bm.transform: '%s' not found in (%s)" % (x, list(known)))
            only |= known[x]
        call("bm.mesh", self._id, "transform", [x for c in matrix.col for x in c], only)

    def calc_volume(self, *, signed=False):
        """Calculate mesh volume based on face normals."""
        self._check()
        v = call("bm.mesh", self._id, "volume")
        return v if signed else abs(v)

    def calc_loop_triangles(self):
        """Calculate triangle tessellation from quads/ngons."""
        self._check()
        n = refs(call("bm.mesh", self._id, "triangles"))
        l = [self._element("l", x) for x in n]
        return [tuple(l[i:i + 3]) for i in range(0, len(l), 3)]

    def __repr__(self):
        if not self._id:
            return "<BMesh dead at 0x%x>" % id(self)
        return "<BMesh(0x%x), totvert=%d, totedge=%d, totface=%d, totloop=%d>" % (
            id(self), len(self.verts), len(self.edges), len(self.faces), call("bm.len", self._id, "l"))


_edit = {}

for _c in list(vars().values()):
    if isinstance(_c, type) and _c.__module__ == __name__:
        _c.__module__ = "builtins"

def __dir__():
    return ["__doc__", "__loader__", "__name__", "__package__", "__spec__"] + [n for n in list(globals()) if n.startswith("BM")]
