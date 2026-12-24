# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes defaults.blood: what `MEM_new<T>()` puts into each DNA struct, as Blender's headers say.

python3 tools/gen_defaults.py ~/blender-src fixtures/plain.blend defaults.blood

A small C++ program includes the DNA headers, makes one of each struct and prints its bytes. Only
structs that do not start as all zeros are kept.
"""
import os
import re
import struct
import subprocess
import sys
import tempfile

src, blend, target = sys.argv[1:4]
dna_dir = os.path.join(src, "source/blender/makesdna")
FLAGS = ["-std=c++20", "-funsigned-char", "-w", "-I" + dna_dir] + [
    "-I" + os.path.join(src, d) for d in (
        "source/blender/blenlib", "source/blender/blenkernel", "intern/guardedalloc", "intern/atomic",
        "extern/fmtlib/include", "source/blender/makesrna", "source/blender/nodes")]


def catalogue(path):
    """The names and sizes of the structs in the DNA1 block, by their stored names."""
    data = open(path, "rb").read()
    at = 17
    while True:
        code, nr, old, size, count = struct.unpack_from("<4siQqq", data, at)
        at += 32
        if code == b"DNA1":
            d = data[at:at + size]
            break
        at += size
    p = 8
    n = struct.unpack_from("<i", d, p)[0]
    p += 4
    for _ in range(n):
        p = d.index(b"\0", p) + 1
    p = (p + 3) & ~3
    assert d[p:p + 4] == b"TYPE"
    n = struct.unpack_from("<i", d, p + 4)[0]
    p += 8
    types = []
    for _ in range(n):
        e = d.index(b"\0", p)
        types.append(d[p:e].decode())
        p = e + 1
    p = (p + 3) & ~3
    sizes = struct.unpack_from(f"<{n}h", d, p + 4)
    p += 4 + 2 * n + 2 * (n & 1)
    assert d[p:p + 4] == b"STRC"
    n = struct.unpack_from("<i", d, p + 4)[0]
    p += 8
    out = {}
    for _ in range(n):
        t, m = struct.unpack_from("<hh", d, p)
        p += 4 + 4 * m
        out[types[t]] = sizes[t]
    return out


renames = dict(re.findall(r"^DNA_STRUCT_RENAME\((\w+), (\w+)\)", open(dna_dir + "/intern/dna_rename_defs.h").read(), re.M))
renames.update({"Screen": "bScreen", "Group": "Collection", "GroupObject": "CollectionObject"})
structs = {renames.get(n, n): s for n, s in catalogue(blend).items() if n != "raw_data"}
headers = sorted(h for h in os.listdir(dna_dir) if re.match(r"DNA_\w+_types\.h$", h) and h != "DNA_sdna_types.h")

work = tempfile.mkdtemp()


def compile_and_run(names):
    code = ["#define DNA_DEPRECATED_ALLOW", "#include <cstdio>", "#include <cstring>", "#include <cstdlib>", "#include <new>"]
    code += [f'#include "{h}"' for h in headers]
    code.append("using namespace blender;")
    code.append("template<typename T> void show(const char *name) {")
    code.append("  void *m = aligned_alloc(64, (sizeof(T) + 63) / 64 * 64); memset(m, 0, sizeof(T)); T *t = new (m) T{};")
    code.append('  printf("%s %zu ", name, sizeof(T)); for (size_t i = 0; i < sizeof(T); i++) printf("%02x", ((unsigned char *)t)[i]); printf("\\n"); }')
    # Constructors that the headers only announce: `= default`, or one that makes runtime data.
    code.append("namespace blender { AssetWeakReference::AssetWeakReference() = default; AssetShelfSettings::AssetShelfSettings() = default;")
    code.append("Editing::Editing() {} Editing::~Editing() {} AssetWeakReference::~AssetWeakReference() {} AssetShelfSettings::~AssetShelfSettings() {} }")
    code.append("int main() {")
    code += [f'  show<{n}>("{n}");' for n in names]
    code.append("}")
    path = os.path.join(work, "d.cc")
    open(path, "w").write("\n".join(code))
    r = subprocess.run(["clang++", *FLAGS, "-ferror-limit=0", path, "-o", work + "/d"],
                       capture_output=True, text=True)
    if r.returncode:
        return None, r.stderr
    return subprocess.run([work + "/d"], capture_output=True, text=True, check=True).stdout, ""


names = sorted(structs)
while True:
    text, errors = compile_and_run(names)
    if text is not None:
        break
    lines = open(work + "/d.cc").read().split("\n")
    bad = set()
    for m in re.finditer(r"d\.cc:(\d+):\d+: (?:error|note: in instantiation)", errors):
        k = re.search(r'show<(\w+)>\("', lines[int(m.group(1)) - 1])
        if k:
            bad.add(k.group(1))
    # Constructors that are not in the headers.
    bad |= set(re.findall(r"in function `(?:void show<blender::|blender::\w+::)(\w+)", errors)) & set(names)
    if not bad:
        sys.exit(errors[:4000])
    print("left out:", " ".join(sorted(bad)))
    names = [n for n in names if n not in bad]

rows = []
for line in text.splitlines():
    name, size, data = line.split()
    size = int(size)
    if size != structs[name]:
        print("size differs:", name, size, structs[name])
        continue
    raw = bytes.fromhex(data)
    if any(raw):
        # Runs of bytes that are not zero: offset:hex
        runs, i = [], 0
        while i < size:
            if raw[i] == 0:
                i += 1
                continue
            j = i
            while j < size and any(raw[j:j + 4]):
                j += 1
            runs.append(f"{i}:{raw[i:j].hex()}")
            i = j
        rows.append((name, " ".join(runs)))
with open(target, "w") as f:
    f.write("// SPDX-License-Identifier: GPL-3.0-or-later\n")
    f.write("// Written by tools/gen_defaults.py from the headers in makesdna of Blender 5.3.1. Do not edit.\n")
    f.write("namespace blendfile\n\n")
    f.write("priv struct Default { name: str, runs: str }\n\n")
    f.write("/// What a new struct holds where it is not zero: offsets and bytes in hex.\n")
    f.write(f"priv const DEFAULTS: [Default; {len(rows)}] = [\n")
    for name, runs in rows:
        f.write(f'    Default {{ name: "{name}", runs: "{runs}" }},\n')
    f.write("]\n")
print(len(names), "structs,", len(rows), "with values")
