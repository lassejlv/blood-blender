# SPDX-License-Identifier: GPL-3.0-or-later
"""Run in Blender 5.3.1. Small files from the writers that do not have a dedicated oracle here."""
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).parent))
import formats

im = formats.image(formats.noise(32, 32), False)
pack = formats.Pack(".dat")
for kind, ext in [("JPEG", "jpg"), ("JPEG2000", "jp2"), ("WEBP", "webp"), ("BMP", "bmp"), ("AVIF", "avif")]:
    file = formats.render_as(im, "test." + ext, file_format=kind, color_mode="RGB")
    assert pack.add(kind, file) is not None
psd = b"8BPS" + struct.pack(">H6xHIIHHIIIH", 1, 3, 2, 3, 8, 3, 0, 0, 0, 0) + bytes(range(18))
assert pack.add("PSD", psd) is not None
dds = b"DDS " + struct.pack("<7I44xII4s20xI16x", 124, 0x81007, 4, 4, 8, 0, 0, 32, 4, b"DXT1", 0x1000) + bytes(8)
assert pack.add("DDS", dds) is not None
pack.save("filetype/cases.pack")
