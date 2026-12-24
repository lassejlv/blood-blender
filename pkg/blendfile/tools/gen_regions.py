# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes regions.blood: which regions each editor of Blender 5.3.1 has.

python3 tools/gen_regions.py ~/blender-src
"""
import glob
import os
import re
import sys

root = os.path.join(sys.argv[1], "source/blender")
dna = open(root + "/makesdna/DNA_screen_types.h").read() + open(root + "/makesdna/DNA_space_enums.h").read()
numbers = {k: int(v) for k, v in re.findall(r"\b((?:RGN_TYPE|SPACE)_\w+) = (\d+)", dna)}
found = {}
for path in sorted(glob.glob(root + "/editors/space_*/space_*.cc")):
    text = open(path).read()
    for part in re.split(r"st->spaceid = ", text)[1:]:
        space = numbers[re.match(r"\w+", part).group(0)]
        # Up to the end of the function.
        part = part[:part.index("\n}\n")]
        kinds = {numbers[k] for k in re.findall(r"art->regionid = (RGN_TYPE_\w+)", part)}
        if "ED_area_type_hud" in part:
            kinds.add(numbers["RGN_TYPE_HUD"])
        for more in re.findall(r"= (\w+_region_type_\w+|ED_\w+_region\w*)\(", part):
            print("look at", os.path.basename(path), more)
        found[space] = sorted(found.get(space, set()) | kinds if space in found else kinds)
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "regions.blood")
with open(out, "w") as f:
    f.write("// SPDX-License-Identifier: GPL-3.0-or-later\n")
    f.write("// Written by tools/gen_regions.py from the editors of Blender 5.3.1. Do not edit.\n")
    f.write("namespace blendfile\n\n/// The number of an editor, and a bit for each type of region it has.\n")
    f.write(f"priv const REGIONS: [(i64, i64); {len(found)}] = [\n")
    for space, kinds in sorted(found.items()):
        f.write(f"    ({space}, {sum(1 << k for k in kinds)}),\n")
    f.write("]\n")
print({s: k for s, k in sorted(found.items())})
