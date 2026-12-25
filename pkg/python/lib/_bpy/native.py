# SPDX-License-Identifier: GPL-3.0-or-later
"""The way functions written in C take their arguments, and what they say when those are wrong."""
from functools import wraps


class fixed:
    """An attribute that cannot be set (`PyGetSetDef` without a setter)."""

    def __init__(self, read):
        self.read = read

    def __set_name__(self, owner, name):
        self.name = name

    def __get__(self, obj, cls=None):
        return self if obj is None else self.read(obj)

    def __set__(self, obj, value):
        raise AttributeError("attribute '%s' of '%s' objects is not writable" % (self.name, getattr(type(obj), "_c_name", type(obj).__name__)))


def one(name):
    """A function of exactly one positional argument (`METH_O`)."""
    def add(f):
        @wraps(f)
        def g(*args, **kw):
            if kw:
                raise TypeError("%s() takes no keyword arguments" % name)
            if len(args) != 1:
                raise TypeError("%s() takes exactly one argument (%d given)" % (name, len(args)))
            return f(*args)
        g.__signature_text__ = name
        return g
    return add


KINDS = {"bytes": (bytes, "bytes"), "str": (str, "str"), "tuple": (tuple, "tuple"), "set": (set, "set"), "dict": (dict, "dict")}


def one_of(v, among):
    """`PyC_ParseStringEnum`"""
    if not isinstance(v, str):
        raise ValueError("expected a string, got %s" % type(v).__name__)
    if v not in among:
        raise ValueError("expected a string in (%s), got '%s'" % (", ".join("'%s'" % x for x in among), v))
    return v


def takes(name, required, optional="", types=None, counted=False):
    """Arguments as `PyArg_ParseTupleAndKeywords` reads them: names that must be there, and names that need a keyword.
    A star before the first of the required ones means that they need one too."""
    # `counted` is for those that say how many they want when there are none (`_PyArg_Parser` with a single "s#").
    only = required.startswith("*")
    must = required.lstrip("* ").split()
    more = optional.split()
    every = must + more

    def add(f):
        @wraps(f)
        def g(*args, **kw):
            most = 0 if only else len(must)
            if len(args) > most:
                if not most:
                    raise TypeError("%s() takes no positional arguments" % name)
                raise TypeError("%s() takes %s %d positional argument%s (%d given)" % (
                    name, "at most" if only else "exactly", most, "" if most == 1 else "s", len(args)))
            if counted and not args and not kw:
                raise TypeError("%s() takes exactly %d positional argument%s (0 given)" % (name, most, "" if most == 1 else "s"))
            given = dict(zip(must, args))
            for i, k in enumerate(must):
                if k not in given:
                    if k not in kw:
                        raise TypeError("%s() missing required argument '%s' (pos %d)" % (name, k, i + 1))
            for k in kw:
                if k in given:
                    raise TypeError("argument for %s() given by name ('%s') and position (%d)" % (name, k, must.index(k) + 1))
                if k not in every:
                    raise TypeError("%s() got an unexpected keyword argument '%s'" % (name, k))
            given.update(kw)
            for k, kind in (types or {}).items():
                cls, word = KINDS[kind]
                if k in given and not isinstance(given[k], cls):
                    raise TypeError("%s() argument %d must be %s, not %s" % (name, every.index(k) + 1, word, "None" if given[k] is None else type(given[k]).__name__))
            return f(**given)
        return g
    return add
