# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/generic/bl_math_py_api.cc.
"""Miscellaneous math utilities module"""


def _real(x):
    if not hasattr(x, "__float__") and not hasattr(x, "__index__"):
        raise TypeError("must be real number, not %s" % type(x).__name__)
    return float(x)


def clamp(value, min=0.0, max=1.0, /):
    """.. function:: clamp(value, min=0, max=1)"""
    x, lo, hi = _real(value), _real(min), _real(max)
    return lo if x < lo else hi if x > hi else x


def lerp(from_value, to_value, factor, /):
    """.. function:: lerp(from_value, to_value, factor)"""
    a, b, x = _real(from_value), _real(to_value), _real(factor)
    return a * (1.0 - x) + b * x


def smoothstep(from_value, to_value, value, /):
    """.. function:: smoothstep(from_value, to_value, value)"""
    a, b, x = _real(from_value), _real(to_value), _real(value)
    w = b - a
    # C divides by zero without an error: that gives an infinity, or no number at all.
    t = (x - a) / w if w else float("nan") if x == a else (x - a) * float("inf")
    t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else t
    return t * t * (3.0 - 2.0 * t)
