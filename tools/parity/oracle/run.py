# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs inside Blender: answers many cases in one start.

    blender --background --factory-startup --python run.py -- CASES.jsonl OUT

Every case is one JSON line and gets one line in OUT/results.jsonl, written before the next case
starts. So when a case takes Blender down, the scorer sees which one it was and goes on after it.
"""
import importlib.util
import json
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True

import bpy  # noqa: E402
import drivers  # noqa: E402
import items  # noqa: E402

LOADED = {}


def driver(name):
    """A driver of this folder, or "path/file.py:function" from the package that declares the check."""
    if ":" not in name:
        return drivers.DRIVERS[name]
    path, function = name.rsplit(":", 1)
    if path not in LOADED:
        spec = importlib.util.spec_from_file_location("oracle_%d" % len(LOADED), path)
        LOADED[path] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(LOADED[path])
    return getattr(LOADED[path], function)


def main():
    cases, out = sys.argv[sys.argv.index("--") + 1:]
    drivers.start()
    with open(cases, encoding="utf-8") as f, open(os.path.join(out, "results.jsonl"), "a", encoding="utf-8") as results:
        for line in f:
            case = json.loads(line)
            t = time.perf_counter()
            answer = {"id": case["id"]}
            try:
                drivers.clean()
                made = driver(case["driver"])(case, items.Writer(out, case["id"]))
                if "out" not in made:
                    made = {"out": made}
                answer.update(made)
            except Exception as e:  # The case is wrong or Blender refuses it: the scorer reports it.
                answer["error"] = "%s: %s" % (type(e).__name__, str(e).strip())
                answer["trace"] = traceback.format_exc(limit=-3)
            answer["ms"] = round((time.perf_counter() - t) * 1000, 3)
            results.write(json.dumps(answer, allow_nan=False) + "\n")
            results.flush()


try:
    main()
except BaseException:
    traceback.print_exc()
    sys.stdout.flush()
    os._exit(1)
