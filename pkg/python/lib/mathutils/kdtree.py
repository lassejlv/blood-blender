# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/mathutils/mathutils_kdtree.cc.
"""Generic 2D/3-dimensional kd-tree to perform spatial searches."""
from _blood import call

from ._base import parse
from ._vector import make as vector


class KDTree:
    """KdTree(size) -> new kd-tree initialized to hold ``size`` items."""
    __slots__ = ("_id", "_size", "_points", "_index", "_balanced", "dimensions")

    def __init__(self, size, *, dimensions=3):
        if size < 0:
            raise ValueError("negative 'size' given")
        if dimensions not in (2, 3):
            raise ValueError("dimensions must be 2 or 3")
        self.dimensions = dimensions
        self._size = size
        self._points = []
        self._index = []
        self._balanced = -1
        self._id = call("kd.new", dimensions, size)

    def __del__(self):
        if hasattr(self, "_id"):
            call("kd.free", self._id)

    def _place(self, co, name):
        v = parse(co, self.dimensions, self.dimensions, "%s: invalid 'co' arg" % name)
        return v if len(v) == 3 else v + [0.0]

    def insert(self, co, index):
        v = self._place(co, "insert")
        if index < 0:
            raise ValueError("negative index given")
        if len(self._index) >= self._size:
            raise RuntimeError("Trying to insert more items than KDTree has room for")
        self._points.extend(v)
        self._index.append(index)

    def balance(self):
        new = max(self._balanced, 0)
        call("kd.fill", self._id, self._points[new * 3:], self._index[new:])
        self._balanced = len(self._index)

    def _find(self, name, co, *args):
        v = self._place(co, name)
        if self._balanced != len(self._index):
            raise RuntimeError("KDTree must be balanced before calling %s()" % name)
        points, index = call("kd." + name, self._id, v, *args)
        points = memoryview(points).cast("f").tolist()
        return [(vector(points[4 * i:4 * i + self.dimensions]), at, points[4 * i + 3])
                for i, at in enumerate(memoryview(index).cast("i"))]

    def find(self, co, *more, filter=None):
        if more:
            raise TypeError("find() takes at most 1 positional argument (%d given)" % (1 + len(more)))
        if filter is None:
            hit = self._find("find", co)
            return hit[0] if hit else (None, None, None)
        # The nearest first, until the filter takes one.
        n = done = 0
        while True:
            n = max(8, n * 4)
            hits = self._find("find_n", co, n)
            for hit in hits[done:]:
                if filter(hit[1]):
                    return hit
            done = len(hits)
            if done < n:
                return None, None, None

    def find_n(self, co, n):
        if n < 0:
            raise RuntimeError("negative 'n' given")
        return self._find("find_n", co, n)

    def find_range(self, co, radius):
        if radius < 0.0:
            raise RuntimeError("negative radius given")
        return self._find("find_range", co, radius)


KDTree.__module__ = "mathutils.kdtree"


def __dir__():
    return ["__doc__", "__loader__", "__name__", "__package__", "__spec__"] + ["KDTree"]
