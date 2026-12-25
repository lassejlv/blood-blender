# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/mathutils/mathutils_bvhtree.cc.
"""BVH tree structures for proximity searches and ray casts on geometry."""
from _blood import call

from ._base import parse
from ._vector import make as vector

FAR = 1.844674352395373e+19


class BVHTree:
    __slots__ = ("_id",)

    def __init__(self, size=0):
        self._id = call("bvh.new", [], [0], [], False, 0.0)

    def __del__(self):
        if hasattr(self, "_id"):
            call("bvh.free", self._id)

    @classmethod
    def _make(cls, points, offsets, corners, triangles, epsilon):
        self = object.__new__(cls)
        self._id = call("bvh.new", points, offsets, corners, triangles, epsilon)
        return self

    @classmethod
    def FromPolygons(cls, vertices, polygons, *, all_triangles=False, epsilon=0.0):
        points = []
        for v in vertices:
            points.extend(parse(v, 3, 3, "BVHTree vertex: "))
        corners, offsets, n = [], [0], len(points) // 3
        for i, p in enumerate(polygons):
            if all_triangles and len(p) != 3:
                raise ValueError("%s: non triangle found at index %d with length of %d" % ("BVHTree.FromPolygons", i, len(p)))
            for x in p:
                if not 0 <= x < n:
                    raise ValueError("%s: index %d must be less than %d" % ("BVHTree.FromPolygons", x, n))
                corners.append(x)
            offsets.append(len(corners))
        return cls._make(points, offsets, corners, bool(all_triangles), epsilon)

    @classmethod
    def FromBMesh(cls, bmesh, *, epsilon=0.0):
        points = [x for v in bmesh.verts for x in v.co]
        bmesh.verts.index_update()
        corners, offsets = [], [0]
        for f in bmesh.faces:
            corners.extend(v.index for v in f.verts)
            offsets.append(len(corners))
        return cls._make(points, offsets, corners, False, epsilon)

    @classmethod
    def FromObject(cls, object, depsgraph, *, deform=True, render=False, cage=False, epsilon=0.0):
        if object.type not in {"MESH", "CURVE", "SURFACE", "FONT", "META"}:
            raise ValueError("BVHTree.FromObject(...): Cannot get a mesh from object '%s'" % object.name)
        mesh = (object.evaluated_get(depsgraph) if deform else object).to_mesh()
        points = [0.0] * (3 * len(mesh.vertices))
        mesh.vertices.foreach_get("co", points)
        corners = [0] * len(mesh.loops)
        mesh.loops.foreach_get("vertex_index", corners)
        offsets = [p.loop_start for p in mesh.polygons] + [len(corners)]
        return cls._make(points, offsets, corners, False, epsilon)

    def _hits(self, name, *args):
        v, at = call("bvh." + name, self._id, *args)
        v = memoryview(v).cast("f").tolist()
        return [(vector(v[7 * i:7 * i + 3]), vector(v[7 * i + 3:7 * i + 6]), k, v[7 * i + 6])
                for i, k in enumerate(memoryview(at).cast("i"))]

    def ray_cast(self, origin, direction, distance=FAR, /):
        o = parse(origin, 2, 3, "ray_cast")
        d = parse(direction, 2, 3, "ray_cast")
        hit = self._hits("ray_cast", (o + [0.0])[:3], (d + [0.0])[:3], distance)
        return hit[0] if hit else (None, None, None, None)

    def find_nearest(self, origin, distance=FAR, /):
        hit = self._hits("find_nearest", (parse(origin, 2, 3, "find_nearest") + [0.0])[:3], distance)
        return hit[0] if hit else (None, None, None, None)

    def find_nearest_range(self, origin, distance=FAR, /):
        return self._hits("find_nearest_range", (parse(origin, 2, 3, "find_nearest_range") + [0.0])[:3], distance)

    def overlap(self, other_tree, /):
        if type(other_tree) is not BVHTree:
            raise ValueError("Expected a BVHTree argument")
        r = memoryview(call("bvh.overlap", self._id, other_tree._id)).cast("i").tolist()
        return [tuple(r[i:i + 2]) for i in range(0, len(r), 2)]


BVHTree.__module__ = "mathutils.bvhtree"


def __dir__():
    return ["__doc__", "__loader__", "__name__", "__package__", "__spec__"] + ["BVHTree"]
