# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/mathutils/mathutils_Matrix.cc.
from math import cos, sin, sqrt

from ._base import Base, compute, f32, index_error, nearly_equal, parse, single
from ._euler import Euler, make as euler, order_index
from ._quaternion import Quaternion, make as quaternion, wrap_angle
from ._vector import Vector, make as vector, names, wrap


class Matrix(Base):
    """This object gives access to Matrices in Blender, supporting square and rectangular matrices
    from 2x2 up to 4x4."""
    # The numbers are stored column after column.
    __slots__ = ("_rows", "_cols")
    _is_matrix = True

    def __new__(cls, *args, **kw):
        if kw:
            raise TypeError("Matrix(): takes no keyword args")
        if not args:
            return identity(4, 4, cls)
        if len(args) == 1:
            try:
                rows = list(args[0])
                sizes = len(rows), len(rows[0])
            except (TypeError, IndexError):
                sizes = 0, 0
            if 2 <= sizes[0] <= 4 and 2 <= sizes[1] <= 4:
                self = identity(*sizes, cls)
                try:
                    self[:] = rows
                    return self
                except (TypeError, ValueError):
                    pass
        raise TypeError("mathutils.Matrix(): expects no args or a single arg containing 2-4 numeric sequences")

    @classmethod
    def Identity(cls, size, /):
        if not 2 <= size <= 4:
            raise RuntimeError("Matrix.Identity(): size must be between 2 and 4")
        return identity(size, size, cls)

    @classmethod
    def Rotation(cls, angle, size, axis=None, /):
        name = None
        if isinstance(axis, str):
            if axis not in ("X", "Y", "Z"):
                raise ValueError("Matrix.Rotation(): 3rd argument axis value must be a 3D vector or a string in 'X', 'Y', 'Z'")
            name, axis = axis, None
        angle = wrap_angle(float(angle))
        if size not in (2, 3, 4):
            raise ValueError("Matrix.Rotation(): can only return a 2x2 3x3 or 4x4 matrix")
        if size == 2 and axis is not None:
            raise ValueError("Matrix.Rotation(): cannot create a 2x2 rotation matrix around arbitrary axis")
        if size != 2 and name is None and axis is None:
            raise ValueError("Matrix.Rotation(): axis of rotation for 3d and 4d matrices is required")
        angle = f32(angle)
        if axis is not None:
            m = compute("axis_angle_to_mat3", parse(axis, 3, 3, "Matrix.Rotation(angle, size, axis), invalid 'axis' arg"), angle)
        else:
            c, s = f32(cos(angle)), f32(sin(angle))
            if size == 2:
                return make([c, s, -s, c], 2, 2, cls)
            m = {"X": [1.0, 0.0, 0.0, 0.0, c, s, 0.0, -s, c], "Y": [c, 0.0, -s, 0.0, 1.0, 0.0, s, 0.0, c],
                 "Z": [c, s, 0.0, -s, c, 0.0, 0.0, 0.0, 1.0]}[name]
        return grown(m, size, cls)

    @classmethod
    def Translation(cls, vector, /):
        v = parse(vector, 3, 4, "mathutils.Matrix.Translation(vector), invalid vector arg")
        self = identity(4, 4, cls)
        self._v[12:12 + len(v)] = v
        return self

    @classmethod
    def Diagonal(cls, vector, /):
        v = parse(vector, 2, 4, "mathutils.Matrix.Diagonal(vector), invalid vector arg")
        n = len(v)
        return make([v[c] if c == r else 0.0 for c in range(n) for r in range(n)], n, n, cls)

    @classmethod
    def Scale(cls, factor, size, axis=None, /):
        if size not in (2, 3, 4):
            raise ValueError("Matrix.Scale(): can only return a 2x2 3x3 or 4x4 matrix")
        n = min(size, 3)
        f = f32(factor)
        if axis is None:
            return grown([f if c == r else 0.0 for c in range(n) for r in range(n)], size, cls)
        v = unit(parse(axis, n, n, "Matrix.Scale(factor, size, axis), invalid 'axis' arg"))
        g = f32(f - 1.0)
        return grown(single([(c == r) + f32(g * f32(v[c] * v[r])) for c in range(n) for r in range(n)]), size, cls)

    @classmethod
    def OrthoProjection(cls, axis, size, /):
        if size not in (2, 3, 4):
            raise ValueError("Matrix.OrthoProjection(): can only return a 2x2 3x3 or 4x4 matrix")
        n = min(size, 3)
        if isinstance(axis, str):
            known = ("X", "Y") if size == 2 else ("XY", "XZ", "YZ")
            if axis not in known:
                raise ValueError("Matrix.OrthoProjection(): unknown plane, expected: %s, not '%s'" % (", ".join(known), axis))
            return grown([float(c == r and "XYZ"[c] in axis) for c in range(n) for r in range(n)], size, cls)
        v = unit(parse(axis, n, n, "Matrix.OrthoProjection(axis, size), invalid 'axis' arg"))
        return grown(single([(1.0 if c == r else -0.0) - f32(v[c] * v[r]) for c in range(n) for r in range(n)]), size, cls)

    @classmethod
    def Shear(cls, plane, size, factor, /):
        if size not in (2, 3, 4):
            raise ValueError("Matrix.Shear(): can only return a 2x2 3x3 or 4x4 matrix")
        if size == 2:
            try:
                f = f32(float(factor))
            except (TypeError, ValueError):
                raise TypeError("Matrix.Shear(): the factor to be a float") from None
            m = [1.0, 0.0, 0.0, 1.0]
            if plane not in ("X", "Y"):
                raise ValueError("Matrix.Shear(): expected: X, Y or wrong matrix size for shearing plane")
            m[2 if plane == "X" else 1] = f
            return make(m, 2, 2, cls)
        f = parse(factor, 2, 2, "Matrix.Shear()")
        m = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
        if plane not in ("XY", "XZ", "YZ"):
            raise ValueError("Matrix.Shear(): expected: X, Y, XY, XZ, YZ")
        a, b = {"XY": (6, 7), "XZ": (3, 5), "YZ": (1, 2)}[plane]
        m[a], m[b] = f
        return grown(m, size, cls)

    @classmethod
    def LocRotScale(cls, location, rotation, scale, /):
        loc = [0.0] * 3 if location is None else parse(location, 3, 3, "Matrix.LocRotScale(), invalid location argument")
        if rotation is None:
            m = identity(3, 3)._v
        elif isinstance(rotation, Quaternion):
            m = compute("quat_to_mat3", rotation._read())
        elif isinstance(rotation, Euler):
            m = compute("euler_to_mat3", rotation._read(), rotation._order)
        elif isinstance(rotation, Matrix):
            m = rotation._read()[:]
            if rotation._rows != 3 or rotation._cols != 3:
                raise ValueError("Matrix.LocRotScale(): inappropriate rotation matrix size - expects 3x3 matrix")
        else:
            raise ValueError("Matrix.LocRotScale(): rotation argument must be Matrix, Quaternion, Euler or None")
        if scale is not None:
            s = parse(scale, 3, 3, "Matrix.LocRotScale(), invalid scale argument")
            m = single([m[i] * s[i // 3] for i in range(9)])
        self = grown(m, 4, cls)
        self._v[12:15] = loc
        return self

    # Shape

    def _square(self, text):
        if self._rows != self._cols:
            raise ValueError(text)

    def __len__(self):
        return self._rows

    def _row(self, i):
        return wrap(self._cols, Part(self, i, self._rows, self._cols))

    def _col(self, i):
        return wrap(self._rows, Part(self, i * self._rows, 1, self._rows))

    def __getitem__(self, i):
        if isinstance(i, slice):
            return tuple(self._row(k) for k in range(self._rows)[i])
        try:
            i = range(self._rows)[i]
        except IndexError:
            raise IndexError("matrix[attribute]: array index out of range") from None
        except TypeError:
            raise index_error("matrix", i) from None
        self._read()
        return self._row(i)

    def __setitem__(self, i, value):
        m = self._edit()
        rows, cols = self._rows, self._cols
        if isinstance(i, slice):
            at = range(rows)[i]
            try:
                items = list(value)
            except TypeError:
                raise TypeError("matrix[slice] = value") from None
            if len(items) != len(at):
                raise ValueError("matrix[slice] = value: sequence size is %d, expected %d" % (len(items), len(at)))
            new = [parse(x, cols, cols, "matrix[slice] = value assignment") for x in items]
        else:
            try:
                at = [range(rows)[i]]
            except IndexError:
                raise IndexError("matrix[attribute] = x: bad row") from None
            except TypeError:
                raise index_error("matrix", i) from None
            new = [parse(value, cols, cols, "matrix[i] = value assignment")]
        for r, row in zip(at, new):
            m[r::rows] = row
        self._write()

    @property
    def row(self):
        return Access(self, True)

    @property
    def col(self):
        return Access(self, False)

    def _tuples(self):
        m = self._read()
        return [tuple(m[r::self._rows]) for r in range(self._rows)]

    def _pickle(self):
        return (tuple(self._tuples()),)

    def __repr__(self):
        return "Matrix((%s))" % ",\n        ".join(repr(r) for r in self._tuples())

    def __str__(self):
        text = [["%.4f" % x for x in r] for r in self._tuples()]
        wide = [max(len(r[c]) for r in text) for c in range(self._cols)]
        return "<Matrix %dx%d (%s)>" % (self._rows, self._cols, ")\n            (".join(
            ", ".join(x.rjust(w) for x, w in zip(r, wide)) for r in text))

    def __buffer__(self, flags):
        from struct import pack
        v = [x for r in self._tuples() for x in r]
        return memoryview(bytearray(pack("%df" % len(v), *v))).cast("f", (self._rows, self._cols))

    # Changing

    def zero(self):
        self._edit()
        self._write([0.0] * len(self._v))

    def identity(self):
        self._edit()
        self._square("Matrix.identity(): only square matrices are supported")
        self._write(identity(self._rows, self._cols)._v)

    def transpose(self):
        m = self._edit()
        self._square("Matrix.transpose(d): only square matrices are supported")
        n = self._rows
        self._write([m[r * n + c] for c in range(n) for r in range(n)])

    def normalize(self):
        self._edit()
        self._square("Matrix.normalize(): only square matrices are supported")
        if self._rows == 2:
            raise ValueError("Matrix.normalize(): can only use a 3x3 or 4x4 matrix")
        self._write(compute("mat_normalize", self._v, self._rows))

    def _inverse(self, args, kind):
        self._square("Matrix.invert(ed): only square matrices are supported")
        if len(args) > 1:
            raise ValueError("Matrix.invert(ed): takes at most one argument")
        if kind and args and args[0] is not None:
            if not isinstance(args[0], Matrix):
                raise TypeError("Matrix.invert: expects a matrix argument or nothing")
            if (args[0]._rows, args[0]._cols) != (self._rows, self._cols):
                raise TypeError("Matrix.invert: matrix argument has different dimensions")
        return compute("mat_invert", self._read(), self._rows)

    def invert(self, *args):
        self._edit()
        m = self._inverse(args, True)
        if not m:
            if not args or args[0] is None:
                raise ValueError("Matrix.invert(ed): matrix does not have an inverse")
            m = args[0]._read()[:]
        self._write(m)

    def inverted(self, *args):
        m = self._inverse(args, False)
        if m:
            return make(m, self._rows, self._cols, type(self))
        if not args or args[0] is None:
            raise ValueError("Matrix.invert(ed): matrix does not have an inverse")
        return args[0]

    def invert_safe(self):
        self._edit()
        self._square("Matrix.invert(ed): only square matrices are supported")
        self._write(compute("mat_invert_safe", self._v, self._rows))

    def inverted_safe(self):
        m = self.copy()
        m.invert_safe()
        return m

    def adjugate(self):
        self._edit()
        self._square("Matrix.adjugate(d): only square matrices are supported")
        self._write(compute("mat_adjugate", self._v, self._rows))

    def adjugated(self):
        m = self.copy()
        m.adjugate()
        return m

    def transposed(self):
        m = self.copy()
        m.transpose()
        return m

    def normalized(self):
        m = self.copy()
        m.normalize()
        return m

    def rotate(self, other, /):
        self._edit()
        o = any_to_rotation(other, "matrix.rotate(value)")
        if self._rows != 3 or self._cols != 3:
            raise ValueError("Matrix.rotate(): must have 3x3 dimensions")
        self._write(times3(o, self._v))

    def resize_4x4(self):
        if self._frozen:
            raise ValueError("Matrix.resize_4x4(): cannot resize frozen data")
        if self._cb is not None:
            raise ValueError("Matrix.resize_4x4(): cannot resize owned data")
        self._v = resized(self, 4)
        self._rows = self._cols = 4

    # Reading

    def determinant(self):
        self._read()
        self._square("Matrix.determinant(): only square matrices are supported")
        return compute("mat_determinant", self._v, self._rows)[0]

    def _rotation(self):
        """The upper left 3x3 part."""
        m, n = self._read(), self._rows
        return m[0:3] + m[n:n + 3] + m[2 * n:2 * n + 3]

    def decompose(self):
        self._read()
        if self._rows != 4 or self._cols != 4:
            raise ValueError("Matrix.decompose(): inappropriate matrix size - expects 4x4 matrix")
        r = compute("mat3_decompose", self._rotation())
        return vector(self._v[12:15]), quaternion(r[:4]), vector(r[4:])

    def to_quaternion(self):
        self._read()
        if self._rows < 3 or self._cols < 3 or self._rows != self._cols:
            raise ValueError("Matrix.to_quat(): inappropriate matrix size - expects 3x3 or 4x4 matrix")
        return quaternion(compute("mat3_to_quat", self._rotation()))

    def to_euler(self, order="XYZ", like=None, /):
        self._read()
        if like is not None and not isinstance(like, Euler):
            raise TypeError("expected a Euler or None, not a %s" % type(like).__name__)
        if self._rows < 3 or self._cols != self._rows:
            raise ValueError("Matrix.to_euler(): inappropriate matrix size - expects 3x3 or 4x4 matrix")
        at = order_index(order, "Matrix.to_euler()")
        return euler(compute("mat3_to_euler", self._rotation(), at, None if like is None else like._read()), at)

    def to_scale(self):
        self._read()
        if self._rows < 3 or self._cols < 3:
            raise ValueError("Matrix.to_scale(): inappropriate matrix size, 3x3 minimum size")
        return vector(compute("mat3_decompose", self._rotation())[4:])

    def to_translation(self):
        self._read()
        if self._rows < 3 or self._cols < 4:
            raise ValueError("Matrix.to_translation(): inappropriate matrix size")
        return vector(self._v[3 * self._rows:3 * self._rows + 3])

    def to_2x2(self):
        return make(resized(self, 2), 2, 2, type(self))

    def to_3x3(self):
        return make(resized(self, 3), 3, 3, type(self))

    def to_4x4(self):
        return make(resized(self, 4), 4, 4, type(self))

    def lerp(self, other, factor, /):
        if not isinstance(other, Matrix):
            raise TypeError("lerp() argument 1 must be Matrix, not %s" % type(other).__name__)
        a, b = self._read(), other._read()
        if (self._rows, self._cols) != (other._rows, other._cols):
            raise ValueError("Matrix.lerp(): expects both matrix objects of the same dimensions")
        if self._rows != self._cols or self._rows == 2:
            raise ValueError("Matrix.lerp(): only 3x3 and 4x4 matrices supported")
        return make(compute("mat_lerp", a, b, self._rows, factor), self._rows, self._cols, type(self))

    def copy(self):
        return make(self._read()[:], self._rows, self._cols, type(self))

    @property
    def translation(self):
        self._read()
        if self._rows != 4 or self._cols != 4:
            raise AttributeError("Matrix.translation: inappropriate matrix size, must be 4x4")
        return wrap(3, Part(self, 12, 1, 3))

    @translation.setter
    def translation(self, value):
        m = self._edit()
        if self._rows != 4 or self._cols != 4:
            raise AttributeError("Matrix.translation: inappropriate matrix size, must be 4x4")
        m[12:15] = parse(value, 3, 3, "Matrix.translation")
        self._write()

    @property
    def median_scale(self):
        self._read()
        if self._rows < 3 or self._cols < 3:
            raise AttributeError("Matrix.median_scale: inappropriate matrix size, 3x3 minimum")
        return compute("mat3_scale", self._rotation())[0]

    def _tested(self, name):
        self._read()
        if self._rows != self._cols or self._rows < 3:
            raise AttributeError("Matrix.%s: inappropriate matrix size - expects 3x3 or 4x4 matrix" % name)
        return compute("mat_" + name, self._v, self._rows)[0] != 0.0

    @property
    def is_identity(self):
        return self._read() == identity(self._rows, self._cols)._v

    @property
    def is_negative(self):
        return self._tested("is_negative")

    @property
    def is_orthogonal(self):
        return self._tested("is_orthogonal")

    @property
    def is_orthogonal_axis_vectors(self):
        return self._tested("is_orthogonal_axis_vectors")

    # Calculating

    def __eq__(self, other):
        return (isinstance(other, Matrix) and (self._rows, self._cols) == (other._rows, other._cols)
                and nearly_equal(self._read(), other._read()))

    def __hash__(self):
        flat = vector([x for r in self._tuples() for x in r])
        self._hashable()
        flat._frozen = True
        return hash(flat)

    def _pair(self, other, what, sign):
        if not isinstance(self, Matrix) or not isinstance(other, Matrix):
            raise TypeError("Matrix %s: (%s %s %s) invalid type for this operation"
                            % (what, type(self).__name__, sign, type(other).__name__))
        if (self._rows, self._cols) != (other._rows, other._cols):
            raise ValueError("Matrix addition: matrices must have the same dimensions for this operation")
        return self._read(), other._read()

    def __add__(self, other):
        a, b = self._pair(other, "addition", "+")
        return make(single([x + y for x, y in zip(a, b)]), self._rows, self._cols, type(self))

    def __radd__(self, other):
        Matrix._pair(other, self, "addition", "+")

    def __sub__(self, other):
        a, b = self._pair(other, "subtraction", "-")
        return make(single([x - y for x, y in zip(a, b)]), self._rows, self._cols, type(self))

    def __rsub__(self, other):
        Matrix._pair(other, self, "subtraction", "-")

    def _product(self, other, sign="*", prefix="Element-wise", swapped=False):
        a = self._read()
        if isinstance(other, Matrix):
            if (self._rows, self._cols) != (other._rows, other._cols):
                raise ValueError("matrix1 %s matrix2: matrix1 number of rows/columns and the matrix2 number of rows/columns must be the same" % sign)
            return single([x * y for x, y in zip(a, other._read())])
        try:
            f = f32(float(other))
        except (TypeError, ValueError):
            raise TypeError("%s multiplication: not supported between '%s' and '%s' types"
                            % ((prefix,) + (names(other, self) if swapped else names(self, other)))) from None
        return single([x * f for x in a])

    def __mul__(self, other):
        return make(self._product(other), self._rows, self._cols, type(self))

    def __rmul__(self, other):
        return make(self._product(other, swapped=True), self._rows, self._cols, type(self))

    def __imul__(self, other):
        self._write(self._product(other, "*=", "In place element-wise"))
        return self

    def _matrix_product(self, other):
        a, b = self._read(), other._read()
        rows, n = self._rows, self._cols
        if n != other._rows:
            raise ValueError("matrix1 * matrix2: matrix1 number of columns and the matrix2 number of rows must be the same")
        by_row = [a[r::rows] for r in range(rows)]
        out = []
        for c in range(other._cols):
            col = b[c * n:c * n + n]
            for row in by_row:
                out.append(sum(single([x * y for x, y in zip(row, col)])))
        return single(out)

    def __matmul__(self, other):
        if isinstance(other, Matrix):
            return make(self._matrix_product(other), self._rows, other._cols, type(self))
        if isinstance(other, Vector):
            m, v = self._read(), other._read()
            rows, cols = self._rows, self._cols
            wide = cols == 4 and len(v) == 3
            if cols != len(v):
                if not wide:
                    raise ValueError("matrix * vector: len(matrix.col) and len(vector) must be the same, "
                                     "except for 4x4 matrix * 3D vector.")
                v = v + [1.0]
            r = single([sum(single([m[c * rows + i] * v[c] for c in range(cols)])) for i in range(rows)])
            return vector(r[:3] if wide else r, type(other))
        raise TypeError("Matrix multiplication: not supported between '%s' and '%s' types" % names(self, other))

    def __imatmul__(self, other):
        if not isinstance(other, Matrix):
            raise TypeError("In place matrix multiplication: not supported between '%s' and '%s' types" % names(self, other))
        self._write(self._matrix_product(other))
        return self

    def __invert__(self):
        return self.inverted()

    def __pos__(self):
        return self.copy()


class Part:
    """A row, a column or the translation of a matrix, as a vector that changes the matrix."""
    __slots__ = ("owner", "at")

    def __init__(self, owner, start, step, size):
        self.owner = owner
        self.at = slice(start, start + step * size, step)

    def read(self, v):
        m = self.owner._read()[self.at]
        if len(m) != len(v._v):
            raise AttributeError("Matrix(): owner matrix has been resized since this row vector was created")
        v._v = m
        return True

    def write(self, v):
        self.owner._edit()[self.at] = v._v
        self.owner._write()
        return True


class Access:
    """`matrix.row` and `matrix.col`"""
    __slots__ = ("_m", "_is_row")

    def __init__(self, m, is_row):
        self._m = m
        self._is_row = is_row

    def __len__(self):
        return self._m._rows if self._is_row else self._m._cols

    def __getitem__(self, i):
        get = self._m._row if self._is_row else self._m._col
        if isinstance(i, slice):
            return tuple(get(k) for k in range(len(self))[i])
        try:
            i = range(len(self))[i]
        except IndexError:
            raise IndexError("matrix[attribute]: array index out of range") from None
        except TypeError:
            raise index_error("matrix", i) from None
        return get(i)

    def __iter__(self):
        return iter(self[:])

    def __setitem__(self, i, value):
        m = self._m
        if self._is_row:
            m[i] = value
            return
        v, rows = m._edit(), m._rows
        if isinstance(i, slice):
            at, items = range(m._cols)[i], list(value)
            if len(items) != len(at):
                raise ValueError("matrix.col[slice] = value: sequence size is %d, expected %d" % (len(items), len(at)))
        else:
            try:
                at, items = [range(m._cols)[i]], [value]
            except IndexError:
                raise IndexError("matrix[attribute] = x: bad col") from None
            except TypeError:
                raise index_error("matrix", i) from None
        for c, new in zip(at, [parse(x, rows, rows, "matrix[i] = value assignment") for x in items]):
            v[c * rows:c * rows + rows] = new
        m._write()


Access.__name__ = Access.__qualname__ = "MatrixAccess"


def make(values, rows, cols, cls=Matrix):
    self = object.__new__(cls)
    self._v = values
    self._cb = None
    self._frozen = False
    self._rows = rows
    self._cols = cols
    return self


def identity(rows, cols, cls=Matrix):
    return make([float(c == r) for c in range(cols) for r in range(rows)], rows, cols, cls)


def grown(m, size, cls):
    """A matrix of `size` from the numbers of a smaller one."""
    if len(m) == size * size:
        return make(m, size, size, cls)
    return make(m[0:3] + [0.0] + m[3:6] + [0.0] + m[6:9] + [0.0, 0.0, 0.0, 0.0, 1.0], 4, 4, cls)


def resized(m, n):
    v, rows, cols = m._read(), m._rows, m._cols
    return [v[c * rows + r] if c < cols and r < rows else float(c == r) for c in range(n) for r in range(n)]


def unit(v):
    n = 0.0
    for x in v:
        n = f32(n + f32(x * x))
    n = f32(sqrt(n))
    return single([x / n if n else float("nan") for x in v])


def times3(a, b):
    """mul_m3_m3m3"""
    return [f32(f32(f32(b[c * 3] * a[r]) + f32(b[c * 3 + 1] * a[3 + r])) + f32(b[c * 3 + 2] * a[6 + r]))
            for c in range(3) for r in range(3)]


def any_to_rotation(value, prefix):
    """The rotation that a value of any of the types stands for, as the numbers of a 3x3 matrix."""
    if isinstance(value, Euler):
        return compute("euler_to_mat3", value._read(), value._order)
    if isinstance(value, Quaternion):
        return compute("quat_to_mat3", value._unit()[0])
    if isinstance(value, Matrix):
        value._read()
        if value._rows < 3 or value._cols < 3:
            raise ValueError("%s: matrix must have minimum 3x3 dimensions" % prefix)
        return compute("mat_normalize", value._rotation(), 3)
    raise TypeError("%s: expected a Euler, Quaternion or Matrix type, found %s" % (prefix, type(value).__name__))
