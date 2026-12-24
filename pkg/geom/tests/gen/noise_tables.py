# SPDX-License-Identifier: GPL-3.0-or-later
"""Copies the tables of noise_c.cc into noise/legacy_tables.blood, digit for digit.
python3 pkg/geom/tests/gen/noise_tables.py ~/blender-src"""
import os
import re
import sys

src = open(os.path.join(sys.argv[1], "source/blender/blenlib/intern/noise_c.cc")).read()


def table(name):
    body = src[src.index(name):]
    body = body[body.index("= {") + 3:body.index("};")]
    return re.findall(r"-?0x[0-9A-Fa-f]+|-?\d+\.?\d*(?:e-?\d+)?", re.sub(r"/\*.*?\*/", "", body, flags=re.S))


def write(out, doc, name, kind, items, fmt):
    out.append("\n/// %s\n%sconst %s: [%s; %d] = [" % (doc, "pub " if name == "HASH_UCHAR_512" else "priv ", name, kind, len(items)))
    for i in range(0, len(items), 12):
        out.append("    " + " ".join(fmt(x) + "," for x in items[i:i + 12]))
    out.append("]")


out = ["// SPDX-FileCopyrightText: 2001-2002 NaN Holding BV. All rights reserved.",
       "// SPDX-License-Identifier: GPL-3.0-or-later",
       "// The tables of source/blender/blenlib/intern/noise_c.cc (Blender 5.3.1), written by",
       "// tests/gen/noise_tables.py.", "namespace geom.noise"]


def real(x):
    return x if "." in x or "e" in x else x + ".0"


pnt, byte, vect = table("hashpntf[768]"), table("BLI_noise_hash_uchar_512[512]"), table("hashvectf[768]")
ub, v3 = table("g_perlin_data_ub[512 + 2]"), table("g_perlin_data_v3[512 + 2][3]")
assert [len(t) for t in (pnt, byte, vect, ub, v3)] == [768, 512, 768, 514, 1542], [len(t) for t in (pnt, byte, vect, ub, v3)]
write(out, "`BLI_noise_hash_uchar_512`: a permutation of 0 to 255, twice.", "HASH_UCHAR_512", "u8", byte, lambda x: str(int(x, 16)))
write(out, "`hashpntf`: 256 points in the unit cube.", "HASH_POINTS", "f32", pnt, real)
write(out, "`hashvectf`: 256 unit vectors.", "HASH_VECTORS", "f32", vect, real)
write(out, "`g_perlin_data_ub`: the permutation of Perlin's own noise.", "PERLIN_PERM", "u8", ub, lambda x: str(int(x, 16)))
write(out, "`g_perlin_data_v3`: its gradients.", "PERLIN_GRADS", "f32", v3, real)
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../noise/legacy_tables.blood"), "w").write("\n".join(out) + "\n")
