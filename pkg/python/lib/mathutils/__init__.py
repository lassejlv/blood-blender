# SPDX-License-Identifier: GPL-3.0-or-later
"""This module provides access to math operations."""
from ._color import Color
from ._euler import Euler
from ._matrix import Matrix
from ._quaternion import Quaternion
from ._vector import Vector

for _t in (Color, Euler, Matrix, Quaternion, Vector):
    _t.__module__ = "mathutils"
del _t

from . import geometry, interpolate, kdtree, bvhtree, noise  # noqa: E402

__all__ = ("Color", "Euler", "Matrix", "Quaternion", "Vector", "geometry", "bvhtree", "kdtree", "interpolate", "noise")
