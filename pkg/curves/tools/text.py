# SPDX-License-Identifier: GPL-3.0-or-later
"""fixtures/text.txt: text objects turned into curves, with every setting of the layout.

`first` has the first point of the first splines, to see where a difference starts. `digest` is a hash of
everything, to the last bit. Cursors and selections come out of the memory of Blender's edit mode, as Python
has no name for them, and go to fixtures/cursor.txt.
"""
import ctypes
import os
import random
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from text_lib import *

w = start("text.txt")

def result(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    data, first, count = b"", [], 0
    for s in ev.to_curve(dg).splines:
        poly = s.type == "POLY"
        points = s.points if poly else s.bezier_points
        rows = []
        for key in ("co",) if poly else ("handle_left", "co", "handle_right"):
            v = np.zeros(len(points) * (4 if poly else 3), np.float32)
            points.foreach_get(key, v)
            rows.append(v.reshape(len(points), -1)[:, :2])
        count += 1
        first += list(rows[0 if poly else 1][0])
        data += struct.pack("<IBB", len(points), poly, s.material_index)
        data += np.concatenate(rows, 1).astype("<f4").tobytes()
    ev.to_curve_clear()
    w.i("splines", [count])
    w.f("first", first[:12])
    w.i("digest", [fnv(data)])


def case(*args, **kw):
    ob = make(*args, **kw)
    result(ob)
    bpy.data.objects.remove(ob)


# every font of fixtures/fonts, and its size
for f, body in [("plain.ttf", "The quick, brown éåøü 'fox' (1+2=3) ßæ~_ x\u0301y\u0323\u0308 \ue000\u4e00"), ("bold.ttf", "Wide & bold é"),
                ("packed.woff", "abcABCéÅgQ&@ß1 z"), ("varying.ttf", "abcABCéÅgQ&@ß1 z"), ("beyond.ttf", "abcABCéÅgQ&@ß1 z"),
                ("slanted.ttf", "abcABCéÅgQ&@ß1 z"), ("spaced.ttf", "abcABCéÅgQ&@ß1 z"), ("wide.ttf", "abcABCéÅgQ&@ß1 z"),
                ("names.otf", "abcABCéÅgQ&@ß1 z"), ("leaning.otf", "ab Ag x"), ("keyed.otf", "Ag永愛あ한1가 B"), ("second.otf", "abAg1 z"),
                ("parts.ttf", "abcdefghijk l"), ("map_mac.ttf", "abcdefghijk l"), ("map_symbol.ttf", "abc\uf061\uf062\uf063 l"),
                ("map_wide.ttf", "abc\U0001F600d"), ("map_names.ttf", "AéЖ\U0001F600Δ∆BC-\u00adßzDE"), ("made.pfa", "ABaáä\u00b4 ЖCx"),
                ("made.pfb", "ABaáä\u00b4 ЖCx")]:
    case("font_" + f, body, fonts=(f,))
    case("caps_" + f, body.lower() + "\n" + body, fonts=(f,), align_y="BOTTOM", boxes=[(0, 0, 0, 40)], styles=[(0, 0, 8)] * (2 * len(body) + 1))

LOREM = "Sphinx of black quartz, judge my vow. Well-known pack my box  with five dozen liquor jugs."
LINES = "One\nTwo lines\n\n  and a longer third-line \nend "
FONTS = ("plain.ttf", "bold.ttf", None, "varying.ttf")
for ax in ALIGN_X:
    for ay in ALIGN_Y:
        case("free_%s_%s" % (ax, ay), LINES, align_x=ax, align_y=ay, space_line=1.3, offset_x=0.2, offset_y=-0.35)
        case("box_%s_%s" % (ax, ay), LOREM, align_x=ax, align_y=ay, boxes=[(0.5, -1, 7.3, 9)], size=0.8)
    for o in OVERFLOW:
        case("over_%s_%s" % (ax, o), LOREM, align_x=ax, align_y="CENTER", overflow=o, boxes=[(-1, 0.3, 6, 3.1)])
        case("wide_%s_%s" % (ax, o), "Unbreakable words " + LINES, align_x=ax, overflow=o, boxes=[(0, 0, 3.4, 0)])
        case("high_%s_%s" % (ax, o), LINES, align_x=ax, align_y="BOTTOM", overflow=o, boxes=[(0, 0, 0, 2.2)])
        case("many_%s_%s" % (ax, o), LOREM + "\n" + LOREM, align_x=ax, align_y="CENTER", overflow=o, size=0.7,
             boxes=[(0, 0, 5, 3), (6, 1, 4, 4), (0, -5, 7, 2.5)])
case("many_empty", "Few words", boxes=[(0, 0, 5, 3), (6, 1, 4, 4)], align_y="BOTTOM_BASELINE", align_x="RIGHT")
case("one_word", "Incomprehensibilities", boxes=[(0, 0, 4, 2)], overflow="SCALE")
case("dash_first", "- a -- b--- c-d-e-f-g-h - ", boxes=[(0, 0, 2, 0)])
case("tabs", "a\tb\tcc\tddd\te\n\tx\t\ty", size=1.4, offset_x=0.3)
case("only_spaces", "   \n  ")
case("empty", "")
case("controls", "a\x01b\x0dc\x10d\x13e")
case("missing", "a\ue123b é中", fonts=("bold.ttf",), shear=0.4, underline_height=0.2, styles=[(0, 0, 4)] * 6)
case("marks", "e\u0301 e\u0323\u0301\u0308\u0302 \u0301x \u0327g\u0323\u0323 A\u0301\n\u0301A\u0308", styles=[(0, 0, 0)] * 9 + [(0, 0, 8)] * 16)
r = random.Random(3)
for i in range(60):
    body = r.choice([LOREM, LINES, "Mixed STYLES here-and there éß x\u0301", "a b\tc d-e  f"])
    n, at, styles = len(body), 0, []
    while len(styles) < n:
        styles += [(r.choice([0, 0, r.uniform(-20, 30)]), r.randrange(4), r.choice([0, 0, 1, 2, 3, 4, 4, 5, 8, 12, 15]))] * r.randint(1, 7)
    boxes = r.choice([None, [(r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(2, 9), r.uniform(1, 6))],
                      [(0, 0, r.uniform(2, 9), 0)], [(0, 0, 0, r.uniform(1, 6))],
                      [(r.uniform(-9, 9), r.uniform(-9, 9), r.uniform(2, 6), r.uniform(1.5, 6)) for _ in range(3)]])
    case("mixed_%d" % i, body, FONTS, styles[:n], boxes, r.choice(ALIGN_X), r.choice(ALIGN_Y), r.choice(OVERFLOW),
         size=r.choice([1, r.uniform(0.2, 3)]), shear=r.choice([0, r.uniform(-1, 1)]), small_caps_scale=r.uniform(0.3, 1.2),
         offset_x=r.choice([0, r.uniform(-2, 2)]), offset_y=r.choice([0, r.uniform(-2, 2)]),
         space_character=r.choice([1, r.uniform(0.2, 2.5)]), space_word=r.choice([1, r.uniform(0.2, 2.5)]),
         space_line=r.choice([1, r.uniform(0.3, 2.5)]), underline_position=r.uniform(-0.2, 0.8), underline_height=r.uniform(0.01, 0.5))


# the default font, which the tests skip without Blender
case("builtin_words", LOREM + " éåøü \u05d0\u05d1\u05d2 \u0627\u0644\u0639 中文 \u0e01\u0e33", fonts=("builtin",), boxes=[(0, 0, 8, 0)], align_x="JUSTIFY")
case("builtin_styles", LOREM, fonts=("builtin",), styles=[(3, i % 4, i // 5 % 16) for i in range(len(LOREM))], align_y="CENTER")
case("builtin_marks", "e\u0301\u0323 \u05e9\u05c1\u05b8 \u0628\u064e\u0651 \u0e01\u0e34\u0e48 a\u20dd", fonts=("builtin",))


# text on a curve
bow = [(0, 0, 0), (2, 1.5, 0), (4, 0.5, 0.4), (7, 2, 0), (9, -1, 0)]
long = [(x * 3.1, y * 2.3, z) for x, y, z in bow]
for i, (kind, points, cyclic, scale, turn) in enumerate([
        ("POLY", bow, False, (1, 1, 1), 0), ("POLY", long, False, (1, 1, 1), 0), ("POLY", bow, True, (1, 1, 1), 0),
        ("BEZIER", bow, False, (1, 1, 1), 0), ("BEZIER", long, True, (1, 1, 1), 0), ("POLY", [(0, 0, 0), (12, 5, 0)], False, (1, 1, 1), 0),
        ("POLY", [(0, 0, 0), (40, 0, 0), (40, 9, 0)], True, (1, 1, 1), 0), ("BEZIER", long, False, (0.7, 2, 1), 0.6)]):
    p = path(kind, points, cyclic, scale, turn)
    for ax in ALIGN_X:
        case("path_%d_%s" % (i, ax), "Around the bend_\nand on", path=p, align_x=ax, size=0.9 if i % 2 else 1,
             offset_x=0.4 if i > 3 else 0, offset_y=0.2 if i % 3 else 0, styles=[(0, 0, 4 if k % 9 > 4 else 0) for k in range(23)],
             matrix=Matrix.Rotation(-0.4, 4, "Z") @ Matrix.Scale(1.5, 4) if i == 7 else None)


# Before the conversion to a curve object, which moves handles by a rounding step. Only characters the font has:
# for others this node reads a box that `BKE_vfont_char_build` has already left the scope of, and gives garbage.
def raw(name, body, f):
    ob = bpy.data.objects.new("raw", bpy.data.meshes.new("raw"))
    scene.objects.link(ob)
    t = Tree(ob)
    data = b""
    for char in body:
        node = t.node("GeometryNodeStringToCurves", inputs={"String": char, "Font": font(f)})
        curves = t.run(t.node("GeometryNodeRealizeInstances", node.outputs[0]).outputs[0]).curves
        rows = [get(curves, k).reshape(-1, 3)[:, :2] for k in ("handle_left", "position", "handle_right")]
        data += np.concatenate(rows, 1).astype("<f4").tobytes()
    w.case("raw_" + name)
    w.lines.append("fonts s 1 " + f)
    w.i("chars", [ord(c) for c in body])
    w.i("raw", [fnv(data)])


raw("plain", "".join(map(chr, range(33, 127))) + "éåøüßÆ", "plain.ttf")
raw("names", "abcABCéÅgQ&@ß1", "names.otf")
raw("made", "ABaáЖ", "made.pfb")
w.close()
w = start("cursor.txt")


# edit mode: where things are in Blender's memory
MOVES = ["PREVIOUS_LINE", "NEXT_LINE", "PREVIOUS_PAGE", "NEXT_PAGE", "LINE_BEGIN", "LINE_END"]


def edit(name, body, **kw):
    ob = make("edit_" + name, body, **kw)
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    ef = edit_font(ob)
    assert ef.len == len(body)
    n = len(body)
    moves = []
    for pos in range(n + 1):
        for m in MOVES:
            ef.pos, ef.selstart, ef.selend = pos, 0, 0
            bpy.ops.font.move(type=m)
            moves.append(ef.pos)
    w.i("moves", moves)
    states, cursors, boxes, flags = [], [], [], []
    r = random.Random(name)
    tries = [(pos, 0, 0) for pos in range(0, n + 1, 3)] + [(n, 0, 0)]
    for _ in range(12 if n else 0):
        a, b = sorted(r.sample(range(n + 1), 2))
        tries += [(b, a + 1, b), (a, b + 1, a)]
    for pos, start, end in tries:
        ef.pos, ef.selstart, ef.selend = pos, start, end
        ob.data.update_tag()
        bpy.context.view_layer.update()
        states += [pos, start, end, ef.selboxes_len]
        cursors += list(ef.textcurs)
        if ef.selboxes_len:
            boxes += list((ctypes.c_float * (5 * ef.selboxes_len)).from_address(ef.selboxes))
            flags.append(ef.flag)
    w.i("states", states)
    w.f("cursors", cursors)
    w.f("selections", boxes)
    w.i("select_flags", flags)
    w.f("font_size", [ef.font_size_eval])
    ef.pos = ef.selstart = ef.selend = 0
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.data.objects.remove(ob)


edit("lines", LINES, align_x="CENTER", size=1.2)
edit("wrapped", LOREM[:52], boxes=[(0.4, 0, 6, 9)], align_x="JUSTIFY", styles=[(0, 0, [0, 1, 5, 12][i // 13]) for i in range(52)])
edit("scaled", LOREM[:40], boxes=[(0, 0, 5, 1.6)], overflow="SCALE", align_y="CENTER")
edit("many_lines", "\n".join("abcdefghijklmnopqrstuvwxyz"[: k % 5] for k in range(26)), space_line=0.8)
edit("curved", "Around\nit goes", path=path("POLY", bow, False), size=0.8)
edit("empty", "")
edit("marks", "e\u0301x\u0323\u0308 y", shear=0.2)
w.close()
