# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes renames.blood from Blender's makesdna/intern/dna_rename_defs.h.

python3 tools/gen_renames.py ~/blender-src > renames.blood
"""
import re
import sys

text = open(sys.argv[1] + "/source/blender/makesdna/intern/dna_rename_defs.h").read()
structs = re.findall(r"^DNA_STRUCT_RENAME\((\w+), (\w+)\)", text, re.M)
members = re.findall(r"^DNA_STRUCT_RENAME_MEMBER\((\w+), (\w+), (\w+)\)", text, re.M)
print("// SPDX-License-Identifier: GPL-3.0-or-later")
print("// Written by tools/gen_renames.py from makesdna/intern/dna_rename_defs.h of Blender 5.3.1. Do not edit.")
print("namespace blendfile\n")
print("/// Structs whose name in files differs from the name in the source: in the file, in the source.")
print(f"priv const STRUCT_RENAMES: [Rename; {len(structs)}] = [")
for old, new in structs:
    print(f'    Rename {{ owner: "", old: "{old}", new: "{new}" }},')
print("]\n")
print("/// Fields likewise. `owner` is the struct's name in the source.")
print(f"priv const FIELD_RENAMES: [Rename; {len(members)}] = [")
for owner, old, new in members:
    print(f'    Rename {{ owner: "{owner}", old: "{old}", new: "{new}" }},')
print("]")
