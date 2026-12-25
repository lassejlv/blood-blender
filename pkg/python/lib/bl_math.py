# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/generic/bl_math_py_api.cc.
"""Miscellaneous math utilities module"""


def clamp(value, min=0.0, max=1.0, /):
    """.. function:: clamp(value, min=0, max=1)"""
    x, lo, hi = float(value), float(min), float(max)
    return lo if x < lo else hi if x > hi else x


def lerp(from_value, to_value, factor, /):
    """.. function:: lerp(from_value, to_value, factor)"""
    a, b, x = float(from_value), float(to_value), float(factor)
    return a * (1.0 - x) + b * x


def smoothstep(from_value, to_value, value, /):
    """.. function:: smoothstep(from_value, to_value, value)"""
    a, b, x = float(from_value), float(to_value), float(value)
    w = b - a
    # C divides by zero without an error: that gives an infinity, or no number at all.
    t = (x - a) / w if w else float("nan") if x == a else (x - a) * float("inf")
    t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else t
    return t * t * (3.0 - 2.0 * t)
