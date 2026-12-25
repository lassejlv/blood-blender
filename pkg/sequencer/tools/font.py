# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes mono_font.blood from the font that Blender has for text strips without one."""
import base64
import os

d = open(os.path.expanduser('~/blender/5.3/datafiles/fonts/DejaVuSansMono.woff2'), 'rb').read()
open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mono_font.blood"), "w").write('''// SPDX-License-Identifier: Bitstream-Vera
// Made by tools/font.py from DejaVuSansMono.woff2 of Blender 5.3.1, which is DejaVu Sans Mono: Copyright (c) 2003 by
// Bitstream, Inc., (c) 2006 by Tavmjong Bah, and changes of the DejaVu fonts team, which are in the public domain.

namespace sequencer

/// Blender's own monospaced font, a WOFF2 file in base64. It is here because Blood puts no files into a program.
pub fn mono_font() -> str { "%s" }
''' % base64.b64encode(d).decode())
