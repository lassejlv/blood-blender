# SPDX-License-Identifier: GPL-3.0-or-later
"""Records what copy, cut and paste do in Blender's text editor and console. Without a window it has no clipboard.

xvfb-run -a -s "-screen 0 1280x800x24" ~/blender/blender --factory-startup -P clip.py -- clip.json
"""
import json
import os
import sys
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), os.path.join(HERE, "../../../tools/parity/oracle")]
import oracle  # noqa: E402

OUT = sys.argv[sys.argv.index("--") + 1]
CHECKS = os.path.join(HERE, "../parity.json")


def record():
    found = {}
    with open(CHECKS, encoding="utf-8") as f:
        checks = json.load(f)["checks"]
    for check in checks:
        if not check["driver"].endswith(":recorded"):
            continue
        for case in check["cases"]:
            case = {**check.get("case", {}), **case, "feature": check["feature"]}
            answer = getattr(oracle, case["feature"].split(".")[1])(case, None)
            found[oracle.key_of(case)] = answer
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("{\n" + ",\n".join("%s: %s" % (json.dumps(k, ensure_ascii=False), json.dumps(v, ensure_ascii=False)) for k, v in found.items()) + "\n}\n")
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(record, first_interval=1.0)
