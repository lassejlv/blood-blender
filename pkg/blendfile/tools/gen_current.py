# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes current.blood: the struct catalogue of Blender 5.3.1, taken from a file it saved without packing.

python3 -I tools/gen_current.py fixtures/plain.blend current.blood      (needs the zstd program)
"""
import base64
import struct
import subprocess
import sys

data = open(sys.argv[1], "rb").read()
assert data[:17] == b"BLENDER17-01v0503"
at = 17
while True:
    code, nr, old, size, count = struct.unpack_from("<4siQqq", data, at)
    at += 32
    if code == b"DNA1":
        dna = data[at:at + size]
        break
    at += size
packed = subprocess.run(["zstd", "-19", "-c"], input=dna, stdout=subprocess.PIPE, check=True).stdout
text = base64.b64encode(packed).decode()
with open(sys.argv[2], "w") as f:
    f.write("// SPDX-License-Identifier: GPL-3.0-or-later\n")
    f.write("// Written by tools/gen_current.py. Do not edit.\n")
    f.write("namespace blendfile\n\n")
    f.write(f"/// The `DNA1` block of Blender 5.3.1, {len(dna)} bytes, packed with zstd, as base64.\n")
    f.write(f'priv const CURRENT_DNA: str = "{text}"\n')
print(len(dna), len(text))
