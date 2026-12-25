# SPDX-License-Identifier: GPL-3.0-or-later
"""What the zlib inside Blender 5.3.1 makes of some data: fixtures/zlib.txt.

    ~/blender/blender --background --factory-startup --python zlib_cases.py

Each line has the kind of data, its length, the level, 1 for Z_FILTERED, and the length and CRC-32 of the stream."""
import os
import zlib


def data(kind, n):
    out, x = bytearray(), 12345
    for i in range(n):
        x = (x * 1103515245 + 12345) & 0x7FFFFFFF
        r = x >> 16
        if kind == "noise":
            out.append(r & 255)
        elif kind == "words":
            out.append(b"the cube and the light "[(i + (r % 97 == 0) * (r >> 4)) % 23])
        elif kind == "slope":
            out.append(((i >> 3) + (r & 1)) & 255)
        else:
            out.append(0 if r % 50 else r & 15)
    return bytes(out)


lines = []
for kind in ("noise", "words", "slope", "flat"):
    for n in (0, 1, 2, 5, 300, 9000, 150000):
        d = data(kind, n)
        for level in range(1, 10):
            for strategy in (0, 1):
                c = zlib.compressobj(level, 8, 15, 8, strategy)
                z = c.compress(d) + c.flush()
                lines.append("%s %d %d %d %d %d" % (kind, n, level, strategy, len(z), zlib.crc32(z)))
print(zlib.ZLIB_RUNTIME_VERSION)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures", "zlib.txt"), "w") as f:
    f.write("\n".join(lines) + "\n")
