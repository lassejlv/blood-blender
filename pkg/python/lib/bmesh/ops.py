# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/bmesh/bmesh_py_ops.cc and bmesh_py_ops_call.cc.
"""Access to BMesh operators."""
from _blood import call as _call
from mathutils import Matrix as _Matrix
from mathutils._base import parse as _parse

from ._table import OPS as _OPS
from .types import BMEdge as _BMEdge, BMElemSeq as _BMElemSeq, BMFace as _BMFace, BMVert as _BMVert, BMesh as _BMesh, _Selectable, refs as _refs

_CLASSES = {"v": _BMVert, "e": _BMEdge, "f": _BMFace}
_WHOLE = {"BMVertSeq": "v", "BMEdgeSeq": "e", "BMFaceSeq": "f"}
_FULL = {"v": "BMVert", "e": "BMEdge", "f": "BMFace", "l": "BMLoop"}


def _kinds(kinds):
    """BPy_BMElem_StringFromHType_ex"""
    return "(%s)" % "/".join(_FULL[k] for k in kinds)


class BMeshOpFunc:
    __slots__ = ("_name",)

    def __init__(self, name):
        self._name = name

    def __repr__(self):
        return "<BMeshOpFunc bmesh.ops.%s()>" % self._name

    @property
    def __doc__(self):
        given, made, _ = _OPS[self._name]
        return "BMeshOpFunc bmesh.ops.%s(bmesh, %s)\n  -> dict(%s)" % (self._name, _signature(given), _signature(made))

    def __call__(self, *args, **kw):
        if len(args) != 1 or not isinstance(args[0], _BMesh):
            raise TypeError("bmesh operators expect a single BMesh positional argument, all other args must be keywords")
        bm, name = args[0], self._name
        bm._check()
        slots = {s[0]: s for s in _OPS[name][0]}
        given = {}
        for k, v in kw.items():
            if k not in slots:
                raise TypeError('%s: keyword "%s" is invalid for this operator' % (name, k))
            given[k] = _slot(bm, name, slots[k], v)
        for k, s in slots.items():
            if k not in given and len(s) > 2 and "enum" in s[2] and "flags" not in s[2]:
                given[k] = next(iter(s[2]["enum"]))
        try:
            out = _call("bm.op", bm._id, name, _OPS[name][2], given)
        finally:
            bm._stale()
        made = _OPS[name][1]
        if not made:
            return None
        return {s[0].partition(".")[0]: _result(bm, s, out.get(s[0].partition(".")[0])) for s in made}


BMeshOpFunc.__module__ = "builtins"


def _signature(slots):
    values = {"BOOL": "False", "INT": "0", "FLT": "0.0", "PTR": "None", "MAT": "Matrix()", "VEC": "Vector()", "MAPPING": "{}", "ELEMENT_BUF": "[]"}
    out = []
    for s in slots:
        more = s[2] if len(s) > 2 else {}
        v = "None" if "one" in more else "{''}" if "flags" in more else "'%s'" % next(iter(more["enum"])) if "enum" in more else values[s[1]]
        out.append("%s=%s" % (s[0].partition(".")[0], v))
    return ", ".join(out)


def _element(bm, op, slot, x, kinds, text):
    if not isinstance(x, _Selectable) or x._kind not in kinds:
        raise TypeError('%s: keyword "%s" %s, expected a %s not %s' % (op, slot, text, "BMVert" if kinds == "v" else "BMEdge" if kinds == "e" else "BMFace" if kinds == "f" else "BMVert/BMEdge/BMFace", type(x).__name__))
    if not x.is_valid:
        raise TypeError('%s: keyword "%s" %s invalidated element' % (op, slot, text))
    if x._bm is not bm:
        raise TypeError('%s: keyword "%s" %s from another mesh' % (op, slot, text))
    return [x._kind, x._n]


def _slot(bm, op, s, v):
    name, kind, more = s[0], s[1], s[2] if len(s) > 2 else {}
    if kind == "BOOL":
        try:
            n = v.__index__()
        except AttributeError:
            n = -1
        if n not in (0, 1):
            raise TypeError('%s: keyword "%s" expected True/False or 0/1, not %s' % (op, name, type(v).__name__))
        return bool(n)
    if kind == "INT":
        if "flags" in more:
            if not isinstance(v, (set, frozenset)):
                raise TypeError("%s expected a set, not %s" % (name, type(v).__name__))
            for x in v:
                if x not in more["enum"]:
                    raise ValueError("%s: '%s' not found in (%s)" % (name, x, list(more["enum"])))
            return sorted(v)
        if "enum" in more:
            if not isinstance(v, str):
                raise TypeError('%s: keyword "%s" expected a string, not %s' % (op, name, type(v).__name__))
            if v not in more["enum"]:
                raise ValueError("%s: '%s' not found in (%s)" % (name, v, list(more["enum"])))
            return v
        if not hasattr(v, "__index__"):
            raise TypeError('%s: keyword "%s" expected an int, not %s' % (op, name, type(v).__name__))
        return v.__index__()
    if kind == "FLT":
        if not hasattr(v, "__float__") and not hasattr(v, "__index__"):
            raise TypeError('%s: keyword "%s" expected a float, not %s' % (op, name, type(v).__name__))
        return float(v)
    if kind == "MAT":
        if not isinstance(v, _Matrix):
            raise TypeError("expected a mathutils.Matrix, not a %s" % type(v).__name__)
        if len(v) != len(v[0]) or len(v) not in (3, 4):
            raise TypeError('%s: keyword "%s" expected a 3x3 or 4x4 matrix' % (op, name))
        return [x for c in v.to_4x4().col for x in c]
    if kind == "VEC":
        return _parse(v, 3, 3, name)
    if kind == "PTR":
        raise NotImplementedError('%s: keyword "%s" type %d not working yet!' % (op, name, 4))
    if kind == "ELEMENT_BUF":
        kinds = more["of"]
        if "one" in more:
            return _split([_element(bm, op, name, v, kinds, "single element")])
        whole = _WHOLE.get(type(v).__name__)
        if whole or type(v) is _BMElemSeq:
            if v._bm is not bm:
                raise TypeError('%s: keyword "%s" element buffer, invalidated sequence' % (op, name))
            if v._kind not in kinds:
                raise TypeError('%s: keyword "%s" element buffer, expected a sequence of %s not %s' % (op, name, _kinds(kinds), _kinds(v._kind)))
            return [v._all() if k == v._kind else [] for k in "vef"]
        if not hasattr(v, "__getitem__") or not hasattr(v, "__len__") or isinstance(v, dict):
            raise TypeError('%s: keyword "%s" expected a bmesh sequence, list, (htype, flag) pair, not %s' % (op, name, type(v).__name__))
        out, seen = [], set()
        for i, x in enumerate(v):
            if not isinstance(x, _Selectable) or x._kind not in kinds:
                raise TypeError("%s: expected %s, not '%s'" % (name, _kinds(kinds), type(x).__name__))
            if not x.is_valid:
                raise TypeError("%s: %d %s has been removed" % (name, i, type(x).__name__))
            if x._bm is not bm:
                raise ValueError("%s: %d %s is from another mesh" % (name, i, _kinds(x._kind)))
            key = x._kind, x._n
            if key in seen:
                raise ValueError("%s: found the same %s used multiple times" % (name, _kinds(x._kind)))
            seen.add(key)
            out.append(key)
        return _split(out)
    if more["map"] == "EMPTY":
        if not isinstance(v, set):
            raise TypeError('%s: keyword "%s" expected a set, not %s' % (op, name, type(v).__name__))
        return [_element(bm, op, name, x, "vef", "invalid key in set") for x in v]
    if not isinstance(v, dict):
        raise TypeError('%s: keyword "%s" expected a dict, not %s' % (op, name, type(v).__name__))
    if more["map"] == "INTERNAL":
        raise NotImplementedError("This arguments mapping subtype %d is not supported" % 69)
    out = []
    for k, x in v.items():
        k = _element(bm, op, name, k, "vef", "invalid key in dict")
        if more["map"] == "ELEM":
            out.append(k + _element(bm, op, name, x, "vef", "invalid value in dict"))
        elif not hasattr(x, "__float__") and not hasattr(x, "__index__"):
            raise TypeError('%s: keyword "%s" expected a dict with float values, not %s' % (op, name, type(x).__name__))
        else:
            out.append(k + [float(x)])
    return out


def _split(elements):
    return [[n for k, n in elements if k == kind] for kind in "vef"]


def _result(bm, s, v):
    more = s[2] if len(s) > 2 else {}
    if s[1] == "ELEMENT_BUF":
        return [bm._element(k, n) for k, all_ in zip("vef", v or ()) for n in _refs(all_)]
    if s[1] == "MAPPING":
        return {bm._element(a, b): bm._element(c, d) for a, b, c, d in v or ()} if more["map"] == "ELEM" else {bm._element(a, b): x for a, b, x in v or ()}
    return v


_functions = {}


def __getattr__(name):
    if name not in _OPS:
        raise AttributeError('BMeshOpsModule: operator "%s" doesn\'t exist' % name)
    if name not in _functions:
        _functions[name] = BMeshOpFunc(name)
    return _functions[name]


def __dir__():
    return list(_OPS)
