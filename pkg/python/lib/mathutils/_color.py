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


#: From each space to scene linear (Rec.709), column after column, as Blender 5.3.1 has them with its own colour
#: configuration: the colours it answers for pure red, green and blue.
TO_LINEAR = {
    "xyz_d65": (3.2409704, -0.9692435, 0.05562988, -1.5373846, 1.875967, -0.2039765, -0.49861145, 0.041554697, 1.0569712),
    "aces": (2.5216863, -0.27647993, -0.015378057, -1.1341311, 1.372719, -0.15297537, -0.38755524, -0.09623911, 1.1683536),
    "acescg": (1.7050527, -0.13025726, -0.024003495, -0.6217902, 1.1408036, -0.12896872, -0.083257705, -0.010549121, 1.1529725),
    "rec709_linear": (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0),
    "rec2020_linear": (1.660491, -0.12455053, -0.018150806, -0.58764213, 1.1328999, -0.100578666, -0.072850615, -0.008349759, 1.1187294),
}
FROM_LINEAR = {
    "xyz_d65": (0.41239086, 0.21263908, 0.01933082, 0.3575848, 0.7151691, 0.119194634, 0.18048124, 0.072192736, 0.95053244),
    "aces": (0.439633, 0.08977646, 0.017541168, 0.38298875, 0.81343955, 0.111546576, 0.17737831, 0.09678409, 0.87091225),
    "acescg": (0.61309683, 0.0701942, 0.02061569, 0.3395221, 0.916355, 0.1095697, 0.047379013, 0.013453008, 0.8698146),
    "rec709_linear": (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0),
    "rec2020_linear": (0.627404, 0.06909734, 0.016391458, 0.3292837, 0.91954064, 0.08801318, 0.043313608, 0.011362646, 0.8955955),
}


def _space(name):
    space = name.replace("from_", "").replace("scene_linear_to_", "").replace("_to_scene_linear", "")
    into = name.startswith("from_scene_linear")

    def convert(self):
        c = self._read()
        if space == "srgb":
            return make(compute("linear_to_srgb" if into else "srgb_to_linear", c), type(self))
        m = (FROM_LINEAR if into else TO_LINEAR)[space]
        return make(single([c[0] * m[i] + c[1] * m[3 + i] + c[2] * m[6 + i] for i in range(3)]), type(self))
    convert.__name__ = name
    return convert


for _i, _c in enumerate("rgb"):
    setattr(Color, _c, component(_i))
for _i, _c in enumerate("hsv"):
    setattr(Color, _c, _hsv(_i))
for _c in ("srgb", "xyz_d65", "aces", "acescg", "rec709_linear", "rec2020_linear"):
    for _n in ("from_scene_linear_to_" + _c, "from_" + _c + "_to_scene_linear"):
        setattr(Color, _n, _space(_n))
