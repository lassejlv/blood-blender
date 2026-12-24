# SPDX-License-Identifier: GPL-3.0-or-later
"""fixtures/glyphs.txt: outlines of single characters, as a text object turned into a curve has them.

The letters of the default font are written out. For the thousands of others there is one number each, a
hash of every handle, point and handle type, so that the tests can still ask for the very same bits.
"""
import os
import random
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fixture_lib import *

FONTS = os.path.join(bpy.utils.system_resource("DATAFILES"), "fonts")
scene = bpy.context.scene.collection
cu = bpy.data.curves.new("glyph", "FONT")
ob = bpy.data.objects.new("glyph", cu)
scene.objects.link(ob)
builtin = cu.font


def splines(char):
    """(left, co, right, left types, right types) of every spline."""
    cu.body = char
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    out = []
    for s in ev.to_curve(dg).splines:
        n = len(s.bezier_points)
        rows = []
        for key in ("handle_left", "co", "handle_right"):
            v = np.zeros(n * 3, np.float32)
            s.bezier_points.foreach_get(key, v)
            rows.append(v.reshape(n, 3)[:, :2])
        for key in ("handle_left_type", "handle_right_type"):
            v = np.zeros(n, np.int32)
            s.bezier_points.foreach_get(key, v)
            rows.append(v)
        out.append(rows)
    ev.to_curve_clear()
    return out


def fnv(data):
    h = 0x811C9DC5
    for b in data:
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def digest(found):
    data = b""
    for left, co, right, tl, tr in found:
        data += struct.pack("<I", len(co))
        data += np.concatenate([left, co, right], 1).astype("<f4").tobytes()
        data += np.stack([tl, tr], 1).astype("u1").tobytes()
    return fnv(data)


def hashes(w, codes):
    """0 for a character that Blender has no glyph for, which it shows as a box."""
    box = digest(splines(chr(0x10FFFF)))
    out = []
    for c in codes:
        h = digest(splines(chr(c)))
        out.append(0 if h == box else h)
    # runs of codes: first, count
    runs = []
    for c in codes:
        if runs and runs[-1][0] + runs[-1][1] == c:
            runs[-1][1] += 1
        else:
            runs.append([c, 1])
    w.i("runs", runs)
    w.i("hashes", out)
    return sum(1 for h in out if h)


w = Writer("glyphs.txt")
for name, codes in (("ascii", range(0x21, 0x7F)), ("accents", [0xE9, 0xE5, 0xF8, 0xFC, 0xC5, 0xD8, 0xDF, 0xE6, 0xF1, 0xE7])):
    w.case(name)
    w.i("codes", list(codes))
    offsets, points, types = [0], [], []
    counts = []
    for c in codes:
        found = splines(chr(c))
        counts.append(len(found))
        for left, co, right, tl, tr in found:
            offsets.append(offsets[-1] + len(co))
            points.append(np.concatenate([left, co, right], 1).ravel())
            types.append(np.stack([tl, tr], 1).ravel())
    w.i("splines", counts)
    w.i("offsets", offsets)
    w.f("points", np.concatenate(points))
    w.i("types", np.concatenate(types))

r = random.Random(5)
w.case("builtin")
codes = sorted(set(list(range(1, 0x250)) + list(range(0x250, 0x3400, 3)) + [c for c in range(0x3400, 0xD7A4, 211)]
                   + list(range(0xE000, 0xFFFE, 37)) + list(range(0xFB1D, 0xFDFF, 5)) + list(range(0x10000, 0x20000, 97))
                   + list(range(0x1F300, 0x1FAFF, 9)) + list(range(0x20000, 0x2A6DF, 1201)))
               - {0x0A, 0x0D} - set(range(0xD800, 0xE000)))
print("builtin", len(codes), "characters,", hashes(w, codes), "with a glyph")

for file in sorted(os.listdir(FONTS)):
    cu.font = bpy.data.fonts.load(os.path.join(FONTS, file))
    w.case(os.path.splitext(file)[0].replace(" ", "_"))
    from_font = [c for c in range(0x21, 0x2FFF, 61 if "CJK" in file else 23)]
    extra = {"Arabic": range(0x621, 0x64B), "Hebrew": range(0x5D0, 0x5EB), "Devanagari": range(0x904, 0x940),
             "Bengali": range(0x985, 0x9C0), "Thai": range(0xE01, 0xE3A), "Emoji": range(0x1F600, 0x1F640),
             "CJK": range(0x4E00, 0x9FFF, 397), "Math": range(0x2200, 0x2240), "Symbols": range(0x2600, 0x2640),
             "Tamil": range(0xB85, 0xBBA), "Telugu": range(0xC05, 0xC3A), "Georgian": range(0x10D0, 0x10F0),
             "Kannada": range(0xC85, 0xCBA), "Khmer": range(0x1780, 0x17B4), "Malayalam": range(0xD05, 0xD3A),
             "Myanmar": range(0x1000, 0x102B), "Ethiopic": range(0x1200, 0x1249), "Gujarati": range(0xA85, 0xABA),
             "Gurmukhi": range(0xA05, 0xA3A), "Armenian": range(0x531, 0x557), "Javanese": range(0xA984, 0xA9B3)}
    codes = set(from_font) | set(range(0x21, 0x7F))
    for key, more in extra.items():
        if key in file:
            codes |= set(more)
    print(file, hashes(w, sorted(codes)), "of", len(codes))
cu.font = builtin
w.close()
