# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/mathutils/mathutils_Vector.cc.
from math import sqrt

from . import _base
from ._base import Row, compute, f32, nearly_equal, parse, parse_any, single

EPSILON = f32(0.000001)


def names(a, b):
    return type(a).__name__, type(b).__name__


class Vector(Row):
    """This object gives access to Vectors in Blender."""
    __slots__ = ()
    _get_error = "vector[index]: out of range"
    _set_error = "vector[index] = x: assignment index out of range"
    _set_type_error = "vector[index] = x: assigned value not a number"

    def __new__(cls, *args, **kw):
        if kw:
            raise TypeError("Vector(): takes no keyword args")
        if len(args) > 1:
            raise TypeError("mathutils.Vector(): takes at most 1 argument (%d given)" % len(args))
        self = object.__new__(cls)
        self._cb = None
        self._frozen = False
        self._v = parse_any(args[0], 2, "mathutils.Vector()") if args else [0.0, 0.0, 0.0]
        return self

    @classmethod
    def Fill(cls, size, fill=0.0, /):
        if size < 2:
            raise RuntimeError("Vector(): invalid size")
        return make([f32(fill)] * size, cls)

    @classmethod
    def Range(cls, start, stop=None, step=1, /):
        if stop is None:
            n, start = start, 0
        else:
            if start >= stop:
                raise RuntimeError("Start value is larger than the stop value")
            n = stop - start
            if n % step:
                n += step
            n //= step
        if n < 2:
            raise RuntimeError("Vector(): invalid size")
        return make(single([start + f32(i * step) for i in range(n)]), cls)

    @classmethod
    def Linspace(cls, start, stop, size, /):
        if size < 2:
            raise RuntimeError("Vector.Linspace(): invalid size")
        start = f32(start)
        step = f32(f32(f32(stop) - start) / (size - 1))
        return make([f32(start + f32(i * step)) for i in range(size)], cls)

    @classmethod
    def Repeat(cls, vector, size, /):
        if size < 2:
            raise RuntimeError("Vector.Repeat(): invalid vec_num")
        v = parse_any(vector, 2, "Vector.Repeat(vector, vec_num), invalid 'vector' arg")
        return make([v[i % len(v)] for i in range(size)], cls)

    def _resizable(self, name):
        if self._frozen:
            raise ValueError("Vector.%s(): cannot resize frozen data" % name)
        if self._cb is not None:
            raise ValueError("Vector.%s(): cannot resize owned data" % name)

    def zero(self):
        self._edit()
        self._write([0.0] * len(self._v))

    def negate(self):
        self._write([-x for x in self._edit()])

    def normalize(self):
        v = self._edit()
        n = 3 if len(v) == 4 else len(v)
        self._write(normal(v[:n]) + v[n:])

    def normalized(self):
        v = self.copy()
        v.normalize()
        return v

    def resize(self, size, /):
        self._resizable("resize")
        if not isinstance(size, int):
            raise TypeError("Vector.resize(size): expected size argument to be an integer")
        if size < 2:
            raise RuntimeError("Vector.resize(): invalid size")
        self._v = self._v[:size] + [0.0] * (size - len(self._v))

    def resized(self, size, /):
        if size < 2:
            raise RuntimeError("Vector.resized(): invalid size")
        return make(self._read()[:size] + [0.0] * (size - len(self._v)))

    def resize_2d(self):
        self._resizable("resize_2d")
        self._v = self._v[:2]

    def resize_3d(self):
        self._resizable("resize_3d")
        self._v = (self._v + [0.0])[:3]

    def resize_4d(self):
        self._resizable("resize_4d")
        v = self._v
        self._v = v[:4] if len(v) > 3 else v + ([1.0] if len(v) == 3 else [0.0, 1.0])

    def to_2d(self):
        return make(self._read()[:2], type(self))

    def to_3d(self):
        return make((self._read() + [0.0])[:3], type(self))

    def to_4d(self):
        v = self._read()
        return make(v[:4] if len(v) > 3 else v + ([1.0] if len(v) == 3 else [0.0, 1.0]), type(self))

    def to_tuple(self, precision=-1, /):
        if precision > 22 or precision < -1:
            raise ValueError("Vector.to_tuple(precision): precision must be between -1 and 21")
        v = self._read()
        return tuple(v) if precision < 0 else tuple(digits(x, precision) for x in v)

    def to_track_quat(self, track="Z", up="Y", /):
        from ._quaternion import make as quaternion
        v = self._read()
        if len(v) != 3:
            raise TypeError("Vector.to_track_quat(): only for 3D vectors")
        axes = ("X", "Y", "Z", "-X", "-Y", "-Z")
        if track not in axes:
            raise ValueError("only X, -X, Y, -Y, Z or -Z for track axis")
        if up not in axes[:3]:
            raise ValueError("only X, Y or Z for up axis")
        if track == up:
            raise ValueError("Can't have the same axis for track and up")
        return quaternion(compute("track_quat", [-x for x in v], axes.index(track), axes.index(up)))

    def orthogonal(self):
        v = self._read()
        if len(v) > 3:
            raise TypeError("Vector.orthogonal(): Vector must be 3D or 2D")
        if len(v) == 2:
            return make([-v[1], v[0]], type(self))
        x, y, z = v
        axis = max(range(3), key=lambda i: abs(v[i]))
        if axis == 0:
            r = [-y - z, x, x]
        elif axis == 1:
            r = [y, -x - z, y]
        else:
            r = [z, z, -x - y]
        return make(single(r), type(self))

    def reflect(self, mirror, /):
        v = self._read()
        m = parse(mirror, 2, 4, "Vector.reflect(other), invalid 'other' arg")
        if not 2 <= len(v) <= 4:
            raise ValueError("Vector must be 2D, 3D or 4D")
        deep = len(m) > 2
        r = compute("reflect", [v[0], v[1], v[2] if deep else 0.0], [m[0], m[1], m[2] if deep else 0.0])
        return make((r + [0.0])[:len(v)], type(self))

    def cross(self, other, /):
        v = self._read()
        if len(v) > 3:
            raise ValueError("Vector must be 2D or 3D")
        o = parse(other, len(v), len(v), "Vector.cross(other), invalid 'other' arg")
        if len(v) == 2:
            return f32(f32(v[0] * o[1]) - f32(v[1] * o[0]))
        return make(cross(v, o), type(self))

    def dot(self, other, /):
        v = self._read()
        return dot(v, same_size(v, other, "Vector.dot(other), invalid 'other' arg"))

    def angle(self, other, fallback=_base, /):
        v = self._read()
        if len(v) > 4:
            raise ValueError("Vector must be 2D, 3D or 4D")
        o = parse(other, len(v), len(v), "Vector.angle(other), invalid 'other' arg")
        n = min(len(v), 3)
        a, b, d = square(v[:n]), square(o[:n]), sum(x * y for x, y in zip(v[:n], o[:n]))
        if not a or not b:
            if fallback is _base:
                raise ValueError("Vector.angle(other): zero length vectors have no valid angle")
            return fallback
        from math import acos, pi
        c = f32(d / (sqrt(a) * sqrt(b)))
        return f32(pi) if c <= -1.0 else 0.0 if c >= 1.0 else f32(acos(c))

    def angle_signed(self, other, fallback=_base, /):
        v = self._read()
        o = parse(other, 2, 2, "Vector.angle_signed(other), invalid 'other' arg")
        if len(v) != 2:
            raise ValueError("Vector must be 2D")
        if not any(v) or not any(o):
            if fallback is _base:
                raise ValueError("Vector.angle_signed(other): zero length vectors have no valid angle")
            return fallback
        from math import atan2
        return f32(atan2(f32(f32(v[1] * o[0]) - f32(v[0] * o[1])), f32(f32(v[0] * o[0]) + f32(v[1] * o[1]))))

    def rotation_difference(self, other, /):
        from ._quaternion import make as quaternion
        v = self._read()
        if not 3 <= len(v) <= 4:
            raise ValueError("vec.difference(value): expects both vectors to be size 3 or 4")
        o = parse(other, 3, 4, "Vector.difference(other), invalid 'other' arg")
        return quaternion(compute("vectors_to_quat", v[:3], o[:3]))

    def project(self, other, /):
        v = self._read()
        o = same_size(v, other, "Vector.project(other), invalid 'other' arg")
        a = sum(f32(x * y) for x, y in zip(v, o))
        b = sum(f32(y * y) for y in o)
        f = f32(a / b) if b else float("nan")
        return make(single([y * f for y in o]), type(self))

    def lerp(self, other, factor, /):
        v = self._read()
        o = same_size(v, other, "Vector.lerp(other), invalid 'other' arg")
        f = f32(factor)
        g = f32(1.0 - f)
        return make(single([f32(g * x) + f32(f * y) for x, y in zip(v, o)]), type(self))

    def slerp(self, other, factor, fallback=_base, /):
        v = self._read()
        n = len(v)
        if n > 3:
            raise ValueError("Vector must be 2D or 3D")
        o = parse(other, n, n, "Vector.slerp(other), invalid 'other' arg")
        r = compute("vector_slerp", v, o, factor)
        if len(r) != n:
            if fallback is _base:
                raise ValueError("Vector.slerp(): zero length vectors unsupported" if not r else
                                 "Vector.slerp(): opposite vectors unsupported")
            return fallback
        return make(r, type(self))

    def rotate(self, other, /):
        from ._matrix import Matrix, any_to_rotation
        v = self._edit()
        if len(v) == 2:
            if not isinstance(other, Matrix):
                raise TypeError("expected a mathutils.Matrix, not a %s" % type(other).__name__)
            if len(other.row) != 2 or len(other.col) != 2:
                raise ValueError("matrix must be 2x2")
            m = other._read()
            a, b = normal(m[:2]), normal(m[2:])
            self._write(single([f32(a[0] * v[0]) + f32(b[0] * v[1]), f32(a[1] * v[0]) + f32(b[1] * v[1])]))
        else:
            m = any_to_rotation(other, "Vector.rotate(value)")
            x, y, z = v[:3]
            self._write([f32(f32(f32(x * m[i]) + f32(y * m[3 + i])) + f32(m[6 + i] * z)) for i in range(3)] + v[3:])

    def copy(self):
        return make(self._read()[:], type(self))

    def __str__(self):
        return "<Vector (%s)>" % ", ".join("%.4f" % x for x in self._read())

    def _parse_slice(self, x, n):
        v = parse_any(x, n, "vector[slice] = seq")
        if len(v) != n:
            raise ValueError("vector[slice] = seq: sequence size is %d, expected %d" % (len(v), n))
        return v

    # Comparing

    def _compare(self, other):
        """The squared lengths, or nothing when the two cannot be compared."""
        if not isinstance(other, Vector):
            return None
        a, b = self._read(), other._read()
        return (square(a), square(b)) if len(a) == len(b) else None

    def __eq__(self, other):
        if not isinstance(other, Vector):
            return False
        a, b = self._read(), other._read()
        return len(a) == len(b) and nearly_equal(a, b)

    def __ne__(self, other):
        return not self.__eq__(other)

    __hash__ = Row.__hash__

    def __lt__(self, other):
        c = self._compare(other)
        return c is not None and c[0] < c[1]

    def __gt__(self, other):
        c = self._compare(other)
        return c is not None and c[0] > c[1]

    def __le__(self, other):
        c = self._compare(other)
        return c is not None and (c[0] < c[1] or abs(c[0] - c[1]) < EPSILON)

    def __ge__(self, other):
        c = self._compare(other)
        return c is not None and (c[0] > c[1] or abs(c[0] - c[1]) < EPSILON)

    # Calculating

    def _pair(self, other, what, sign):
        if not isinstance(self, Vector) or not isinstance(other, Vector):
            raise AttributeError("Vector %s: (%s %s %s) invalid type for this operation"
                                 % (what, type(self).__name__, sign, type(other).__name__))
        a, b = self._read(), other._read()
        if len(a) != len(b):
            raise AttributeError("Vector %s: vectors must have the same dimensions for this operation" % what)
        return a, b

    def __add__(self, other):
        a, b = self._pair(other, "addition", "+")
        return make(single([x + y for x, y in zip(a, b)]), type(self))

    def __radd__(self, other):
        Vector._pair(other, self, "addition", "+")

    def __iadd__(self, other):
        a, b = self._pair(other, "addition", "+=")
        self._write(single([x + y for x, y in zip(a, b)]))
        return self

    def __sub__(self, other):
        a, b = self._pair(other, "subtraction", "-")
        return make(single([x - y for x, y in zip(a, b)]), type(self))

    def __rsub__(self, other):
        Vector._pair(other, self, "subtraction", "-")

    def __isub__(self, other):
        a, b = self._pair(other, "subtraction", "-=")
        self._write(single([x - y for x, y in zip(a, b)]))
        return self

    def _product(self, other, prefix):
        v = self._read()
        if isinstance(other, Vector):
            o = other._read()
            if len(v) != len(o):
                raise ValueError("Vector multiplication: vectors must have the same dimensions for this operation")
            return single([x * y for x, y in zip(v, o)])
        try:
            f = f32(float(other)) if not isinstance(other, str) else None
        except (TypeError, ValueError):
            f = None
        if f is None:
            raise TypeError("%s multiplication: not supported between '%s' and '%s' types" % ((prefix,) + names(self, other)))
        return single([x * f for x in v])

    def __mul__(self, other):
        return make(self._product(other, "Element-wise"), type(self))

    def __rmul__(self, other):
        try:
            f = f32(float(other))
        except (TypeError, ValueError):
            raise TypeError("Element-wise multiplication: not supported between '%s' and '%s' types" % names(other, self)) from None
        return make(single([x * f for x in self._read()]), type(self))

    def __imul__(self, other):
        self._write(self._product(other, "In place element-wise"))
        return self

    def __matmul__(self, other):
        from ._matrix import Matrix
        v = self._read()
        if isinstance(other, Vector):
            o = other._read()
            if len(v) != len(o):
                raise ValueError("Vector multiplication: vectors must have the same dimensions for this operation")
            return dot(v, o)
        if isinstance(other, Matrix):
            m, rows, cols = other._read(), other._rows, other._cols
            wide = rows == 4 and len(v) == 3
            if rows != len(v):
                if not wide:
                    raise ValueError("vector * matrix: matrix column size and the vector size must be the same")
                v = v + [1.0]
            r = single([sum(f32(m[c * rows + i] * v[i]) for i in range(rows)) for c in range(cols)])
            return make(r[:3] if wide else r, type(self))
        raise TypeError("Vector multiplication: not supported between '%s' and '%s' types" % names(self, other))

    def __imatmul__(self, other):
        raise TypeError("In place vector multiplication: not supported between '%s' and '%s' types" % names(self, other))

    def _divided(self, other):
        try:
            f = f32(float(other))
        except (TypeError, ValueError):
            raise TypeError("Vector division: Vector must be divided by a float") from None
        if f == 0.0:
            raise ZeroDivisionError("Vector division: divide by zero error")
        f = f32(1.0 / f)
        return single([x * f for x in self._read()])

    def __truediv__(self, other):
        return make(self._divided(other), type(self))

    def __rtruediv__(self, other):
        raise TypeError("Vector division: Vector must be divided by a float")

    def __itruediv__(self, other):
        self._write(self._divided(other))
        return self

    def __neg__(self):
        return make([-x for x in self._read()], type(self))

    def __pos__(self):
        return self.copy()

    @property
    def length(self):
        v = self._read()
        return sqrt(dot(v, v))

    @length.setter
    def length(self, value):
        v = self._edit()
        try:
            value = float(value)
        except (TypeError, ValueError):
            raise TypeError("length must be set to a number") from None
        if value < 0.0:
            raise ValueError("cannot set a vectors length to a negative value")
        if value == 0.0:
            self._write([0.0] * len(v))
            return
        d = dot(v, v)
        if not d:
            return
        d = sqrt(d)
        if d == value:
            return
        f = f32(1.0 / (d / value))
        self._write(single([x * f for x in v]))

    magnitude = length

    @property
    def length_squared(self):
        v = self._read()
        return dot(v, v)


def make(values, cls=Vector):
    """A vector of numbers that are 32-bit floats already."""
    self = object.__new__(cls)
    self._v = values
    self._cb = None
    self._frozen = False
    return self


def wrap(size, callback, cls=Vector):
    """A vector that reads its numbers from somewhere else each time, and writes them back."""
    self = make([0.0] * size, cls)
    self._cb = callback
    return self


def dot(a, b):
    """dot_vn_vn: the products are rounded to 32 bits, the sum is not."""
    r = 0.0
    for x in reversed(single([x * y for x, y in zip(a, b)])):
        r += x
    return r


def square(v):
    """len_squared_vn"""
    r = 0.0
    for x in reversed(v):
        r += x * x
    return r


def cross(a, b):
    return single([f32(a[1] * b[2]) - f32(a[2] * b[1]), f32(a[2] * b[0]) - f32(a[0] * b[2]), f32(a[0] * b[1]) - f32(a[1] * b[0])])


def normal(v):
    """normalize_vn"""
    d = square(v)
    if d > 1.0e-35:
        f = f32(1.0 / f32(sqrt(d)))
        return single([x * f for x in v])
    return [0.0] * len(v)


def digits(x, n):
    """double_round"""
    p = 10.0 ** n
    y = x * p
    from math import floor, isfinite
    if not isfinite(y):
        return x
    z = float(floor(y + 0.5)) if y >= 0 else -float(floor(-y + 0.5))
    if abs(y - z) == 0.5:
        z = 2.0 * round(y / 2.0)
    return z / p


def same_size(v, other, prefix):
    # Blender reads as many as there are, at least the size.
    o = parse_any(other, len(v), prefix)
    return o[:len(v)]


def _axis(i, name):
    def get(self):
        v = self._read()
        if i >= len(v):
            raise AttributeError("Vector.%s: unavailable on %dd vector" % (name, len(v)))
        return v[i]

    def put(self, x):
        v = self._edit()
        try:
            x = float(x)
        except (TypeError, ValueError):
            raise TypeError("vector[index] = x: assigned value not a number") from None
        if i >= len(v):
            raise AttributeError("Vector.%s = x: unavailable on %dd vector" % (name, len(v)))
        v[i] = f32(x)
        self._write()
    return property(get, put)


def _swizzle(at):
    def get(self):
        v = self._read()
        if max(at) >= len(v):
            raise AttributeError("Vector swizzle: specified axis not present")
        return make([v[i] for i in at], type(self))

    def put(self, value):
        v = self._edit()
        if max(at) >= len(v):
            raise AttributeError("Vector swizzle: specified axis not present")
        if isinstance(value, (int, float)):
            new = [f32(value)] * len(at)
        else:
            new = parse(value, 2, 4, "Vector.**** = swizzle assignment")
            if len(new) != len(at):
                raise AttributeError("Vector swizzle: size does not match swizzle")
        for i, x in zip(at, new):
            v[i] = x
        self._write()
    return property(get, put)


def _attributes():
    from itertools import product
    for i, c in enumerate("xyzw"):
        setattr(Vector, c, _axis(i, c))
    for n in (2, 3, 4):
        for at in product(range(4), repeat=n):
            setattr(Vector, "".join("xyzw"[i] for i in at), _swizzle(at))


_attributes()
