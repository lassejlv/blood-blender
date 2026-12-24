# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared by the scripts that record fixtures from the real Blender:

    ~/blender/blender --background --factory-startup --python pkg/anim/tools/NAME.py
"""
import json
import os

import numpy

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures")


def short(x):
    """The shortest decimal that reads back as the same 32-bit float."""
    if isinstance(x, bool) or x is None or isinstance(x, (int, str)):
        return x
    if isinstance(x, float):
        s = numpy.format_float_positional(numpy.float32(x), unique=True, trim="0")
        e = numpy.format_float_scientific(numpy.float32(x), unique=True, trim="0")
        return _Raw(e if len(e) < len(s) else s)
    if isinstance(x, dict):
        return {k: short(v) for k, v in x.items()}
    return [short(v) for v in x]


class _Raw(float):
    def __new__(cls, text):
        self = float.__new__(cls, text)
        self.text = text
        return self

    def __repr__(self):
        return self.text


def flat(m):
    """A mathutils matrix as Blender stores it: column after column."""
    return [m[r][c] for c in range(len(m.col)) for r in range(len(m.row))]


def dump(name, value):
    text = _encode(short(value))
    with open(os.path.join(FIXTURES, name), "w") as f:
        f.write(text + "\n")
    print("wrote", name, len(text))


def _encode(v):
    if isinstance(v, _Raw):
        return v.text
    if isinstance(v, dict):
        return "{" + ",".join(json.dumps(k) + ":" + _encode(x) for k, x in v.items()) + "}"
    if isinstance(v, list):
        return "[" + ",".join(_encode(x) for x in v) + "]"
    return json.dumps(v)
