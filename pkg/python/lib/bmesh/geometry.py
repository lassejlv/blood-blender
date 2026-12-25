# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/bmesh/bmesh_py_geometry.cc.
"""This module provides access to bmesh geometry evaluation functions."""
from mathutils._base import parse as _parse

from .types import BMFace as _BMFace, calc as _calc


def intersect_face_point(face, point, /):
    """Tests if the projection of a point is inside a face (using the face's normal)."""
    if type(face) is not _BMFace:
        raise TypeError("intersect_face_point() argument 1 must be BMFace, not %s" % type(face).__name__)
    if not face.is_valid:
        raise ReferenceError("BMesh data of type BMFace has been removed")
    return _calc(face, "point_inside", _parse(point, 3, 3, "intersect_face_point"))
