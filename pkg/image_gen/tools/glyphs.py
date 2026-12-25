# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes glyphs.blood: what the color grid prints with, drawn by the real Blender.

    blender -b --factory-startup -P pkg/image_gen/tools/glyphs.py
"""
import base64
import os
import subprocess

import blf
import imbuf
import numpy

TEXT = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
MONO, SIZE, PEN = 1, 54.0, 20
WIDTH, HEIGHT = 120, 90


def draw(text):
    im = imbuf.new((WIDTH, HEIGHT))
    blf.size(MONO, SIZE)
    blf.color(MONO, 1, 1, 1, 1)
    blf.position(MONO, PEN, PEN, 0)
    with blf.bind_imbuf(MONO, im):
        blf.draw_buffer(MONO, text)
    with im.with_buffer() as b:
        return numpy.array(b).reshape(HEIGHT, WIDTH, 4)[:, :, 3].copy()


glyphs = numpy.stack([draw(c) for c in TEXT])
_, ys, xs = numpy.nonzero(glyphs)
x, y, w, h = int(xs.min()), int(ys.min()), int(numpy.ptp(xs)) + 1, int(numpy.ptp(ys)) + 1
pair = draw("AI")
advance = next(a for a in range(1, 60) if (numpy.maximum(glyphs[0], numpy.roll(glyphs[8], a, 1)) == pair).all())
packed = subprocess.run(["zstd", "-19", "-c"], input=glyphs[:, y:y + h, x:x + w].tobytes(), stdout=subprocess.PIPE, check=True).stdout
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../glyphs.blood"), "w") as f:
    f.write(f"""// SPDX-License-Identifier: GPL-3.0-or-later
// Written by tools/glyphs.py: "{TEXT}" of DejaVu Sans Mono at size {SIZE:g}, as Blender 5.3.1 draws them.

namespace image_gen

const GLYPH_WIDTH: i64 = {w}
const GLYPH_HEIGHT: i64 = {h}
/// From the pen to the lower left corner of a glyph.
const GLYPH_X: i64 = {x - PEN}
const GLYPH_Y: i64 = {y - PEN}
const ADVANCE: i64 = {advance}
/// How much of each pixel is covered, a byte each, bottom row first.
const GLYPHS: str = "{base64.b64encode(packed).decode()}"
""")
