# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/mathutils/mathutils.cc.
"""What all the types of mathutils share. Numbers are kept as Python floats that hold exactly what
a 32-bit float can; what is more than a few operations long is computed by the program."""
from ctypes import c_float
from struct import Struct

from _blood import call

_STRUCTS = {n: Struct("%df" % n) for n in range(1, 17)}


def single(values):
    """The values rounded to 32 bits."""
    n = len(values)
    s = _STRUCTS.get(n) or Struct("%df" % n)
    try:
        return list(s.unpack(s.pack(*values)))
    except OverflowError:
        return [c_float(x).value for x in values]


def f32(x):
    return c_float(x).value


def compute(name, *args):
    """Runs a function of mathutils.blood, which answers 32-bit floats."""
    return list(memoryview(call("math." + name, *args)).cast("f"))


def bits(x):
    n = _INT.unpack(_STRUCTS[1].pack(x))[0]
    return n if n >= 0 else -0x80000000 - n


_INT = Struct("i")


def nearly_equal(a, b, steps=1):
    """Whether the floats are the same but for `steps` in the last place."""
    for x, y in zip(a, b):
        if x != y and abs(bits(x) - bits(y)) > steps or x != x:
            return False
    return True


def numbers(value, prefix):
    try:
        items = list(value)
    except TypeError:
        raise TypeError(prefix) from None
    out = []
    for i, x in enumerate(items):
        try:
            out.append(float(x))
        except (TypeError, ValueError):
            raise TypeError("%s: sequence index %d expected a number, found '%s' type, "
                            % (prefix, i, type(x).__name__)) from None
    return single(out)


def parse(value, low, high, prefix):
    """The numbers of a sequence whose length is limited."""
    v = value._read()[:] if isinstance(value, Base) and not value._is_matrix else None
    if v is None:
        try:
            n = len(value)
        except TypeError:
            try:
                value = list(value)
            except TypeError:
                raise TypeError(prefix) from None
            n = len(value)
    else:
        n = len(v)
    if n > high or n < low:
        raise ValueError("%s: sequence length is %d, expected %s"
                         % (prefix, n, "%d" % high if low == high else "[%d - %d]" % (low, high)))
    return numbers(value, prefix) if v is None else v


def parse_any(value, low, prefix):
    v = value._read()[:] if isinstance(value, Base) and not value._is_matrix else numbers(value, prefix)
    if len(v) < low:
        raise ValueError("%s: sequence size is %d, expected >= %d" % (prefix, len(v), low))
    return v


def index_error(kind, item):
    return TypeError("%s indices must be integers, not %s" % (kind, type(item).__name__))


class Base:
    """`_v` holds the numbers. `_cb` is what a wrapped one reads them from and writes them to."""
    __slots__ = ("_v", "_cb", "_frozen", "__weakref__")
    _is_matrix = False

    def _read(self):
        if self._cb is not None and not self._cb.read(self):
            raise RuntimeError("%s read, user has become invalid" % type(self).__name__)
        return self._v

    def _edit(self):
        """The numbers, about to be changed."""
        if self._frozen:
            raise TypeError("%s is frozen (immutable)" % type(self).__name__)
        return self._read()

    def _write(self, values=None):
        if values is not None:
            if self._frozen:
                raise TypeError("%s is frozen (immutable)" % type(self).__name__)
            self._v = values
        if self._cb is not None and not self._cb.write(self):
            raise RuntimeError("%s write, user has become invalid" % type(self).__name__)

    def _hashable(self):
        if not self._frozen:
            raise TypeError("%s is not frozen (mutable), call freeze first" % type(self).__name__)
        return self._read()

    def freeze(self):
        if self._cb is not None:
            raise TypeError("Cannot freeze wrapped/owned data")
        self._frozen = True
        return self

    @property
    def is_frozen(self):
        return self._frozen

    @property
    def is_wrapped(self):
        return False

    @property
    def is_valid(self):
        return self._cb is None or bool(self._cb.read(self))

    @property
    def owner(self):
        return None if self._cb is None else getattr(self._cb, "owner", None)

    def __reduce_ex__(self, protocol):
        return type(self), self._pickle()

    def __copy__(self):
        return self.copy()

    def __deepcopy__(self, memo):
        return self.copy()

    def __ne__(self, other):
        r = self.__eq__(other)
        return r if r is NotImplemented else not r

    def __hash__(self):
        h = 0x345678
        v = self._hashable()
        n = len(v)
        mult = 1000003
        for i, x in enumerate(v):
            h = ((h ^ (hash(x) & 0xffffffffffffffff)) * mult) & 0xffffffffffffffff
            mult = (mult + 82520 + 2 * (n - i - 1)) & 0xffffffffffffffff
        h = (h + 97531) & 0xffffffffffffffff
        return h - (1 << 64) if h >> 63 else h


class Row(Base):
    """What is a sequence of numbers: all but the matrix."""
    __slots__ = ()
    _kind = "vector"

    def __len__(self):
        return len(self._v)

    def __iter__(self):
        return iter(self._read()[:])

    def __getitem__(self, i):
        v = self._read()
        if isinstance(i, slice):
            return tuple(v[i])
        try:
            return v[i]
        except IndexError:
            raise IndexError(self._get_error) from None
        except TypeError:
            raise index_error(self._kind, i) from None

    def __setitem__(self, i, x):
        v = self._edit()
        if isinstance(i, slice):
            at = range(len(v))[i]
            new = self._parse_slice(x, len(at))
            for k, y in zip(at, new):
                v[k] = y
        else:
            try:
                y = float(x)
            except (TypeError, ValueError):
                raise TypeError(self._set_type_error) from None
            try:
                v[i] = f32(y)
            except IndexError:
                raise IndexError(self._set_error) from None
            except TypeError:
                raise index_error(self._kind, i) from None
        self._write()

    def _parse_slice(self, x, n):
        return parse(x, n, n, "mathutils.%s[slice] = seq" % type(self).__name__)

    def __buffer__(self, flags):
        v = self._read()
        return memoryview(bytearray(_STRUCTS[len(v)].pack(*v) if len(v) < 17 else Struct("%df" % len(v)).pack(*v))).cast("f")

    def __repr__(self):
        return "%s(%r)" % (type(self).__name__, tuple(self._read()))

    def _pickle(self):
        return (tuple(self._read()),)
