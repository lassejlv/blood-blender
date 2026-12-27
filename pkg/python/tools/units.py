# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes lib/_bpy/units.json from the tables in Blender's source/blender/blenkernel/intern/unit.cc, which a C++ compiler
evaluates, because their factors are products of single precision numbers.

python3 pkg/python/tools/units.py ~/blender-src"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
MAIN = r"""
#include <cstdio>
static void text(const char *s) { if (s) { printf("\""); for (; *s; s++) { if (*s == '"' || *s == '\\') putchar('\\'); putchar(*s); } printf("\""); } else printf("null"); }
int main() {
  printf("[");
  for (int s = 0; s < 3; s++) {
    printf(s ? ",\n[" : "[");
    for (int t = 0; t < 16; t++) {
      const bUnitCollection *c = bUnitSystems[s][t];
      if (t) printf(",\n");
      if (!c) { printf("null"); continue; }
      printf("{\"base\": %d, \"units\": [", c->base_unit);
      for (const bUnitDef *u = c->units; u->name; u++) {
        if (u != c->units) printf(",\n");
        printf("["); text(u->name); printf(", "); text(u->name_plural); printf(", "); text(u->name_short); printf(", "); text(u->name_alt);
        printf(", %.17g, %.17g, %d]", u->scalar, u->bias, u->flag);
      }
      printf("]}");
    }
    printf("]");
  }
  printf("]\n");
}
"""

with open(os.path.join(sys.argv[1], "source/blender/blenkernel/intern/unit.cc"), encoding="utf-8") as f:
    s = f.read()
symbols = os.path.join(sys.argv[1], "source/blender/blenlib")
symbols = next(os.path.join(symbols, n) for n in sorted(os.listdir(symbols)) if n.startswith("BLI_string_utf8_symbols"))
with open(symbols, encoding="utf-8") as f:
    names = "\n".join(re.findall(r"^#\s*define BLI_STR_UTF8_.*$", f.read(), re.M))
start = min(s.index("#define UN_SC_KM"), s.index("struct bUnitDef"))
end = s.index("static const bUnitCollection *unit_get_system")
body = "#include <cstddef>\n#include <cmath>\n" + names + "\n#define ARRAY_SIZE(a) (sizeof(a) / sizeof(*(a)))\n#define B_UNIT_TYPE_TOT 16\n" + s[start:end]
with tempfile.TemporaryDirectory() as d:
    path = os.path.join(d, "units.cc")
    with open(path, "w", encoding="utf-8") as f:
        f.write(re.sub(r"static_assert\([^;]*;", "", body) + MAIN)
    subprocess.run(["c++", "-w", "-o", os.path.join(d, "units"), path], check=True)
    out = subprocess.run([os.path.join(d, "units")], check=True, capture_output=True).stdout
with open(os.path.join(HERE, "..", "lib", "_bpy", "units.json"), "wb") as f:
    f.write(out)
