# SPDX-License-Identifier: GPL-3.0-or-later
"""Draws the small pictures that the checks cut together. Run with any Python that has numpy."""
import os
import struct
import zlib

import numpy

HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fixtures")


def png(name, a):
    h, w, n = a.shape
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = b"".join(b"\0" + a[y].tobytes() for y in range(h))
    with open(os.path.join(HERE, name), "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6 if n == 4 else 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def field(w, h):
    x, y = numpy.meshgrid((numpy.arange(w) + 0.5) / w, (numpy.arange(h) + 0.5) / h)
    return x, y


def draw(w, h, *channels):
    return (numpy.clip(numpy.stack([numpy.broadcast_to(c, (h, w)) for c in channels], 2), 0, 1) * 255 + 0.5).astype(numpy.uint8)


os.makedirs(HERE, exist_ok=True)
x, y = field(64, 48)
# A sunset over stripes: every channel goes from dark to bright.
png("day.png", draw(64, 48, x, 0.15 + 0.8 * y * (1 - x), 0.5 + 0.5 * numpy.sin(x * 19 + y * 7)))
# A lens with a soft edge over nothing.
r = numpy.hypot((x - 0.45) * 4 / 3, y - 0.55)
png("lens.png", draw(64, 48, 1 - r, 0.3 + 0.7 * y, 0.9 * x, 1.35 - 3 * r))
x, y = field(24, 40)
png("card.png", draw(24, 40, numpy.where((x * 6).astype(int) % 2 == (y * 10).astype(int) % 2, 0.9, 0.2), 0.8 * y, 0.6 - 0.5 * x, numpy.where(y > 0.5, 1.0, 0.6)))
x, y = field(64, 48)
for i in range(8):
    on = numpy.hypot((x - 0.1 - 0.11 * i) * 4 / 3, y - 0.5) < 0.2
    png("run%d.png" % (i + 1), draw(64, 48, numpy.where(on, 0.95, 0.1 + 0.1 * i), numpy.where(on, 0.6, y * 0.6), numpy.where(on, 0.1, 0.35)))


def wave(name, rate, *channels):
    """A sound of 16 bits a sample."""
    data = (numpy.stack(channels, 1) * 32767).astype("<i2").tobytes()
    n = len(channels)
    with open(os.path.join(HERE, name), "wb") as f:
        f.write(b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, n, rate, rate * n * 2, n * 2, 16) + b"data" + struct.pack("<I", len(data)) + data)


t = numpy.arange(12000 * 3 // 2) / 12000
wave("tone.wav", 12000, 0.6 * numpy.sin(2 * numpy.pi * (220 + 120 * t) * t))
t = numpy.arange(8000) / 8000
wave("chord.wav", 8000, 0.5 * numpy.sin(2 * numpy.pi * 330 * t) * (1 - t), 0.4 * numpy.sin(2 * numpy.pi * 495 * t) * t)
with open(os.path.join(HERE, "words.txt"), "w") as f:
    f.write("Two lines\nof text")
