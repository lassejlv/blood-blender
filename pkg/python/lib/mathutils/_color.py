# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/mathutils/mathutils_Color.cc.
from ._base import Row, compute, f32, nearly_equal, parse, single
from ._quaternion import component


class Color(Row):
    """This object gives access to Colors in Blender."""
    __slots__ = ()
    _kind = "color"
    _get_error = "color[item]: array index out of range"
    _set_error = "color[item] = x: array assignment index out of range"
    _set_type_error = "color[item] = x: assigned value not a number"

    def __new__(cls, *args, **kw):
        if kw:
            raise TypeError("mathutils.Color(): takes no keyword args")
        if len(args) > 1:
            raise TypeError("mathutils.Color(): takes at most 1 argument (%d given)" % len(args))
        return make(parse(args[0], 3, 3, "mathutils.Color()") if args else [0.0] * 3, cls)

    def copy(self):
        return make(self._read()[:], type(self))

    def __str__(self):
        return "<Color (r=%.4f, g=%.4f, b=%.4f)>" % tuple(self._read())

    def __eq__(self, other):
        return isinstance(other, Color) and nearly_equal(self._read(), other._read())

    __hash__ = Row.__hash__

    def _pair(self, other, what, sign):
        if not isinstance(self, Color) or not isinstance(other, Color):
            raise TypeError("Color %s: (%s %s %s) invalid type for this operation"
                            % (what, type(self).__name__, sign, type(other).__name__))
        return self._read(), other._read()

    def __add__(self, other):
        a, b = self._pair(other, "addition", "+")
        return make(single([x + y for x, y in zip(a, b)]), type(self))

    def __radd__(self, other):
        Color._pair(other, self, "addition", "+")

    def __iadd__(self, other):
        a, b = self._pair(other, "addition", "+=")
        self._write(single([x + y for x, y in zip(a, b)]))
        return self

    def __sub__(self, other):
        a, b = self._pair(other, "subtraction", "-")
        return make(single([x - y for x, y in zip(a, b)]), type(self))

    def __rsub__(self, other):
        Color._pair(other, self, "subtraction", "-")

    def __isub__(self, other):
        a, b = self._pair(other, "subtraction", "-=")
        self._write(single([x - y for x, y in zip(a, b)]))
        return self

    def _factor(self, other, a, b):
        try:
            if isinstance(other, Color):
                raise TypeError
            return f32(float(other))
        except (TypeError, ValueError):
            raise TypeError("Color multiplication: not supported between '%s' and '%s' types"
                            % (type(a).__name__, type(b).__name__)) from None

    def _times(self, f):
        return single([x * f for x in self._read()])

    def __mul__(self, other):
        return make(self._times(self._factor(other, self, other)), type(self))

    def __rmul__(self, other):
        return make(self._times(self._factor(other, other, self)), type(self))

    def __imul__(self, other):
        try:
            f = f32(float(other))
        except (TypeError, ValueError):
            raise TypeError("Color multiplication: (%s *= %s) invalid type for this operation"
                            % (type(self).__name__, type(other).__name__)) from None
        self._write(self._times(f))
        return self

    def __truediv__(self, other):
        f = self._factor(other, self, other)
        if f == 0.0:
            raise ZeroDivisionError("Color division: divide by zero error")
        return make(self._times(f32(1.0 / f)), type(self))

    def __rtruediv__(self, other):
        raise TypeError("Color division not supported in this order")

    def __itruediv__(self, other):
        try:
            f = f32(float(other))
        except (TypeError, ValueError):
            raise TypeError("Color division: (%s /= %s) invalid type for this operation"
                            % (type(self).__name__, type(other).__name__)) from None
        if f == 0.0:
            raise ZeroDivisionError("Color division: divide by zero error")
        self._write(self._times(f32(1.0 / f)))
        return self

    def __neg__(self):
        return make([-x for x in self._read()], type(self))

    def __pos__(self):
        return self.copy()

    @property
    def hsv(self):
        return tuple(compute("rgb_to_hsv", self._read()))

    @hsv.setter
    def hsv(self, value):
        v = parse(value, 3, 3, "mathutils.Color.hsv = value")
        self._edit()
        self._write(compute("hsv_to_rgb", [min(max(x, 0.0), 1.0) for x in v]))


def make(values, cls=Color):
    self = object.__new__(cls)
    self._v = values
    self._cb = None
    self._frozen = False
    return self


def _hsv(i):
    def get(self):
        return self.hsv[i]

    def put(self, x):
        try:
            x = f32(float(x))
        except (TypeError, ValueError):
            raise TypeError("color.h/s/v = value: assigned value not a number") from None
        v = compute("rgb_to_hsv", self._edit())
        v[i] = min(max(x, 0.0), 1.0)
        self._write(compute("hsv_to_rgb", v))
    return property(get, put)


def _space(name):
    def convert(self):
        return make(compute("color_space", name, self._read()), type(self))
    convert.__name__ = name
    return convert


for _i, _c in enumerate("rgb"):
    setattr(Color, _c, component(_i))
for _i, _c in enumerate("hsv"):
    setattr(Color, _c, _hsv(_i))
for _c in ("srgb", "xyz_d65", "aces", "acescg", "rec709_linear", "rec2020_linear"):
    for _n in ("from_scene_linear_to_" + _c, "from_" + _c + "_to_scene_linear"):
        setattr(Color, _n, _space(_n))
