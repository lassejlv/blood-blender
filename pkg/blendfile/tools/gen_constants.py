# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes constants.blood: the numbers behind the names that the version upgrades use.

python3 tools/gen_constants.py ~/blender-src

Every name in versions_*.blood, upgrade*.blood and settle.blood that is written like a constant of Blender and is not defined
there is looked up by a C++ program that includes Blender's headers. A name of an `enum class` is
written with underscores: GeometryNodesInputType_Layer is GeometryNodesInputType::Layer.
"""
import glob
import os
import re
import subprocess
import sys
import tempfile

src = sys.argv[1]
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
dna_dir = os.path.join(src, "source/blender/makesdna")
FLAGS = ["-std=c++20", "-funsigned-char", "-w", "-ferror-limit=0", "-I" + dna_dir] + ["-I" + os.path.join(src, d) for d in (
    "source/blender/blenlib", "source/blender/blenkernel", "intern/guardedalloc", "intern/atomic", "extern/fmtlib/include",
    "source/blender/makesrna", "source/blender/nodes", "source/blender/sequencer", "source/blender/editors/include",
    "source/blender/animrig", "source/blender/functions", "source/blender/blentranslation")]
HEADERS = sorted(h for h in os.listdir(dna_dir) if re.match(r"DNA_\w+\.hh?$", h) and h not in
                 ("DNA_documentation.h", "DNA_sdna_types.h", "DNA_genfile.h", "DNA_print.hh", "DNA_sdna_pointers.hh",
                  "DNA_sdna_type_ids.hh", "DNA_array_utils.hh"))
HEADERS += ["BKE_node_legacy_types.hh", "BLI_string_utf8.hh", "BKE_attribute_enums.hh", "RNA_types.hh"]
# Defined in files that cannot be included here, copied by name from where they are.
FROM_TEXT = ["source/blender/nodes/NOD_geometry_nodes_srna.hh", "source/blender/blenkernel/BKE_paint_types.hh",
             "source/blender/blenkernel/BKE_node.hh", "source/blender/blenkernel/BKE_attribute.hh", "source/blender/blenkernel/BKE_paint.hh"]

used, defined = set(), set()
for path in glob.glob(here + "/*.blood"):
    if os.path.basename(path) == "constants.blood":
        continue
    text = re.sub(r"//.*", "", open(path).read())
    text = re.sub(r'"(?:[^"\\]|\\.)*"', '""', text)
    defined |= set(re.findall(r"\bconst (\w+)", text))
    if re.match(r"(versions_|upgrade|settle)", os.path.basename(path)):
        used |= set(re.findall(r"(?<![.\w])(e?[A-Z][A-Za-z0-9]*_[A-Za-z0-9_]+)\b", text))
names = sorted(used - defined)


def spelled(name):
    head, _, tail = name.partition("_")
    return [name, f"{head}::{tail}"] if re.match(r"[A-Z][a-z]", head) else [name]


work = tempfile.mkdtemp()
values = {}
todo = {n: spelled(n) for n in names}
while todo:
    lines = ["#define DNA_DEPRECATED_ALLOW", "#include <cstdio>"] + [f'#include "{h}"' for h in HEADERS]
    lines += ["using namespace blender;", "using namespace blender::bke;", "int main() {"]
    lines += [f'printf("{n} %lld\\n", (long long)({s[0]}));' for n, s in todo.items()] + ["}"]
    open(work + "/c.cc", "w").write("\n".join(lines))
    r = subprocess.run(["clang++", *FLAGS, work + "/c.cc", "-o", work + "/c"], capture_output=True, text=True)
    if r.returncode == 0:
        out = subprocess.run([work + "/c"], capture_output=True, text=True, check=True).stdout
        values.update((a, int(b)) for a, b in (x.split() for x in out.splitlines()))
        break
    bad = {re.match(r'printf\("(\w+)', lines[int(m) - 1]).group(1) for m in re.findall(r"c\.cc:(\d+):\d+: error", r.stderr)
           if lines[int(m) - 1].startswith("printf")}
    if not bad:
        sys.exit(r.stderr[:3000])
    for n in bad:
        todo[n].pop(0)
        if not todo[n]:
            del todo[n]
missing = [n for n in names if n not in values]
for n in list(missing):
    # An enum in a header that needs more than the headers: count its lines.
    head, _, tail = n.partition("_")
    for path in FROM_TEXT:
        text = re.sub(r"/\*.*?\*/|//[^\n]*", "", open(os.path.join(src, path)).read(), flags=re.S)
        for m in re.finditer(rf"#define {n} \(?(-?\w+)\)?\s*$", text, re.M):
            values[n] = int(m.group(1), 0)
        for m in re.finditer(r"enum (?:class )?(\w*)[^{;]*\{(.*?)\}", text, re.S):
            at, found = -1, None
            for item in m.group(2).split(","):
                k = re.match(r"\s*(\w+)\s*(?:=\s*(.+))?$", item.strip(), re.S)
                if not k:
                    continue
                at = eval(k.group(2), {}) if k.group(2) and re.match(r"^[\d\s<|()x]+$", k.group(2)) else at + 1
                if k.group(1) == n or (m.group(1) == head and k.group(1) == tail):
                    found = at
            if found is not None:
                values[n] = found
missing = [n for n in names if n not in values]
with open(here + "/constants.blood", "w") as f:
    f.write("// SPDX-License-Identifier: GPL-3.0-or-later\n")
    f.write("// Written by tools/gen_constants.py from the headers of Blender 5.3.1. Do not edit.\n")
    f.write("namespace blendfile\n\n")
    for n in sorted(values):
        f.write(f"priv const {n}: i64 = {values[n]}\n")
print(len(values), "constants;", "not found:", " ".join(missing) or "none")
