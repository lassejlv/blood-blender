# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/mathutils/mathutils_Quaternion.cc.
from math import acos, floor, isfinite, pi, sqrt

from ._base import Row, bits, compute, f32, nearly_equal, parse, single
from ._vector import Vector, digits, dot, make as vector, names

TAU = 2 * pi


def wrap_angle(a):
    """angle_wrap_rad"""
    half, whole = f32(pi), f32(f32(pi) * 2.0)
    a = f32(f32(a) + half)
    return f32(f32(a - f32(whole * floor(f32(a / whole)))) - half)


def tidy(axis, angle):
    """quat__axis_angle_sanitize"""
    if axis is not None:
        if not all(isfinite(x) for x in axis):
            axis = [1.0, 0.0, 0.0]
        elif all(abs(bits(x)) <= 10 for x in axis):
            axis = [1.0] + axis[1:]
    return axis, angle if angle is None or isfinite(angle) else 0.0


class Quaternion(Row):
    """This object gives access to Quaternions in Blender."""
    __slots__ = ()
    _kind = "quaternion"
    _get_error = "quaternion[attribute]: array index out of range"
    _set_error = "quaternion[attribute] = x: array assignment index out of range"
    _set_type_error = "quaternion[index] = x: assigned value not a number"

    def __new__(cls, *args, **kw):
        if kw:
            raise TypeError("mathutils.Quaternion(): takes no keyword args")
        if not args:
            return make([1.0, 0.0, 0.0, 0.0], cls)
        if len(args) == 1:
            v = parse(args[0], 3, 4, "mathutils.Quaternion()")
            return make(v if len(v) == 4 else compute("expmap_to_quat", v), cls)
        if len(args) > 2:
            raise TypeError("mathutils.Quaternion() takes at most 2 arguments (%d given)" % len(args))
        axis = parse(args[0], 3, 3, "mathutils.Quaternion()")
        try:
            angle = float(args[1])
        except (TypeError, ValueError):
            raise TypeError("mathutils.Quaternion(): angle must be a real number, not '%s'" % type(args[1]).__name__) from None
        return make(compute("axis_angle_to_quat", axis, wrap_angle(angle)), cls)

    def _unit(self):
        """The quaternion with length 1, and the length it had."""
        r = compute("quat_normalize", self._read())
        return r[:4], r[4]

    def identity(self):
        self._edit()
        self._write([1.0, 0.0, 0.0, 0.0])

    def negate(self):
        self._write([-x for x in self._edit()])

    def conjugate(self):
        w, x, y, z = self._edit()
        self._write([w, -x, -y, -z])

    def invert(self):
        self._write(compute("quat_invert", self._edit()))

    def normalize(self):
        self._edit()
        self._write(self._unit()[0])

    def _changed(self, name):
        q = self.copy()
        getattr(q, name)()
        return q

    def conjugated(self):
        return self._changed("conjugate")

    def inverted(self):
        return self._changed("invert")

    def normalized(self):
        return self._changed("normalize")

    def to_euler(self, order="XYZ", like=None, /):
        from ._euler import Euler, make as euler, order_index
        at = order_index(order, "Quaternion.to_euler()")
        if like is not None and not isinstance(like, Euler):
            raise TypeError("expected a Euler or None, not a %s" % type(like).__name__)
        return euler(compute("quat_to_euler", self._unit()[0], at, None if like is None else like._read()), at)

    def to_matrix(self):
        from ._matrix import make as matrix
        return matrix(compute("quat_to_mat3", self._read()), 3, 3)

    def _axis_angle(self):
        r = compute("quat_to_axis_angle", self._unit()[0])
        return tidy(r[:3], r[3])

    def to_axis_angle(self):
        axis, angle = self._axis_angle()
        return vector(axis), angle

    def to_swing_twist(self, axis, /):
        if axis not in ("X", "Y", "Z"):
            raise ValueError("Quaternion.to_swing_twist(): the axis argument must be a string in 'X', 'Y', 'Z'")
        r = compute("quat_swing_twist", self._read(), "XYZ".index(axis))
        return make(r[:4], type(self)), r[4]

    def to_exponential_map(self):
        return vector(compute("quat_to_expmap", self._read()))

    def cross(self, other, /):
        o = parse(other, 4, 4, "Quaternion.cross(other), invalid 'other' arg")
        return make(compute("quat_mul", self._read(), o), type(self))

    def dot(self, other, /):
        a, b = self._read(), parse(other, 4, 4, "Quaternion.dot(other), invalid 'other' arg")
        return dot4(a, b)

    def rotation_difference(self, other, /):
        o = parse(other, 4, 4, "Quaternion.rotation_difference(other), invalid 'other' arg")
        return make(compute("quat_difference", self._read(), o), type(self))

    def slerp(self, other, factor, /):
        o = parse(other, 4, 4, "Quaternion.slerp(other), invalid 'other' arg")
        if not 0.0 <= factor <= 1.0:
            raise ValueError("quat.slerp(): interpolation factor must be between 0.0 and 1.0")
        return make(compute("quat_slerp", self._read(), o, factor), type(self))

    def rotate(self, other, /):
        from ._matrix import any_to_rotation
        self._edit()
        m = any_to_rotation(other, "Quaternion.rotate(value)")
        q, n = self._unit()
        self._write(single([x * n for x in compute("quat_rotate", q, m)]))

    def make_compatible(self, other, /):
        self._edit()
        o = parse(other, 4, 4, "Quaternion.make_compatible(other), invalid 'other' arg")
        q, n = self._unit()
        self._write(single([x * n for x in compute("quat_compatible", q, o)]))

    def copy(self):
        return make(self._read()[:], type(self))

    def __str__(self):
        return "<Quaternion (w=%.4f, x=%.4f, y=%.4f, z=%.4f)>" % tuple(self._read())

    def __eq__(self, other):
        return isinstance(other, Quaternion) and nearly_equal(self._read(), other._read())

    __hash__ = Row.__hash__

    def _pair(self, other, what, sign):
        if not isinstance(self, Quaternion) or not isinstance(other, Quaternion):
            raise TypeError("Quaternion %s: (%s %s %s) invalid type for this operation"
                            % (what, type(self).__name__, sign, type(other).__name__))
        return self._read(), other._read()

    def __add__(self, other):
        a, b = self._pair(other, "addition", "+")
        return make(single([x + y for x, y in zip(a, b)]), type(self))

    def __radd__(self, other):
        Quaternion._pair(other, self, "addition", "+")

    def __sub__(self, other):
        a, b = self._pair(other, "subtraction", "-")
        return make(single([x - y for x, y in zip(a, b)]), type(self))

    def __rsub__(self, other):
        Quaternion._pair(other, self, "subtraction", "-")

    def _product(self, other, swapped=False):
        a = self._read()
        if isinstance(other, Quaternion):
            return single([x * y for x, y in zip(a, other._read())])
        try:
            f = f32(float(other))
        except (TypeError, ValueError):
            raise TypeError("Element-wise multiplication: not supported between '%s' and '%s' types"
                            % (names(other, self) if swapped else names(self, other))) from None
        return single([x * f for x in a])

    def __mul__(self, other):
        return make(self._product(other), type(self))

    def __rmul__(self, other):
        return make(self._product(other, True), type(self))

    def __imul__(self, other):
        self._write(self._product(other))
        return self

    def __matmul__(self, other):
        if isinstance(other, Quaternion):
            return make(compute("quat_mul", self._read(), other._read()), type(self))
        if isinstance(other, Vector):
            v = other._read()
            if len(v) != 3:
                raise ValueError("Vector multiplication: only 3D vector rotations (with quats) currently supported")
            return vector(compute("quat_mul_vector", self._read(), v), type(other))
        raise TypeError("Quaternion multiplication: not supported between '%s' and '%s' types" % names(self, other))

    def __imatmul__(self, other):
        if not isinstance(other, Quaternion):
            raise TypeError("In place quaternion multiplication: not supported between '%s' and '%s' types" % names(self, other))
        self._write(compute("quat_mul", self._read(), other._read()))
        return self

    def __neg__(self):
        return make([-x for x in self._read()], type(self))

    def __pos__(self):
        return self.copy()

    @property
    def magnitude(self):
        q = self._read()
        return f32(sqrt(dot4(q, q)))

    @property
    def angle(self):
        w = self._unit()[0][0]
        a = f32(2.0 * (f32(pi) if w <= -1.0 else 0.0 if w >= 1.0 else f32(acos(w))))
        return tidy(None, a)[1]

    @angle.setter
    def angle(self, value):
        self._edit()
        q, n = self._unit()
        axis = compute("quat_to_axis_angle", q)[:3]
        try:
            angle = f32(float(value))
        except (TypeError, ValueError):
            raise TypeError("Quaternion.angle = value: float expected") from None
        self._turn(axis, f32(wrap_angle(angle)), n)

    @property
    def axis(self):
        return vector(tidy(compute("quat_to_axis_angle", self._unit()[0])[:3], None)[0])

    @axis.setter
    def axis(self, value):
        self._edit()
        q, n = self._unit()
        angle = compute("quat_to_axis_angle", q)[3]
        self._turn(parse(value, 3, 3, "quat.axis = other"), angle, n)

    def _turn(self, axis, angle, length):
        axis, angle = tidy(axis, angle)
        self._write(single([x * length for x in compute("axis_angle_to_quat", axis, angle)]))


def dot4(a, b):
    """dot_qtqt"""
    p = single([x * y for x, y in zip(a, b)])
    return f32(f32(f32(p[0] + p[1]) + p[2]) + p[3])


def make(values, cls=Quaternion):
    self = object.__new__(cls)
    self._v = values
    self._cb = None
    self._frozen = False
    return self


def component(i):
    def get(self):
        return self[i]

    def put(self, x):
        self[i] = x
    return property(get, put)


for _i, _c in enumerate("wxyz"):
    setattr(Quaternion, _c, component(_i))
