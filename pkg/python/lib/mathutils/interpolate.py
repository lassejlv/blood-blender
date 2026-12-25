# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/mathutils/mathutils_interpolate.cc.
"""The Blender interpolate module"""
from ._base import parse
from .geometry import solve


def poly_3d_calc(veclist, pt, /):
    points = [parse(v, 3, 3, "poly_3d_calc") for v in veclist]
    p = parse(pt, 3, 3, "poly_3d_calc")
    return solve("poly_3d_calc", [p] + points) if points else []


def __dir__():
    return ["__doc__", "__loader__", "__name__", "__package__", "__spec__"] + ["poly_3d_calc"]
