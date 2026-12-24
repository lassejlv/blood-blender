# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes bfont.blood, Blender's own font for texts: python3 pkg/curve_edit/tools/bfont.py [BLENDER_SOURCE]"""
import base64
import os
import sys

source = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/blender-src")
with open(os.path.join(source, "release/datafiles/bfont.pfb"), "rb") as f:
    text = base64.b64encode(f.read()).decode()
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../bfont.blood"), "w") as out:
    out.write(f"""// SPDX-License-Identifier: GPL-3.0-or-later
// Written by tools/bfont.py from release/datafiles/bfont.pfb of Blender 5.3.1.

namespace curve_edit

/// The font a text has when no other is chosen, as base64.
const BFONT: str = "{text}"

/// The bytes of Blender's own font.
pub fn builtin_font() -> Vec<u8> {{ std.enc.base64_decode_vec(BFONT, .Standard) ?? [] }}
""")
