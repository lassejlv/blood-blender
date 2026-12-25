# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes data/*.blood, the files of Blender's color management: python3 tools/tables.py [FOLDER]

They are packed with `zstd` and written as base64, a file each, so that only what a view needs is unpacked."""
import base64
import os
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
folder = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/blender/5.3/datafiles/colormanagement")
out = os.path.join(here, "..", "data")
os.makedirs(out, exist_ok=True)
names = ["config.ocio"] + ["%s/%s" % (d, f) for d in ("filmic", "luts") for f in sorted(os.listdir(os.path.join(folder, d)))]
arms = []
for name in names:
    data = subprocess.run(["zstd", "-19", "--ultra", "-22", "-c", os.path.join(folder, name)], stdout=subprocess.PIPE, check=True).stdout
    word = "".join(c if c.isalnum() else "_" for c in os.path.basename(name)).upper()
    with open(os.path.join(out, word.lower() + ".blood"), "w") as f:
        f.write("// SPDX-License-Identifier: GPL-3.0-or-later\n// Written by tools/tables.py from %s of Blender 5.3.1.\n\nnamespace color_tables\n\n" % name)
        f.write('const %s: str = "%s"\n' % (word, base64.b64encode(data).decode()))
    arms.append('        "%s" => %s,\n' % (os.path.basename(name), word))
with open(os.path.join(here, "..", "tables.blood"), "w") as f:
    f.write("""// SPDX-License-Identifier: GPL-3.0-or-later
// Written by tools/tables.py. The files are those of release/datafiles/colormanagement of Blender 5.3.1:
// its OpenColorIO configuration, AgX by Troy Sobotka and Eary Chow, Filmic by Troy Sobotka, and the
// Khronos PBR Neutral table.

namespace color_tables

/// A file of Blender's color management by its name, without the folder, or nothing when there is none.
///
///     let text = color_tables.file("config.ocio")
pub fn file(name: str) -> Option<Vec<u8>> {
    let packed = match name {
%s        _ => return .None,
    }
    let bytes = std.enc.base64_decode_vec(packed, .Standard) ?? []
    .Some(std.compress.zstd.decompress(bytes, 8388608) ?? [])
}
""" % "".join(arms))
with open(os.path.join(here, "..", "tables_tests.blood"), "w") as f:
    f.write("""// SPDX-License-Identifier: GPL-3.0-or-later

namespace color_tables

test "the configuration and a table come out whole" {
    let .Some(config) = file("config.ocio") else { assert false; return }
    assert config.len() == %d && file("nothing") is .None
    let .Some(table) = file("AgX_Base_sRGB.cube") else { assert false; return }
    assert table.len() == %d
}
""" % (os.path.getsize(os.path.join(folder, "config.ocio")), os.path.getsize(os.path.join(folder, "luts/AgX_Base_sRGB.cube"))))
