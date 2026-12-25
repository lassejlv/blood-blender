# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes lib/bmesh/_table.py: the operators of bmesh with their arguments and results, from Blender's source.

    python3 pkg/python/tools/bmesh_ops.py ~/blender-src
"""
import os
import pprint
import re
import sys

root = sys.argv[1]
text = open(os.path.join(root, "source/blender/bmesh/intern/bmesh_opdefines.cc"), encoding="utf-8").read()
text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
known = {"SUBD_PATH": 4, "SUBD_FAN": 5}
headers = ""
for path in ("bmesh/intern/bmesh_operators.hh", "bmesh/tools/bmesh_bevel.hh", "bmesh/bmesh_class.hh", "blenlib/BLI_math_rotation.h", "makesdna/DNA_modifier_types.h", "makesdna/DNA_meshdata_types.h",
             "blenkernel/BKE_editmesh_bevel.hh", "makesdna/DNA_scene_types.h", "bmesh/intern/bmesh_opdefines.cc", "bmesh/tools/bmesh_edgeloop.hh"):
    p = os.path.join(root, "source/blender", path)
    for q in (p, p + "h"):
        if os.path.exists(q):
            headers += re.sub(r"/\*.*?\*/", "", open(q, encoding="utf-8").read(), flags=re.S)


def value(name):
    if re.fullmatch(r"-?\d+", name):
        return int(name)
    m = re.search(r"\b%s\s*=\s*([^,}\n]+)" % re.escape(name.split("::")[-1]), headers) or re.search(r"#\s*define\s+%s\s+(.+)" % re.escape(name), headers)
    if m:
        try:
            return eval(m[1].strip().rstrip("u"))
        except Exception:
            pass
    # An enum without numbers counts from the first.
    for e in re.finditer(r"enum(?: class)?[^{;]*\{([^}]*)\}", headers):
        n = -1
        for item in e[1].split(","):
            item = item.strip()
            if not item:
                continue
            key, _, v = (x.strip() for x in item.partition("="))
            if v:
                try:
                    n = eval(v)
                except Exception:
                    n = None
            elif n is not None:
                n += 1
            if key == name.split("::")[-1] and n is not None:
                return n
    return name


FLAGS = {"NOP": 0, "UNTAN_MULTIRES": 1, "NORMALS_CALC": 2, "SELECT_FLUSH": 4, "SELECT_VALIDATE": 8, "INVALIDATE_CLNOR_ALL": 16}
enums = {}
for m in re.finditer(r"static BMO_FlagSet (\w+)\[\] = \{(.*?)\n\};", text, re.S):
    enums[m[1]] = {k: value(v.strip()) for v, k in re.findall(r"\{([^,{}]+),\s*\"([-\w]+)\"\}", m[2])}
ops = {}
for m in re.finditer(r"static BMOpDefine bmo_\w+_def = \{(.*?)\n\};", text, re.S):
    body = m[1]
    name = re.search(r'"(\w+)"', body)[1]
    parts = re.split(r"/\*slots_(?:in|out)\*/", body)
    groups, depth, start = [], 0, 0
    for i, c in enumerate(body):
        if c == "{":
            if depth == 0:
                start = i
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                groups.append(body[start:i + 1])
    found = []
    for g in groups[:2]:
        slots = []
        for s in re.finditer(r'\{"([\w.]+)",\s*(\w+)((?:[^{}]|\{[^{}]*\})*)\}', g):
            kind, rest = s[2], s[3]
            sub = {k for k in ("VERT", "EDGE", "FACE") if "BM_" + k in rest}
            e = re.search(r"\b(bmo_enum_\w+)", rest)
            slot = [s[1], kind.replace("BMO_OP_SLOT_", "")]
            what = {}
            if sub:
                what["of"] = "".join(x[0].lower() for x in ("VERT", "EDGE", "FACE") if x in sub)
            if "IS_SINGLE" in rest:
                what["one"] = True
            if e:
                what["enum"] = enums[e[1]]
            if "INT_FLAG" in rest:
                what["flags"] = True
            mapped = re.search(r"SUBTYPE_MAP_(\w+)", rest)
            if mapped:
                what["map"] = mapped[1]
            slots.append(slot + ([what] if what else []))
        found.append(slots)
    flags = sum(FLAGS[f] for f in re.findall(r"BMO_OPTYPE_FLAG_(\w+)", body))
    ops[name] = found + [[]] * (2 - len(found)) + [flags]
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib", "bmesh", "_table.py")
with open(out, "w", encoding="utf-8") as f:
    f.write('# SPDX-License-Identifier: GPL-3.0-or-later\n"""The operators of bmesh, made by tools/bmesh_ops.py from source/blender/bmesh/intern/bmesh_opdefines.cc:\n'
            'the arguments and the results, each with its name, type and what the type leaves open, and what is done after it."""\nOPS = ')
    f.write(pprint.pformat(ops, width=180, sort_dicts=False, compact=True) + "\n")
print(len(ops), "operators")
