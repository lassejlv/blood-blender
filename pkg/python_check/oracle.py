# SPDX-License-Identifier: GPL-3.0-or-later
"""Asks Python the same questions in Blender and in the port. A file in checks/ has them for one module:

SETUP    code that runs once, before the questions
CASES    the questions for each member of the module: lines of code, the last part after a `;` is the question
ALL      the questions for a module without members
FRESH    whether SETUP runs before each question, for those that change what it made
STORY    whether the questions of a member follow one another: SETUP runs before the first, and names carry over

An answer is what the question gives, or the exception it raises. Its numbers are compared as numbers and everything
else as text."""
import importlib.util
import os
import re

import items

LOADED = {}


def load(path):
    if path not in LOADED:
        spec = importlib.util.spec_from_file_location("check_" + os.path.basename(path)[:-3], path)
        LOADED[path] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(LOADED[path])
    return LOADED[path]


def shape(x, numbers):
    """What a value looks like, with a # for every number that is not whole. Those go into `numbers`."""
    kind = type(x).__name__
    if isinstance(x, float):
        numbers.append(x if x == x and abs(x) < 1e300 else -1234.5)
        return "#" if x == x and abs(x) < 1e300 else repr(x)
    if isinstance(x, (bool, int, str, bytes, type(None))):
        return repr(x)
    if kind == "Matrix":
        return "Matrix(%s)" % ", ".join(shape(tuple(r), numbers) for r in x)
    if kind in ("Vector", "Color", "Quaternion", "Euler"):
        return "%s%s%s" % (kind, shape(tuple(x), numbers), x.order if kind == "Euler" else "")
    if isinstance(x, dict):
        return "{%s}" % ", ".join("%s: %s" % (shape(k, numbers), shape(v, numbers)) for k, v in x.items())
    if isinstance(x, (set, frozenset)):
        return "%s{%s}" % ("" if kind == "set" else kind, ", ".join(sorted(shape(v, numbers) for v in x)))
    if isinstance(x, (list, tuple)):
        inside = ", ".join(shape(v, numbers) for v in x)
        return "[%s]" % inside if isinstance(x, list) else "(%s)" % inside
    if kind in ("bpy_prop_array", "IDPropertyArray", "ndarray"):
        return "%s%s" % (kind, shape(list(x), numbers))
    return re.sub(r"\(0x[0-9a-f]+\)", "()", repr(x).split(" at 0x")[0].split(" address=0x")[0])


def ask(question, env, numbers):
    *before, last = question.split(";")
    try:
        for part in before:
            exec(part.strip(), env)
        try:
            last = compile(last.strip(), "check", "eval")
        except SyntaxError:
            exec(last.strip(), env)
            return "done"
        return shape(eval(last, env), numbers)
    except Exception as e:
        del numbers[:]
        return "%s: %s" % (type(e).__name__, str(e).split(" at 0x")[0])


def run(case, w):
    checks = load(case["file"])
    if getattr(checks, "CLEAN", False):
        # Many cases share a process, and one must not find what another left behind.
        import bpy
        bpy.ops.wm.read_factory_settings(use_empty=True)
    base = {"__name__": "check"}
    exec(getattr(checks, "SETUP", ""), base)
    member = case.get("members")
    text, numbers = [], []
    story = getattr(checks, "STORY", False)
    if story:
        base = {"__name__": "check"}
        exec(checks.SETUP, base)
    for line in (checks.CASES[member] if member else checks.ALL).strip().split("\n"):
        own = []
        if getattr(checks, "FRESH", False):
            base = {"__name__": "check"}
            exec(checks.SETUP, base)
        text.append("%s = %s" % (line.strip(), ask(line, base if story else dict(base), own)))
        numbers += own
    return {"text": items.text(text), "numbers": items.values(numbers or [1.0], w, kind="f64")}
