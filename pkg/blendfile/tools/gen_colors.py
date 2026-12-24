# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes colors.blood: the names of the colour spaces that Blender 5.3.1 comes with.

python3 tools/gen_colors.py ~/blender-src
"""
import os
import re
import sys

text = open(os.path.join(sys.argv[1], "release/datafiles/colormanagement/config.ocio")).read()
roles = re.search(r"^roles:\n(.*?)^\S", text, re.S | re.M).group(1)
roles = re.findall(r"^  (\w+): (.+)$", roles, re.M)
data = dict(roles)["data"]
spaces = []
for part in re.split(r"!<ColorSpace>\n", text)[1:]:
    part = part.split("!<")[0]
    name = re.search(r"^    name: (.+)$", part, re.M).group(1).strip('"')
    aliases = re.search(r"^    aliases: \[(.*)\]$", part, re.M)
    aliases = [a.strip().strip('"') for a in aliases.group(1).split(", ")] if aliases else []
    interop = re.search(r"^    interop_id: (.+)$", part, re.M)
    interop = interop.group(1) if interop else ""
    if name == data:
        interop = "data"
    spaces.append((name, aliases, interop))


def owner(wanted):
    return next((s[0] for s in spaces if wanted.lower() in [n.lower() for n in [s[0], *s[1]]]), None)


out = """// SPDX-License-Identifier: GPL-3.0-or-later
// Written by tools/gen_colors.py from config.ocio of Blender 5.3.1. Do not edit.
namespace blendfile

/// `names` has the name and then the others it goes by, between bars, in small letters.
priv struct ColorSpace { name: str, names: str, interop: str }

"""
out += f"priv const COLOR_SPACES: [ColorSpace; {len(spaces)}] = [\n"
for name, aliases, interop in spaces:
    # Only the space that owns an id gives it out.
    mine = interop if interop == "data" or interop and owner(interop) == name else ""
    names = "|" + "|".join(dict.fromkeys(n.lower() for n in [name, *aliases])) + "|"
    out += f'    ColorSpace {{ name: "{name}", names: "{names}", interop: "{mine}" }},\n'
out += "]\n\n/// Names that stand for whatever the configuration says.\n"
out += f"priv const COLOR_ROLES: [str; {len(roles)}] = [\n    " + ", ".join(f'"{r[0]}"' for r in roles) + ",\n]\n"
open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "colors.blood"), "w").write(out)
