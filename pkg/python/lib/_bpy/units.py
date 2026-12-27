# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/intern/bpy_utils_units.cc and blenkernel/intern/unit.cc.
"""`bpy.utils.units`: numbers with units as text, and back."""
import json
import math
import os
import types

from .app import info
from .native import takes

with open(os.path.join(os.path.dirname(__file__), "units.json"), encoding="utf-8") as _f:
    TABLE = json.load(_f)
NAME, PLURAL, SHORT, ALT, SCALAR, BIAS, FLAG = range(7)
SUPPRESS, TENTH, CASE_SENSITIVE, NO_SPACE = 1, 2, 4, 8
EPS = 0.001
DUMMY = {"base": 0, "units": [["", None, "", None, 1.0, 0.0, 0]]}
SYSTEMS = ("NONE", "METRIC", "IMPERIAL")
CATEGORIES = ("NONE", "LENGTH", "AREA", "VOLUME", "MASS", "ROTATION", "TIME", "TIME_ABSOLUTE", "VELOCITY", "ACCELERATION", "CAMERA", "POWER", "TEMPERATURE", "WAVELENGTH",
              "COLOR_TEMPERATURE", "FREQUENCY")
SPLIT = {"LENGTH", "MASS", "TIME", "CAMERA", "WAVELENGTH"}
systems = info("systems", **{n: n for n in SYSTEMS})
categories = info("categories", **{n: n for n in CATEGORIES})


def digits(v):
    return 0 if v == 0 else int(math.floor(math.log10(abs(v)))) + 1


def best_fit(value, units, start=0):
    value = abs(value)
    for i in range(start, len(units["units"])):
        u = units["units"][i]
        if u[FLAG] & SUPPRESS:
            continue
        if value >= u[SCALAR] * ((0.1 if u[FLAG] & TENTH else 1.0) - EPS):
            return i
    return units["base"]


def as_text(value, precision, variable, units, unit=None):
    if unit is None:
        unit = units["base"] if value == 0 else best_fit(value, units)
    u = units["units"][unit]
    v = value / u[SCALAR] - u[BIAS]
    if variable:
        precision -= digits(v)
    precision = min(max(precision, 0), 6)
    text = "%.*f" % (precision, v)
    if precision > 0 and variable:
        text = text[0] + text[1:].rstrip("0")
        text = text[:-1] if len(text) > 1 and text.endswith(".") else text
    return text + ("" if u[FLAG] & NO_SPACE else " ") + u[SHORT]


def split_text(value, precision, variable, units):
    a = best_fit(value, units)
    u = units["units"]
    first = math.trunc(value / u[a][SCALAR]) * u[a][SCALAR]
    rest = value - first
    b = best_fit(rest, units, a)
    if b <= a:
        return None
    text = as_text(first, precision, True, units, a)
    if variable:
        precision = max(precision - (digits(first / u[b][SCALAR]) - digits(rest / u[b][SCALAR])), 0)
    return text + " " + as_text(rest, precision, variable, units, b)


def is_letter(c):
    return c.isalpha()


def find(text, word, exact):
    """Where a word is, not as a part of another word."""
    if not word:
        return -1
    at = 0
    while True:
        i = text.find(word, at) if exact else lower(text).find(lower(word), at)
        if i < 0:
            return -1
        if (i == 0 or not is_letter(text[i - 1])) and not is_letter(text[i + len(word):i + len(word) + 1]):
            return i
        at = i + 1
        while at < len(text) and is_letter(text[at]):
            at += 1


def lower(text):
    return "".join(c.lower() if c.isascii() else c for c in text)


def alternative(text, units):
    out = ""
    for u in units["units"]:
        if u[ALT] is None:
            continue
        i = find(text, u[SHORT], bool(u[FLAG] & CASE_SENSITIVE))
        if i < 0:
            continue
        out += text[:i] + u[ALT]
        text = text[i + len(u[SHORT]):]
    return out + text


def table(system, category):
    if system not in SYSTEMS:
        raise ValueError("Unknown unit system specified: %s." % system)
    if category not in CATEGORIES:
        raise ValueError("Unknown unit category specified: %s." % category)
    return TABLE[SYSTEMS.index(system)][CATEGORIES.index(category)]


@takes("to_string", "unit_system unit_category value", "precision split_unit compatible_unit", {"unit_system": "str", "unit_category": "str"})
def to_string(unit_system, unit_category, value, precision=3, split_unit=False, compatible_unit=False):
    """Convert a given input float value into a string with units."""
    units = table(unit_system, unit_category) or DUMMY
    value = float(value) if isinstance(value, (int, float)) else math.fsum((value,))
    variable = precision >= 0
    precision = abs(precision)
    text = split_text(value, precision, variable, units) if split_unit and unit_category in SPLIT and units is not DUMMY else None
    if text is None:
        text = as_text(value, precision, variable, units)
    return alternative(text, units) if compatible_unit else text


OPERATORS = "+-*/|&~<>^!=%"


def next_operator(text, start):
    i = start
    while i < len(text):
        if text[i] in OPERATORS:
            if start != 0 and i != start:
                if text[i] == "/" and text[i - 1] in "tTmM" and text[i + 1:i + 2] in ("s", "S"):
                    i += 1
                    continue
                if text[i - 1] in "eE":
                    i += 1
                    continue
                if text[i - 1] == " ":
                    i -= 1
            return i
        i += 1
    return i


def spread_minus(text, limit):
    """Puts what follows a minus in brackets, so that it counts for all the parts of `-1m 20cm`."""
    at = 0
    while True:
        i = text.find("-", at)
        while i > 0 and text[i - 1] in "eE":
            i = text.find("-", i + 1)
        if i < 0:
            return text
        i += 2 if text[i + 1:i + 2] == " " else 1
        if limit - i <= 2:
            return text
        text = text[:i] + "(" + text[i:]
        j = i + 1
        while j < len(text) and text[j] in " +-~":
            j += 1
        j = next_operator(text, j)
        text = text[:j] + ")" + text[j:]
        at = j + 1


def scale(text, start, scale_pref, u, word, exact):
    """Replaces a unit by its factor, and answers where to go on."""
    i = find(text[start:], word, exact)
    if i < 0:
        return text, 0
    i += start
    if u[BIAS] != 0:
        j = i
        while j > start and text[j - 1] not in OPERATORS + "( )":
            j -= 1
        text = text[:j] + "(" + text[j:]
        i += 1
        end = j + 2
        while end < len(text) and text[end] in "0123456789eE.":
            end += 1
        end = min(end, i)
        bias = "+%.9g)" % u[BIAS]
        text = text[:end] + bias + text[end:]
        i += len(bias)
    factor = "*%.9g#" % (u[SCALAR] / scale_pref)
    return text[:i] + factor + text[i + len(word):], i + len(factor) - start


def replace(text, start, scale_pref, u):
    exact = bool(u[FLAG] & CASE_SENSITIVE)
    at = start
    for word, e in ((u[SHORT], exact), (u[PLURAL], False), (u[ALT], exact), (u[NAME], False)):
        text, n = scale(text, at, scale_pref, u, word, e)
        at += n
    return text, at - start


def detect(units, *texts):
    for t in texts:
        if t is None:
            continue
        for u in units["units"]:
            exact = bool(u[FLAG] & CASE_SENSITIVE)
            if any(find(t, w, e) >= 0 for w, e in ((u[SHORT], exact), (u[PLURAL], False), (u[ALT], exact), (u[NAME], False))):
                return u
    return units["units"][units["base"]]


def with_factors(text, before, system, category):
    """`BKE_unit_replace_string`"""
    units = table(system, category)
    if units is None:
        return text
    text = spread_minus(text, len(text.encode()) * 2 + 64)
    main = detect(units, text, before)
    pref = main[SCALAR]
    text = "(%s)*%.9g" % (text, main[SCALAR])
    for u in units["units"]:
        n = 1
        while n:
            text, n = replace(text, 0, pref, u)
    for i, s in enumerate(SYSTEMS):
        other = TABLE[i][CATEGORIES.index(category)]
        if s == system or other is None:
            continue
        for u in other["units"]:
            at, n = 0, 1
            while n:
                text, n = replace(text, at, pref, u)
                at = at + n if n else 0
    out = list(text)
    for i, c in enumerate(out):
        if c == "#":
            after = text[i + 1:].lstrip(" \t")
            out[i] = " " if after[:1] and after[0] in OPERATORS + ",)" else "+"
    return "".join(out)


@takes("to_value", "unit_system unit_category str_input", "str_ref_unit", {"unit_system": "str", "unit_category": "str"})
def to_value(unit_system, unit_category, str_input, str_ref_unit=None):
    """Convert a given input string into a float value."""
    if not isinstance(str_input, str):
        raise TypeError("a bytes-like object is required, not '%s'" % type(str_input).__name__)
    table(unit_system, unit_category)
    text = with_factors(str_input, str_ref_unit, unit_system, unit_category)
    try:
        v = eval(compile(text, "<bpy_units_api>", "eval"), dict(vars(math)))
        v = math.fsum(float(x) for x in v) if isinstance(v, tuple) else float(v)
    except Exception:
        import traceback
        traceback.print_exc()
        raise ValueError("'%s' (converted as '%s') could not be evaluated." % (str_input[:200], text)) from None
    return v if math.isfinite(v) else 0.0


module = types.ModuleType("bpy.utils.units", "Units and conversion functions.")
module.systems, module.categories, module.to_string, module.to_value = systems, categories, to_string, to_value
