# SPDX-License-Identifier: GPL-3.0-or-later
"""Reads the operators that Blender builds from others (`WM_operatortype_append_macro`) from its source: their steps,
and what each step is told. Writes lib/_bpy/macros.json.

python3 pkg/python/tools/macros.py ~/blender-src"""
import json
import os
import re
import sys

FLAGS = {"OPTYPE_REGISTER": "REGISTER", "OPTYPE_UNDO": "UNDO", "OPTYPE_BLOCKING": "BLOCKING", "OPTYPE_GRAB_CURSOR_XY": "GRAB_CURSOR", "OPTYPE_INTERNAL": "INTERNAL", "OPTYPE_DEPENDS_ON_CURSOR": "DEPENDS_ON_CURSOR"}
STRING = r'"((?:[^"\\]|\\.)*)"'
MODES = {"TFM_TIME_TRANSLATE": "TIME_TRANSLATE"}


def joined(text):
    return "".join(re.findall(STRING, text)).replace('\\"', '"').replace("\\n", "\n")


out = {}
for folder, _, files in os.walk(os.path.join(sys.argv[1], "source/blender/editors")):
    for name in sorted(files):
        if not name.endswith(".cc"):
            continue
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            text = f.read()
        now = None
        for m in re.finditer(r"WM_operatortype_append_macro\((.*?)\);|WM_operatortype_macro_define\(\w+,\s*\"(\w+)\"\)|RNA_(boolean|enum)_set\(otmacro->ptr,\s*\"(\w+)\",\s*([\w:]+)\)", text, re.S):
            if m.group(1):
                parts = re.split(r",\s*(?=(?:N_\()?\"|nullptr|OPTYPE|\()", m.group(1))
                now = out[joined(parts[0])] = {"name": joined(parts[1]), "description": joined(parts[2]) if '"' in parts[2] else "(undocumented operator)",
                                               "options": sorted(v for k, v in FLAGS.items() if re.search(k + r"\b", parts[-1])), "steps": []}
            elif m.group(2):
                now["steps"].append([m.group(2), {}])
            else:
                v = m.group(5).rpartition("::")[2]
                now["steps"][-1][1][m.group(4)] = v == "true" if m.group(3) == "boolean" else MODES[v]
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib", "_bpy", "macros.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, indent=1, sort_keys=True)
    f.write("\n")
print(len(out), "macros")
