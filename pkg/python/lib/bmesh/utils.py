# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/bmesh/bmesh_py_utils.cc.
"""This module provides access to blenders bmesh data structures."""
from _blood import call as _call
from mathutils._base import parse as _parse

from . import types as _types
from .types import BMEdge as _BMEdge, BMFace as _BMFace, BMLoop as _BMLoop, BMVert as _BMVert, elements as _elements, refs as _refs, same_mesh as _same_mesh


def _take(name, i, x, cls):
    if type(x) is not cls:
        raise TypeError("%s() argument %d must be %s, not %s" % (name, i, cls.__name__, type(x).__name__))
    if not x.is_valid:
        raise ReferenceError("BMesh data of type %s has been removed" % cls.__name__)
    return x


def _do(x, what, *args):
    bm = x._bm
    out = _call("bm.do", bm._id, what, *args)
    bm._stale()
    return out


def _one(x, kind, data):
    return None if data is None else x._bm._element(kind, _refs(data)[0])


def _all(x, kind, data):
    return tuple(x._bm._element(kind, n) for n in _refs(data))


def vert_collapse_edge(vert, edge, /):
    """Collapse a vertex into an edge."""
    _take("vert_collapse_edge", 1, vert, _BMVert), _take("vert_collapse_edge", 2, edge, _BMEdge)
    return _one(vert, "e", _do(vert, "vert_collapse_edge", vert._n, edge._n))


def vert_collapse_faces(vert, edge, fac, join_faces, /):
    """Collapses a vertex that has only two manifold edges onto a vertex it shares an edge with."""
    _take("vert_collapse_faces", 1, vert, _BMVert), _take("vert_collapse_faces", 2, edge, _BMEdge)
    return _one(vert, "e", _do(vert, "vert_collapse_faces", vert._n, edge._n, float(fac), bool(join_faces)))


def vert_dissolve(vert, /):
    """Dissolve this vertex (will be removed)."""
    return _do(_take("vert_dissolve", 1, vert, _BMVert), "vert_dissolve", vert._n)


def vert_splice(vert, vert_target, /):
    """Splice vert into vert_target."""
    _take("vert_splice", 1, vert, _BMVert), _take("vert_splice", 2, vert_target, _BMVert)
    _same_mesh(vert._bm, (vert_target,), "vert_splice(...)")
    _do(vert, "vert_splice", vert._n, vert_target._n)


def vert_separate(vert, edges, /):
    """Separate this vertex at every edge."""
    _take("vert_separate", 1, vert, _BMVert)
    return _all(vert, "v", _do(vert, "vert_separate", vert._n, _elements(vert._bm, edges, _BMEdge, 0, 2 ** 63 - 1, "vert_separate(...)")))


def edge_split(edge, vert, fac, /):
    """Split an edge, return the newly created data."""
    _take("edge_split", 1, edge, _BMEdge), _take("edge_split", 2, vert, _BMVert)
    e, v = _do(edge, "edge_split", edge._n, vert._n, float(fac))
    return _one(edge, "e", e), _one(edge, "v", v)


def edge_rotate(edge, ccw=False, /):
    """Rotate the edge and return the newly created edge."""
    return _one(edge, "e", _do(_take("edge_rotate", 1, edge, _BMEdge), "edge_rotate", edge._n, bool(ccw)))


def face_split(face, vert_a, vert_b, *, coords=None, use_exist=True, source=None):
    """Face split with optional intermediate points."""
    _take("face_split", 1, face, _BMFace), _take("face_split", 2, vert_a, _BMVert), _take("face_split", 3, vert_b, _BMVert)
    if source is not None:
        if type(source) is not _BMEdge:
            raise TypeError("expected BMEdge or None, not %s" % type(source).__name__)
        _same_mesh(face._bm, (source,), "face_split(...)")
    if coords is not None:
        coords = [x for c in coords for x in _parse(c, 3, 3, "face_split(...): ")]
    f, l = _do(face, "face_split", face._n, vert_a._n, vert_b._n, coords, bool(use_exist), source._n if source is not None else 0)
    return _one(face, "f", f), _one(face, "l", l)


def face_split_edgenet(face, edgenet):
    """Splits a face into any number of regions defined by an edgenet."""
    _take("face_split_edgenet", 1, face, _BMFace)
    return _all(face, "f", _do(face, "face_split_edgenet", face._n, _elements(face._bm, edgenet, _BMEdge, 1, 2 ** 63 - 1, "face_split_edgenet(...)")))


def face_join(faces, remove=True, /):
    """Joins a sequence of faces."""
    faces = list(faces)
    for f in faces[:1]:
        _take("face_join", 1, f, _BMFace)
    n = _elements(faces[0]._bm if faces else None, faces, _BMFace, 2, 2 ** 63 - 1, "face_join(...)")
    return _one(faces[0], "f", _do(faces[0], "face_join", n, bool(remove)))


def face_vert_separate(face, vert, /):
    """Rip a vertex in a face away and add a new vertex."""
    _take("face_vert_separate", 1, face, _BMFace), _take("face_vert_separate", 2, vert, _BMVert)
    _same_mesh(face._bm, (vert,), "face_vert_separate()")
    return _one(face, "v", _do(face, "face_vert_separate", face._n, vert._n))


def face_flip(face, /):
    """Flip the faces direction."""
    if type(face) is not _BMFace:
        raise TypeError("face_flip(face): BMFace expected, not '%s'" % type(face).__name__)
    _do(_take("face_flip", 1, face, _BMFace), "face_flip", face._n)


def loop_separate(loop, /):
    """Rip a vertex in a face away and add a new vertex."""
    if type(loop) is not _BMLoop:
        raise TypeError("loop_separate(loop): BMLoop expected, not '%s'" % type(loop).__name__)
    return _one(loop, "v", _do(_take("loop_separate", 1, loop, _BMLoop), "loop_separate", loop._n))


def uv_select_check(bm, /, *, sync=True, flush=False, contiguous=False):
    """Verify that UV selection is valid. Returns None, or a dictionary with what is wrong."""
    if not isinstance(bm, _types.BMesh):
        raise TypeError("uv_select_check() argument 1 must be BMesh, not %s" % type(bm).__name__)
    sync, flush, contiguous = _types.flag01(sync), _types.flag01(flush), _types.flag01(contiguous)
    bm._check()
    if sync:
        bm._uv_ready("uv_select_check(...)")
    uv = bm.loops.layers.uv
    if contiguous and not uv.keys():
        raise ValueError("contiguous=True for a mesh without UV coordinates")
    found = _call("bm.uv", bm._id, "check", uv.keys().index(uv.active.name) if contiguous else -1, sync, flush, contiguous)
    return found if any(found.values()) else None
