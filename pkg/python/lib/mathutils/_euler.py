# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/mathutils/mathutils_Euler.cc.
from ._base import Row, compute, nearly_equal, parse
from ._quaternion import component

ORDERS = ("XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX")


def order_index(order, prefix):
    if not isinstance(order, str):
        raise TypeError("%s: expected a string, not %s" % (prefix, type(order).__name__))
    if order not in ORDERS:
        raise ValueError("%s: invalid euler order '%s'" % (prefix, order))
    return ORDERS.index(order)


class Euler(Row):
    """This object gives access to Eulers in Blender."""
    __slots__ = ("_order",)
    _kind = "euler"
    _get_error = "euler[attribute]: array index out of range"
    _set_error = "euler[attribute] = x: array assignment index out of range"
    _set_type_error = "euler[attribute] = x: assigned value not a number"

    def __new__(cls, *args, **kw):
        if kw:
            raise TypeError("mathutils.Euler(): takes no keyword args")
        if len(args) > 2:
            raise TypeError("mathutils.Euler(): takes at most 2 arguments (%d given)" % len(args))
        order = order_index(args[1], "mathutils.Euler()") if len(args) == 2 else 0
        return make(parse(args[0], 3, 3, "mathutils.Euler()") if args else [0.0] * 3, order, cls)

    @property
    def order(self):
        self._read()
        return ORDERS[self._order]

    @order.setter
    def order(self, value):
        self._edit()
        self._order = order_index(value, "euler.order")
        self._write()

    def zero(self):
        self._edit()
        self._write([0.0, 0.0, 0.0])

    def to_matrix(self):
        from ._matrix import make as matrix
        return matrix(compute("euler_to_mat3", self._read(), self._order), 3, 3)

    def to_quaternion(self):
        from ._quaternion import make as quaternion
        return quaternion(compute("euler_to_quat", self._read(), self._order))

    def rotate_axis(self, axis, angle, /):
        if not isinstance(axis, str) or len(axis) != 1 or not isinstance(angle, (int, float)):
            raise TypeError("Euler.rotate_axis(): expected an axis 'X', 'Y', 'Z' and an angle (float)")
        if axis not in "XYZ":
            raise ValueError("Euler.rotate_axis(): expected axis to be 'X', 'Y' or 'Z'")
        self._write(compute("euler_rotate_axis", self._edit(), self._order, "XYZ".index(axis), angle))

    def rotate(self, other, /):
        from ._matrix import any_to_rotation
        m = any_to_rotation(other, "euler.rotate(value)")
        self._write(compute("euler_rotate", self._edit(), self._order, m))

    def make_compatible(self, other, /):
        o = parse(other, 3, 3, "euler.make_compatible(other), invalid 'other' arg")
        self._write(compute("euler_compatible", self._edit(), o))

    def copy(self):
        return make(self._read()[:], self._order, type(self))

    def __repr__(self):
        return "Euler(%r, '%s')" % (tuple(self._read()), ORDERS[self._order])

    def __str__(self):
        return "<Euler (x=%.4f, y=%.4f, z=%.4f), order='%s'>" % (*self._read(), ORDERS[self._order])

    def _pickle(self):
        return tuple(self._read()), ORDERS[self._order]

    def __eq__(self, other):
        return isinstance(other, Euler) and self._order == other._order and nearly_equal(self._read(), other._read())

    __hash__ = Row.__hash__


def make(values, order=0, cls=Euler):
    self = object.__new__(cls)
    self._v = values
    self._cb = None
    self._frozen = False
    self._order = order
    return self


for _i, _c in enumerate("xyz"):
    setattr(Euler, _c, component(_i))
